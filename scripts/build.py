#!/usr/bin/env python3
"""Fetch live GitHub + GitLab profile data and regenerate all SVG assets.

Uses Python's standard library only so CI requires no pip installs.
Environment variables:
  GITHUB_TOKEN  - GitHub token (falls back to `gh auth token` locally)
  GITLAB_TOKEN  - Optional GitLab token (Bearer or PRIVATE-TOKEN; falls back
                  gracefully to public GitLab REST + calendar endpoints)
"""

from datetime import datetime, timezone
import argparse
import base64
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
sys.path.insert(0, str(Path(__file__).resolve().parent))

import assets  # noqa: E402

GH_USER = "vrdons"
GL_USER = "vrdons"
DISCORD_ID = "1391139744276283422"
TELEGRAM_USER = "irealvrdons"
TELEGRAM_PUBLIC = "Vrdons"
CONTACT_EMAIL = "vrdons@proton.me"

# Upstream kernel trees & mirrors excluded from authored language / repo counts
EXCLUDED_REPOS = {
    "vrdons",
    "kernel-6.6",
    "android_kernel_xiaomi_selene",
    "android_kernel_mediatek_4-19",
}
EXCLUDED_PREFIXES = ("kernel-6.", "android_kernel_")

KNOWN_GH_ORGS = ["bedrock-crustaceans", "mt6768-S", "reformlabs", "Nixera-Studio"]
KNOWN_GL_GROUPS = ["openarcade", "mt6768-dev", "vrdons-extras"]

STACK = [
    {
        "label": "Languages",
        "items": ["TypeScript", "JavaScript", "Python", "Go", "Rust", "C"],
    },
    {
        "label": "Runtimes & Pkg",
        "items": ["Node.js", "Bun", "Deno", "pnpm"],
    },
    {
        "label": "Databases",
        "items": ["PostgreSQL", "MongoDB", "SQLite"],
    },
    {
        "label": "DevOps & Env",
        "items": ["Docker", "Linux", "Git", "GitHub Actions"],
    },
    {
        "label": "Learning",
        "items": ["Java", "Kotlin"],
        "learning": True,
    },
]

GH_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    location
    organizations(first: 20) {
      nodes { login }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            weekday
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        name
        stargazerCount
        languages(first: 15, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name }
          }
        }
      }
    }
  }
}
"""


def _is_excluded_repo(name: str) -> bool:
    low = name.lower()
    if low in EXCLUDED_REPOS:
        return True
    return any(low.startswith(pref) for pref in EXCLUDED_PREFIXES)


def _get_gh_token() -> str:
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if tok:
        return tok
    try:
        res = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, check=True
        )
        return res.stdout.strip()
    except Exception:
        return ""


def _get_gl_token() -> str:
    tok = os.environ.get("GITLAB_TOKEN", "").strip()
    if tok:
        return tok
    for cmd in (
        ["glab", "config", "get", "token", "--host", "gitlab.com"],
        ["glab", "config", "get", "token"],
    ):
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=True)
            val = res.stdout.strip()
            if val:
                return val
        except Exception:
            continue
    return ""


CACHE_TTL_SECS = 86400


def _load_cache() -> dict:
    """Load cache from assets/cache.json or fall back to origin/output:cache.json."""
    cache_path = ASSETS_DIR / "cache.json"
    if cache_path.is_file():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    try:
        res = subprocess.run(
            ["git", "show", "origin/output:cache.json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(res.stdout)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def _save_cache(cache: dict) -> None:
    try:
        ASSETS_DIR.mkdir(parents=True, exist_ok=True)
        (ASSETS_DIR / "cache.json").write_text(
            json.dumps(cache, ensure_ascii=False), encoding="utf-8"
        )
    except Exception as e:
        print(f"[warn] Cache save skipped: {e}", file=sys.stderr)


def _http_json(url: str, headers: dict | None = None, payload: dict | None = None):
    hdrs = {"User-Agent": "vrdons-profile-builder"}
    if headers:
        hdrs.update(headers)
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=hdrs)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github(token: str) -> dict:
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required (or log in with `gh auth login`).")
    res = _http_json(
        "https://api.github.com/graphql",
        headers={"Authorization": f"Bearer {token}"},
        payload={"query": GH_QUERY, "variables": {"login": GH_USER}},
    )
    if "errors" in res:
        raise RuntimeError(f"GitHub GraphQL error: {res['errors']}")
    return res["data"]["user"]


def _gitlab_get(path: str, token: str, allow_public: bool = True):
    """Try authenticated GitLab API (Bearer then PRIVATE-TOKEN), optionally falling back to public."""
    url = f"https://gitlab.com/api/v4/{path}"
    attempts = []
    if token:
        attempts.append({"Authorization": f"Bearer {token}"})
        attempts.append({"PRIVATE-TOKEN": token})
    if allow_public:
        attempts.append({})

    last_err = RuntimeError("No GitLab auth method available")
    for hdr in attempts:
        try:
            return _http_json(url, headers=hdr)
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (401, 403):
                continue
            raise
    raise last_err


def fetch_gitlab(token: str, cache: dict | None = None) -> dict:
    cached_gl = (cache or {}).get("gitlab") or {}
    projects = []
    projects_ok = False
    try:
        raw_projects = _gitlab_get(f"users/{GL_USER}/projects?per_page=100", token)
        projects = [p for p in raw_projects if not _is_excluded_repo(p.get("path", ""))]
        projects_ok = True
    except Exception as e:
        print(f"[warn] GitLab projects fetch skipped: {e}", file=sys.stderr)
        projects = list(cached_gl.get("projects") or [])

    # Top-level public groups plus projects in vrdons-extras and all subgroups.
    groups = list(KNOWN_GL_GROUPS)
    group_projects = []
    groups_ok = False
    try:
        group = _gitlab_get("groups/vrdons-extras", token)
        group_id = group.get("id")
        if group_id:
            group_projects = _gitlab_get(
                f"groups/{group_id}/projects?include_subgroups=true&with_shared=false&per_page=100",
                token,
            )
            groups_ok = True
            # Include the root group and any subgroup namespaces represented by
            # the returned projects, without importing every public GitLab group.
            for project in group_projects:
                namespace = (project.get("namespace") or {}).get("full_path") or ""
                if namespace and namespace not in groups:
                    groups.append(namespace)
    except Exception as e:
        print(f"[warn] GitLab group projects fetch skipped: {e}", file=sys.stderr)
        for g in cached_gl.get("groups") or []:
            if g not in groups:
                groups.append(g)

    # GitLab daily contribution calendar (public JSON endpoint)
    gl_cal = {}
    cal_ok = False
    try:
        raw_cal = _http_json(f"https://gitlab.com/users/{GL_USER}/calendar.json")
        for day, cnt in raw_cal.items():
            # Ignore import/mirror spikes; they distort the personal activity graph.
            # Normal daily activity is retained, while bulk pushes are excluded.
            if isinstance(cnt, int) and 0 <= cnt <= 100:
                gl_cal[day] = cnt
        cal_ok = True
    except Exception as e:
        print(f"[warn] GitLab calendar fetch skipped: {e}", file=sys.stderr)
        gl_cal = dict(cached_gl.get("calendar") or {})

    known_project_ids = {p.get("id") for p in projects}
    for project in group_projects:
        if project.get("id") not in known_project_ids:
            projects.append(project)
            known_project_ids.add(project.get("id"))

    if not groups_ok and not projects_ok and cached_gl.get("projects"):
        projects = list(cached_gl.get("projects") or [])

    if cache is not None:
        cache["gitlab"] = {
            "projects": projects if (projects_ok or groups_ok) else (cached_gl.get("projects") or projects),
            "groups": groups if groups_ok else (cached_gl.get("groups") or groups),
            "calendar": gl_cal if cal_ok else (cached_gl.get("calendar") or gl_cal),
        }

    return {
        "projects": projects,
        "groups": groups,
        "calendar": gl_cal,
    }


def _fetch_image_b64(url: str, max_bytes: int = 2_000_000) -> tuple[str, str]:
    """Download an image URL as base64 (returns empty string on failure)."""
    if not url:
        return "", "image/png"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "vrdons-profile"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            mime = resp.headers.get_content_type() or "image/png"
            if not mime.startswith("image/"):
                return "", "image/png"
            raw = resp.read(max_bytes + 1)
            if len(raw) > max_bytes:
                return "", "image/png"
            return base64.b64encode(raw).decode("ascii"), mime
    except Exception:
        return "", "image/png"


def _resolve_discord_asset_urls(asset_ref: str, app_id: str, spotify_art: str = "") -> list[str]:
    """Resolve a Discord RPC large_image/small_image reference into candidate URLs."""
    if not asset_ref:
        return []
    if asset_ref.startswith("mp:external/"):
        rest = asset_ref[len("mp:external/"):]
        urls = [f"https://media.discordapp.net/external/{rest}"]
        if "/https/" in rest:
            urls.append("https://" + rest.split("/https/", 1)[1])
        elif "/http/" in rest:
            urls.append("http://" + rest.split("/http/", 1)[1])
        return urls
    if asset_ref.startswith("spotify:"):
        urls = []
        if spotify_art:
            urls.append(spotify_art)
        urls.append(f"https://i.scdn.co/image/{asset_ref.split(':', 1)[1]}")
        return urls
    if asset_ref.startswith("https://") or asset_ref.startswith("http://"):
        return [asset_ref]
    if app_id:
        return [f"https://cdn.discordapp.com/app-assets/{app_id}/{asset_ref}.png?size=160"]
    return []


def _format_rpc_time(timestamps: dict | None) -> str:
    if not timestamps:
        return ""
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    start = timestamps.get("start")
    end = timestamps.get("end")
    if isinstance(start, (int, float)) and isinstance(end, (int, float)) and end > start:
        elapsed = max(0, int((now_ms - start) // 1000))
        total = max(1, int((end - start) // 1000))
        elapsed = min(elapsed, total)
        return f"{elapsed // 60}:{elapsed % 60:02d} / {total // 60}:{total % 60:02d}"
    if isinstance(start, (int, float)) and start > 0:
        secs = max(0, int((now_ms - start) // 1000))
        mins, rem_s = divmod(secs, 60)
        hrs, mins = divmod(mins, 60)
        if hrs > 0:
            return f"{hrs}h {mins:02d}m elapsed"
        if mins > 0:
            return f"{mins}m {rem_s:02d}s elapsed"
        return f"{rem_s}s elapsed"
    if isinstance(end, (int, float)) and end > now_ms:
        secs = int((end - now_ms) // 1000)
        mins, rem_s = divmod(secs, 60)
        hrs, mins = divmod(mins, 60)
        return f"{hrs}h {mins:02d}m left" if hrs else f"{mins}m {rem_s:02d}s left"
    return ""


def _build_single_rpc(act: dict, spotify: dict) -> dict:
    """Build one Discord RPC entry and download its icon assets."""
    app_id = str(act.get("application_id") or "")
    assets_obj = act.get("assets") or {}
    spotify_art = spotify.get("album_art_url") or ""
    is_spotify = ((act.get("name") or "").lower() == "spotify" or act.get("id") == "spotify:1") and bool(spotify)

    kind_map = {
        0: "PLAYING",
        1: "STREAMING",
        2: "LISTENING",
        3: "WATCHING",
        5: "COMPETING",
    }
    kind = kind_map.get(act.get("type"), "ACTIVE")
    name = act.get("name") or "Activity"
    details = (spotify.get("song") if is_spotify else None) or act.get("details") or ""
    state = (
        f"by {spotify['artist']}"
        if is_spotify and spotify.get("artist")
        else (act.get("state") or "")
    )

    large_urls = _resolve_discord_asset_urls(
        assets_obj.get("large_image") or "", app_id, spotify_art
    )
    if not large_urls and spotify_art and is_spotify:
        large_urls = [spotify_art]
    if not large_urls and app_id:
        try:
            app_meta = _http_json(f"https://discord.com/api/v10/applications/{app_id}/rpc")
            icon_hash = app_meta.get("icon")
            if icon_hash:
                large_urls = [f"https://cdn.discordapp.com/app-icons/{app_id}/{icon_hash}.png?size=160"]
        except Exception:
            pass

    large_data, large_mime = "", "image/png"
    for u in large_urls:
        large_data, large_mime = _fetch_image_b64(u)
        if large_data:
            break

    small_urls = _resolve_discord_asset_urls(
        assets_obj.get("small_image") or "", app_id
    )
    small_data, small_mime = "", "image/png"
    for u in small_urls:
        small_data, small_mime = _fetch_image_b64(u)
        if small_data:
            break

    ts = act.get("timestamps") or (spotify.get("timestamps") if is_spotify else None)
    progress = None
    if isinstance(ts, dict):
        ts_start = ts.get("start")
        ts_end = ts.get("end")
        if isinstance(ts_start, (int, float)) and isinstance(ts_end, (int, float)) and ts_end > ts_start:
            now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
            progress = max(0.0, min(1.0, (now_ms - ts_start) / (ts_end - ts_start)))

    return {
        "kind": kind,
        "name": name,
        "is_spotify": is_spotify or (name.lower() == "spotify"),
        "details": details,
        "state": state,
        "large_text": assets_obj.get("large_text") or (spotify.get("album") if is_spotify else "") or "",
        "small_text": assets_obj.get("small_text") or "",
        "large_image_data": large_data,
        "large_image_mime": large_mime,
        "small_image_data": small_data,
        "small_image_mime": small_mime,
        "elapsed": _format_rpc_time(ts),
        "progress": progress,
    }


def _fetch_rpc_activities(data: dict, limit: int = 9) -> list[dict]:
    """Extract up to `limit` non-custom Discord RPC activities."""
    activities = [a for a in (data.get("activities") or []) if a.get("type") != 4]
    spotify = data.get("spotify") or {}
    if data.get("listening_to_spotify") and spotify and not any(
        (a.get("name") or "").lower() == "spotify" for a in activities
    ):
        activities.append(
            {
                "type": 2,
                "name": "Spotify",
                "details": spotify.get("song") or "",
                "state": spotify.get("artist") or "",
                "assets": {"large_image": f"spotify:{spotify.get('track_id', '')}"},
                "timestamps": spotify.get("timestamps"),
            }
        )
    return [_build_single_rpc(act, spotify) for act in activities[:limit]]


def fetch_discord() -> dict:
    """Fetch the public Discord presence payload from Lanyard."""
    try:
        payload = _http_json(f"https://api.lanyard.rest/v1/users/{DISCORD_ID}")
        data = payload.get("data", {})
        user = data.get("discord_user", {})
        avatar_data = ""
        avatar_mime = "image/png"
        avatar_hash = user.get("avatar")
        if avatar_hash:
            avatar_url = f"https://cdn.discordapp.com/avatars/{DISCORD_ID}/{avatar_hash}.png?size=256"
            avatar_data, avatar_mime = _fetch_image_b64(avatar_url)

        custom = next((a for a in (data.get("activities") or []) if a.get("type") == 4), {})
        custom_emoji = custom.get("emoji") or {}
        custom_emoji_data, custom_emoji_mime = "", "image/png"
        if custom_emoji.get("id"):
            custom_emoji_data, custom_emoji_mime = _fetch_image_b64(
                f"https://cdn.discordapp.com/emojis/{custom_emoji['id']}.png?size=64"
            )

        rpcs = _fetch_rpc_activities(data, limit=9)
        primary_rpc = rpcs[0] if rpcs else None
        return {
            "username": user.get("username", "irealvrdons"),
            "display_name": user.get("global_name") or user.get("display_name") or user.get("username", "irealvrdons"),
            "status": data.get("discord_status", "offline"),
            "custom_status": custom.get("state") or "",
            "custom_emoji": "" if custom_emoji.get("id") else (custom_emoji.get("name") or ""),
            "custom_emoji_data": custom_emoji_data,
            "custom_emoji_mime": custom_emoji_mime,
            "rpc": primary_rpc,
            "rpcs": rpcs,
            "activity": primary_rpc["name"] if primary_rpc else "No active activity",
            "activity_state": (primary_rpc["details"] or primary_rpc["state"]) if primary_rpc else "",
            "avatar_data": avatar_data,
            "avatar_mime": avatar_mime,
        }
    except Exception as e:
        print(f"[warn] Discord presence fetch skipped: {e}", file=sys.stderr)
        return {
            "username": "irealvrdons",
            "display_name": "Discord profile",
            "status": "offline",
            "custom_status": "",
            "custom_emoji": "",
            "custom_emoji_data": "",
            "custom_emoji_mime": "image/png",
            "rpc": None,
            "rpcs": [],
            "activity": "No active activity",
            "activity_state": "",
            "avatar_data": "",
            "avatar_mime": "image/png",
        }


def fetch_telegram() -> dict:
    """Scrape the public t.me profile page for name and avatar."""
    fallback = {
        "username": TELEGRAM_USER,
        "display_name": TELEGRAM_PUBLIC,
        "avatar_data": "",
        "avatar_mime": "image/jpeg",
    }
    try:
        req = urllib.request.Request(
            f"https://t.me/{TELEGRAM_USER}",
            headers={"User-Agent": "Mozilla/5.0 (compatible; vrdons-profile)"},
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            page = response.read().decode("utf-8", "replace")

        title = re.search(
            r'<div class="tgme_page_title"[^>]*>(.*?)</div>', page, re.S
        )
        name = ""
        if title:
            name = html.unescape(re.sub(r"<[^>]+>", "", title.group(1))).strip()
        if name.startswith("Telegram: Contact"):
            name = ""

        avatar_data = ""
        avatar_mime = "image/jpeg"
        image = re.search(r'<meta property="og:image" content="([^"]+)"', page)
        if image:
            avatar_url = html.unescape(image.group(1))
            if avatar_url.startswith("https://") and "t_logo" not in avatar_url:
                avatar_req = urllib.request.Request(
                    avatar_url, headers={"User-Agent": "vrdons-profile"}
                )
                with urllib.request.urlopen(avatar_req, timeout=15) as avatar_response:
                    avatar_mime = (
                        avatar_response.headers.get_content_type() or "image/jpeg"
                    )
                    avatar_data = base64.b64encode(avatar_response.read()).decode("ascii")

        return {
            "username": TELEGRAM_USER,
            "display_name": name or TELEGRAM_PUBLIC,
            "avatar_data": avatar_data,
            "avatar_mime": avatar_mime,
        }
    except Exception as e:
        print(f"[warn] Telegram profile fetch skipped: {e}", file=sys.stderr)
        return fallback


def _fetch_avatar(
    login: str, avatar_url: str = "", cache: dict | None = None
) -> tuple[str, str]:
    """Download a forge avatar as base64, using the cross-branch cache."""
    avatars_cache = cache.setdefault("avatars", {}) if cache is not None else {}
    cache_key = avatar_url or f"gh:{login.lower()}"
    now_ts = int(datetime.now(timezone.utc).timestamp())
    cached = avatars_cache.get(cache_key)
    if (
        isinstance(cached, dict)
        and cached.get("data")
        and (now_ts - int(cached.get("ts", 0))) < CACHE_TTL_SECS
    ):
        return cached["data"], cached.get("mime") or "image/png"
    try:
        url = avatar_url or f"https://github.com/{login}.png?size=160"
        req = urllib.request.Request(url, headers={"User-Agent": "vrdons-profile"})
        with urllib.request.urlopen(req, timeout=15) as response:
            mime = response.headers.get_content_type() or "image/png"
            b64 = base64.b64encode(response.read()).decode("ascii")
            if cache is not None and b64:
                avatars_cache[cache_key] = {"data": b64, "mime": mime, "ts": now_ts}
            return b64, mime
    except Exception as e:
        print(f"[warn] Avatar fetch skipped for {login}: {e}", file=sys.stderr)
        if isinstance(cached, dict) and cached.get("data"):
            return cached["data"], cached.get("mime") or "image/png"
        return "", "image/png"


def fetch_gitlab_language(
    token: str, project_id: int, cache: dict | None = None
) -> str:
    """Return primary language name for a GitLab project (cached)."""
    lang_cache = cache.setdefault("gitlab_languages", {}) if cache is not None else {}
    cache_key = str(project_id)
    now_ts = int(datetime.now(timezone.utc).timestamp())
    cached = lang_cache.get(cache_key)
    if (
        isinstance(cached, dict)
        and "lang" in cached
        and (now_ts - int(cached.get("ts", 0))) < CACHE_TTL_SECS
    ):
        return cached["lang"] or ""
    try:
        langs = _gitlab_get(f"projects/{project_id}/languages", token)
        if isinstance(langs, dict) and langs:
            primary = max(langs.items(), key=lambda kv: float(kv[1] or 0))[0]
        else:
            primary = ""
        if cache is not None:
            lang_cache[cache_key] = {"lang": primary, "ts": now_ts}
        return primary
    except Exception:
        if isinstance(cached, dict):
            return cached.get("lang") or ""
        return ""


def fetch_gitlab_starrers(
    token: str, project_id: int, cache: dict | None = None
) -> list[dict]:
    """List users who starred a GitLab project."""
    starrers_cache = cache.setdefault("gitlab_starrers", {}) if cache is not None else {}
    cache_key = str(project_id)
    people: list[dict] = []
    ok = True
    for page in range(1, 6):
        raw = None
        for attempt in range(2):
            try:
                raw = _gitlab_get(
                    f"projects/{project_id}/starrers?per_page=100&page={page}", token
                )
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt == 0:
                    time.sleep(1.5)
                    continue
                print(f"[warn] GitLab starrers skipped for {project_id}: {e}", file=sys.stderr)
                ok = False
                raw = None
                break
            except Exception as e:
                print(f"[warn] GitLab starrers skipped for {project_id}: {e}", file=sys.stderr)
                ok = False
                raw = None
                break
        if not isinstance(raw, list) or not raw:
            break
        for item in raw:
            user = item.get("user") or item
            login = user.get("username") or user.get("name")
            if login:
                people.append({
                    "login": login,
                    "avatar_url": user.get("avatar_url") or "",
                    "source": "gitlab",
                })
        if len(raw) < 100:
            break
    if ok:
        starrers_cache[cache_key] = people
    elif not people and cache_key in starrers_cache:
        return list(starrers_cache[cache_key])
    return people


def fetch_stargazers(
    token: str, repo_name: str, cache: dict | None = None
) -> list[str]:
    """List logins that starred a repo via public REST.

    GITHUB_TOKEN (installation tokens) can get 403 on stargazers, so retry
    anonymously; repos with zero stars are skipped by the caller.
    """
    gh_cache = cache.setdefault("github_stargazers", {}) if cache is not None else {}
    logins: list[str] = []
    ok = True
    for page in range(1, 6):
        url = (
            f"https://api.github.com/repos/{GH_USER}/{repo_name}/stargazers"
            f"?per_page=100&page={page}"
        )
        accept = {"Accept": "application/vnd.github.star+json"}
        try:
            headers = dict(accept)
            if token:
                headers["Authorization"] = f"Bearer {token}"
            payload = _http_json(url, headers=headers)
        except Exception as e:
            if token:
                try:
                    payload = _http_json(url, headers=accept)
                except Exception as e2:
                    print(
                        f"[warn] Stargazers skipped for {repo_name}: {e2}",
                        file=sys.stderr,
                    )
                    ok = False
                    break
            else:
                print(
                    f"[warn] Stargazers skipped for {repo_name}: {e}",
                    file=sys.stderr,
                )
                ok = False
                break
        if not isinstance(payload, list) or not payload:
            break
        for item in payload:
            login = item.get("login") or (item.get("user") or {}).get("login")
            if login:
                logins.append(login)
        if len(payload) < 100:
            break
    if ok:
        gh_cache[repo_name] = logins
    elif not logins and repo_name in gh_cache:
        return list(gh_cache[repo_name])
    return logins


def build_supporters(
    gh: dict,
    gl: dict | None = None,
    gh_token: str = "",
    gl_token: str = "",
    cache: dict | None = None,
) -> dict:
    """Rank combined GitHub/GitLab stargazers by projects starred."""
    people: dict[str, dict] = {}
    repos = []
    total_stars = 0

    def add_person(login: str, source: str, avatar_url: str = "", project: str = ""):
        key = login.lower()
        entry = people.setdefault(
            key,
            {
                "login": login,
                "stars": 0,
                "repos": [],
                "source": source,
                "sources": [],
                "avatar_url": avatar_url,
            },
        )
        entry["stars"] += 1
        if source not in entry["sources"]:
            entry["sources"].append(source)
        if source == "github":
            entry["source"] = "github"
        if avatar_url and not entry.get("avatar_url"):
            entry["avatar_url"] = avatar_url
        if project and project not in entry["repos"]:
            entry["repos"].append(project)

    for repo in gh.get("repositories", {}).get("nodes", []):
        name = repo["name"]
        count = repo.get("stargazerCount", 0) or 0
        edges = (repo.get("languages") or {}).get("edges") or []
        lang = edges[0]["node"]["name"] if edges else ""
        total_stars += count
        repos.append({"name": name, "stars": count, "source": "github", "language": lang})
        if count > 0:
            for login in fetch_stargazers(gh_token, name, cache):
                add_person(login, "github", project=name)

    for project in (gl or {}).get("projects", []):
        name = project.get("path_with_namespace") or project.get("name") or project.get("path", "project")
        count = project.get("star_count", 0) or 0
        pid = project.get("id")
        lang = fetch_gitlab_language(gl_token, pid, cache) if (count > 0 and pid) else ""
        total_stars += count
        repos.append({"name": name, "stars": count, "source": "gitlab", "language": lang})
        if count > 0 and pid:
            for user in fetch_gitlab_starrers(gl_token, pid, cache):
                add_person(user["login"], "gitlab", user.get("avatar_url", ""), name)

    people_list = sorted(
        people.values(), key=lambda p: (-p["stars"], p["login"].lower())
    )
    for person in people_list:
        avatar_url = "" if "github" in person.get("sources", []) else person.get("avatar_url", "")
        person["avatar_data"], person["avatar_mime"] = _fetch_avatar(
            person["login"], avatar_url, cache
        )
    repos.sort(key=lambda r: (-r["stars"], r["name"].lower()))
    return {
        "total_stars": total_stars,
        "supporters": len(people_list),
        "people": people_list,
        "repos": repos,
    }


def build_dataset(
    gh: dict,
    gl: dict,
    gh_token: str = "",
    gl_token: str = "",
    cache: dict | None = None,
) -> dict:
    cc = gh["contributionsCollection"]
    gh_cal = cc["contributionCalendar"]
    gl_days = gl["calendar"]

    # Merge GitHub + GitLab daily activity on the GitHub 53-week calendar window.
    # GitLab's calendar is already filtered for bulk import spikes in fetch_gitlab().
    merged_weeks = []
    all_days = []
    gh_total_window = 0
    gl_total_window = 0

    for w in gh_cal["weeks"]:
        mw = []
        for d in w["contributionDays"]:
            dt = d["date"]
            gh_c = d["contributionCount"]
            gl_c = gl_days.get(dt, 0)
            gh_total_window += gh_c
            gl_total_window += gl_c
            item = {
                "date": dt,
                "weekday": d["weekday"],
                "gh": gh_c,
                "gl": gl_c,
                "count": gh_c + gl_c,
            }
            mw.append(item)
            all_days.append(item)
        merged_weeks.append(mw)

    active_days = sum(1 for d in all_days if d["count"] > 0)
    best_day = max(all_days, key=lambda d: d["count"]) if all_days else {"date": "2026-01-01", "count": 0}

    # Longest consecutive active-day streak
    longest = 0
    cur = 0
    for d in all_days:
        if d["count"] > 0:
            cur += 1
            if cur > longest:
                longest = cur
        else:
            cur = 0

    # Authored public repo count & language bytes (excluding upstream kernel trees)
    gh_authored_repos = [
        r for r in gh["repositories"]["nodes"] if not _is_excluded_repo(r["name"])
    ]
    lang_bytes: dict[str, int] = {}
    for repo in gh_authored_repos:
        for edge in repo["languages"]["edges"]:
            lname = edge["node"]["name"]
            lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]

    total_bytes = sum(lang_bytes.values()) or 1
    languages = [
        {"name": k, "bytes": v, "pct": (v / total_bytes) * 100.0}
        for k, v in sorted(lang_bytes.items(), key=lambda kv: -kv[1])
    ]

    # Organizations across GitHub + GitLab
    gh_orgs = [n["login"] for n in gh.get("organizations", {}).get("nodes", [])]
    for known in KNOWN_GH_ORGS:
        if known not in gh_orgs:
            gh_orgs.append(known)
    gl_groups = gl["groups"]
    org_names = [f"gh/{o}" for o in gh_orgs] + [f"gl/{g}" for g in gl_groups]

    return {
        "created_at": gh["createdAt"],
        "location": (gh.get("location") or "Aksaray, TR").replace("Türkiye", "TR"),
        "built_on": datetime.now(timezone.utc).strftime("%Y.%m.%d"),
        "counts": {
            "gh_contributions": gh_total_window,
            "gl_contributions": gl_total_window,
            "gh_commits": cc["totalCommitContributions"],
            "gh_prs": cc["totalPullRequestContributions"],
            "gh_issues": cc["totalIssueContributions"],
            "gh_repos": len(gh_authored_repos),
            "gl_repos": len(gl["projects"]),
            "gh_orgs": len(gh_orgs),
            "gl_groups": len(gl_groups),
            "orgs": len(gh_orgs) + len(gl_groups),
        },
        "calendar": {
            "weeks": merged_weeks,
            "start_date": all_days[0]["date"],
            "end_date": all_days[-1]["date"],
            "active_days": active_days,
            "best_day": {"date": best_day["date"], "count": best_day["count"]},
            "longest_streak": longest,
        },
        "languages": languages,
        "org_names": org_names,
        "stack": STACK,
        "discord": fetch_discord(),
        "telegram": fetch_telegram(),
        "supporters": build_supporters(gh, gl, gh_token, gl_token, cache),
        "email": CONTACT_EMAIL,
    }


def build_profiles_dataset() -> dict:
    return {
        "discord": fetch_discord(),
        "telegram": fetch_telegram(),
        "email": CONTACT_EMAIL,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build profile SVG assets.")
    parser.add_argument(
        "--only",
        choices=("all", "profiles"),
        default="all",
        help="Build all SVGs (default) or only the Discord/Telegram profiles card.",
    )
    args = parser.parse_args()

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if args.only == "profiles":
        data = build_profiles_dataset()
        rendered = assets.render_profiles(data)
        for fname, svg in rendered.items():
            (ASSETS_DIR / fname).write_text(svg + "\n", encoding="utf-8")
        print(
            f"Built {len(rendered)} profile SVGs -> {ASSETS_DIR} | "
            f"discord={data['discord']['status']} | telegram={data['telegram']['display_name']}"
        )
        return

    gh_token = _get_gh_token()
    gl_token = _get_gl_token()
    cache = _load_cache()

    gh = fetch_github(gh_token)
    gl = fetch_gitlab(gl_token, cache)
    data = build_dataset(gh, gl, gh_token, gl_token, cache)

    rendered = assets.render_all(data)
    for fname, svg in rendered.items():
        (ASSETS_DIR / fname).write_text(svg + "\n", encoding="utf-8")
    _save_cache(cache)

    c = data["counts"]
    print(
        f"Built {len(rendered)} SVGs -> {ASSETS_DIR} | "
        f"contributions={c['gh_contributions']} GH + {c['gl_contributions']} GL | "
        f"repos={c['gh_repos']} GH + {c['gl_repos']} GL | orgs={c['orgs']}"
    )


if __name__ == "__main__":
    main()
