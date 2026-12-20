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
    "android_kernel_xiaomi_mt6768",
    "android_kernel_mediatek_4-19",
}
EXCLUDED_PREFIXES = ("android_kernel_", "kernel-6.")

# Single-day GitLab push spikes above this threshold are mirror imports
# (e.g. kernel-6.6 mirror pushed 5,042 + 1,822 commits on 2026-11-20..21).
GL_MIRROR_SPIKE_LIMIT = 500

# Known public organizations & groups across both forges (merged with live API)
KNOWN_GH_ORGS = ["bedrock-crustaceans", "mt6768-S", "reformlabs", "Nixera-Studio"]
KNOWN_GL_GROUPS = ["openarcade", "mt6768-dev"]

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


def fetch_gitlab(token: str) -> dict:
    projects = []
    try:
        raw_projects = _gitlab_get(f"users/{GL_USER}/projects?per_page=100", token)
        projects = [p for p in raw_projects if not _is_excluded_repo(p.get("path", ""))]
    except Exception as e:
        print(f"[warn] GitLab projects fetch skipped: {e}", file=sys.stderr)

    # Top-level public groups (requires valid auth; falls back to KNOWN_GL_GROUPS)
    groups = list(KNOWN_GL_GROUPS)
    try:
        if token:
            raw_groups = _gitlab_get(
                "groups?min_access_level=10&per_page=50", token, allow_public=False
            )
            for g in raw_groups:
                if g.get("visibility") == "public":
                    top = g["full_path"].split("/")[0]
                    if top not in groups:
                        groups.append(top)
    except Exception:
        pass

    # GitLab daily contribution calendar (public JSON endpoint)
    gl_cal = {}
    try:
        raw_cal = _http_json(f"https://gitlab.com/users/{GL_USER}/calendar.json")
        for day, cnt in raw_cal.items():
            # Filter out upstream mirror push spikes (such as kernel-6.6 import)
            if isinstance(cnt, int) and 0 < cnt <= GL_MIRROR_SPIKE_LIMIT:
                gl_cal[day] = cnt
    except Exception as e:
        print(f"[warn] GitLab calendar fetch skipped: {e}", file=sys.stderr)

    return {
        "projects": projects,
        "groups": groups,
        "calendar": gl_cal,
    }


def fetch_discord() -> dict:
    """Fetch the public Discord presence payload from Lanyard."""
    try:
        payload = _http_json(f"https://api.lanyard.rest/v1/users/{DISCORD_ID}")
        data = payload.get("data", {})
        user = data.get("discord_user", {})
        avatar_data = ""
        avatar_hash = user.get("avatar")
        if avatar_hash:
            avatar_url = f"https://cdn.discordapp.com/avatars/{DISCORD_ID}/{avatar_hash}.png?size=256"
            avatar_req = urllib.request.Request(avatar_url, headers={"User-Agent": "vrdons-profile"})
            with urllib.request.urlopen(avatar_req, timeout=15) as avatar_response:
                avatar_data = base64.b64encode(avatar_response.read()).decode("ascii")
        activities = [a for a in data.get("activities", []) if a.get("type") != 4]
        current = activities[0] if activities else {}
        return {
            "username": user.get("username", "irealvrdons"),
            "display_name": user.get("global_name") or user.get("display_name") or user.get("username", "irealvrdons"),
            "status": data.get("discord_status", "offline"),
            "activity": current.get("name", "No active activity"),
            "activity_state": current.get("details") or current.get("state") or "",
            "avatar_data": avatar_data,
        }
    except Exception as e:
        print(f"[warn] Discord presence fetch skipped: {e}", file=sys.stderr)
        return {
            "username": "irealvrdons",
            "display_name": "Discord profile",
            "status": "offline",
            "activity": "No active activity",
            "activity_state": "",
            "avatar_data": "",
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


def _fetch_avatar(login: str) -> tuple[str, str]:
    """Download a GitHub user's avatar as base64 (falls back to empty)."""
    try:
        url = f"https://github.com/{login}.png?size=160"
        req = urllib.request.Request(url, headers={"User-Agent": "vrdons-profile"})
        with urllib.request.urlopen(req, timeout=15) as response:
            mime = response.headers.get_content_type() or "image/png"
            return base64.b64encode(response.read()).decode("ascii"), mime
    except Exception as e:
        print(f"[warn] Avatar fetch skipped for {login}: {e}", file=sys.stderr)
        return "", "image/png"


def fetch_stargazers(token: str, repo_name: str) -> list[str]:
    """List logins that starred a repo via public REST.

    GITHUB_TOKEN (installation tokens) can get 403 on stargazers, so retry
    anonymously; repos with zero stars are skipped by the caller.
    """
    logins: list[str] = []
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
                    break
            else:
                print(
                    f"[warn] Stargazers skipped for {repo_name}: {e}",
                    file=sys.stderr,
                )
                break
        if not isinstance(payload, list) or not payload:
            break
        for item in payload:
            login = item.get("login") or (item.get("user") or {}).get("login")
            if login:
                logins.append(login)
        if len(payload) < 100:
            break
    return logins


def build_supporters(gh: dict, token: str = "") -> dict:
    """Rank stargazers across owned public repos by how many repos they starred."""
    people: dict[str, dict] = {}
    repos = []
    total_stars = 0
    for repo in gh.get("repositories", {}).get("nodes", []):
        name = repo["name"]
        count = repo.get("stargazerCount", 0) or 0
        total_stars += count
        repos.append({"name": name, "stars": count})
        if count <= 0:
            continue
        for login in fetch_stargazers(token, name):
            entry = people.setdefault(
                login,
                {"login": login, "stars": 0, "repos": []},
            )
            entry["stars"] += 1
            if name not in entry["repos"]:
                entry["repos"].append(name)

    people_list = sorted(
        people.values(), key=lambda p: (-p["stars"], p["login"].lower())
    )
    for person in people_list:
        person["avatar_data"], person["avatar_mime"] = _fetch_avatar(person["login"])
    repos.sort(key=lambda r: (-r["stars"], r["name"]))
    return {
        "total_stars": total_stars,
        "supporters": len(people_list),
        "people": people_list,
        "repos": repos,
    }


def build_dataset(gh: dict, gl: dict, gh_token: str = "") -> dict:
    cc = gh["contributionsCollection"]
    gh_cal = cc["contributionCalendar"]
    gl_days = gl["calendar"]

    # Merge GitHub + GitLab daily activity on the GitHub 53-week calendar window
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
        "supporters": build_supporters(gh, gh_token),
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
    gl_token = os.environ.get("GITLAB_TOKEN", "").strip()

    gh = fetch_github(gh_token)
    gl = fetch_gitlab(gl_token)
    data = build_dataset(gh, gl, gh_token)

    rendered = assets.render_all(data)
    for fname, svg in rendered.items():
        (ASSETS_DIR / fname).write_text(svg + "\n", encoding="utf-8")

    c = data["counts"]
    print(
        f"Built {len(rendered)} SVGs -> {ASSETS_DIR} | "
        f"contributions={c['gh_contributions']} GH + {c['gl_contributions']} GL | "
        f"repos={c['gh_repos']} GH + {c['gl_repos']} GL | orgs={c['orgs']}"
    )


if __name__ == "__main__":
    main()
