"""Bespoke SVG figure generators for the vrdons GitHub profile.

All five figures share one Technical Blueprint visual system (W=1200, R=14,
M=48) and are rendered twice: once for dark mode and once for light mode.
Every number comes from live GitHub + GitLab API data via build.py.
"""

from datetime import datetime
import textwrap
from theme import MONO, SANS, THEMES, esc, lang_color
from wordmark import render_wordmark

W = 1200
M = 48
CONTENT = W - 2 * M  # 1104
R = 14


def _svg_open(w: int, h: int, label: str) -> list[str]:
    return [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 %d %d" width="%d" height="%d" '
        'role="img" aria-label="%s">' % (w, h, w, h, esc(label))
    ]


def _plate(t: dict, w: int, h: int, grid: bool = False) -> list[str]:
    out = []
    if grid:
        out.append(
            "<defs>"
            '<pattern id="bpgrid" width="24" height="24" patternUnits="userSpaceOnUse">'
            '<path d="M 24 0 L 0 0 0 24" fill="none" stroke="%s" stroke-width="0.75"/>'
            "</pattern>"
            '<clipPath id="cardclip">'
            '<rect x="1" y="1" width="%.1f" height="%.1f" rx="%.1f"/>'
            "</clipPath>"
            "</defs>" % (t["grid"], w - 2, h - 2, R - 1)
        )
    out.append(
        '<rect x="0.75" y="0.75" width="%.1f" height="%.1f" rx="%.1f" '
        'fill="%s" stroke="%s" stroke-width="1.5"/>'
        % (w - 1.5, h - 1.5, R - 0.75, t["bg"], t["line"])
    )
    if grid:
        out.append(
            '<rect x="1" y="1" width="%.1f" height="%.1f" fill="url(#bpgrid)" '
            'clip-path="url(#cardclip)" opacity="0.75"/>' % (w - 2, h - 2)
        )
    return out


def _standalone(
    theme: dict, h: int, label: str, body: list[str], grid: bool = False
) -> str:
    return "\n".join(
        _svg_open(W, h, label) + _plate(theme, W, h, grid=grid) + body + ["</svg>"]
    )


def _crosshair(x: float, y: float, color: str, size: float = 5) -> str:
    return (
        '<path d="M%.1f,%.1f H%.1f M%.1f,%.1f V%.1f" '
        'stroke="%s" stroke-width="1" opacity="0.7"/>'
        % (x - size, y, x + size, x, y - size, y + size, color)
    )


def _anim_reveal(delay_s: float = 0.0, dur_s: float = 0.28) -> str:
    """Ease-out opacity entrance under 400ms; base XML stays opacity=1 for static renders."""
    total = max(0.05, delay_s + dur_s)
    if delay_s <= 0.001:
        return (
            '<animate attributeName="opacity" from="0" to="1" dur="%.2fs" '
            'calcMode="spline" keySplines="0.16 1 0.3 1" fill="freeze"/>' % dur_s
        )
    kt = delay_s / total
    return (
        '<animate attributeName="opacity" values="0;0;1" keyTimes="0;%.3f;1" dur="%.2fs" '
        'calcMode="spline" keySplines="0 0 1 1;0.16 1 0.3 1" fill="freeze"/>'
        % (kt, total)
    )


def _anim_wipe(clip_id: str, x: float, y: float, w: float, h: float, dur_s: float = 0.65, delay_s: float = 0.0) -> str:
    """Horizontal ease-out clipPath reveal; base rect has full width for static renders."""
    total = max(0.05, delay_s + dur_s)
    if delay_s <= 0.001:
        anim = (
            '<animate attributeName="width" from="0" to="%.1f" dur="%.2fs" '
            'calcMode="spline" keySplines="0.16 1 0.3 1" fill="freeze"/>' % (w, dur_s)
        )
    else:
        kt = delay_s / total
        anim = (
            '<animate attributeName="width" values="0;0;%.1f" keyTimes="0;%.3f;1" dur="%.2fs" '
            'calcMode="spline" keySplines="0 0 1 1;0.16 1 0.3 1" fill="freeze"/>'
            % (w, kt, total)
        )
    return (
        '<defs><clipPath id="%s"><rect x="%.1f" y="%.1f" width="%.1f" height="%.1f">'
        "%s"
        "</rect></clipPath></defs>" % (clip_id, x, y, w, h, anim)
    )


def _header_bar(t: dict, tag: str, title: str, right: str, y: int = 44) -> list[str]:
    out = [
        '<rect x="%d" y="%d" width="8" height="8" rx="1.5" fill="%s"/>'
        % (M, y - 9, t["accent"]),
        '<text x="%d" y="%d" font-family="%s" font-size="11.5" font-weight="600" '
        'letter-spacing="0.08em" fill="%s">%s</text>'
        % (M + 16, y, MONO, t["ink3"], esc(tag)),
        '<text x="%d" y="%d" font-family="%s" font-size="15.5" font-weight="600" '
        'fill="%s">%s</text>'
        % (M + 64, y, SANS, t["ink"], esc(title)),
    ]
    if right:
        out.append(
            '<text x="%d" y="%d" font-family="%s" font-size="11.5" fill="%s" '
            'text-anchor="end">%s</text>'
            % (W - M, y, MONO, t["ink3"], esc(right))
        )
    out.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1"/>'
        % (M, y + 15, W - M, y + 15, t["line2"])
    )
    return out


def _fmt_num(n: int) -> str:
    return f"{n:,}"


def _fmt_kb(b: int) -> str:
    if b >= 1_000_000:
        return f"{b / 1_000_000:.1f} MB"
    if b >= 1_000:
        return f"{b / 1_000:.1f} KB"
    return f"{b} B"


# ---------------------------------------------------------------------------
# 1. Hero Blueprint Header
# ---------------------------------------------------------------------------
def _header_body(
    theme_name: str, data: dict, full_corners: bool = True
) -> tuple[list[str], int, str]:
    t = THEMES[theme_name]
    H = 348
    since = datetime.strptime(data["created_at"][:10], "%Y-%m-%d").strftime("%b %Y").upper()
    loc = data.get("location", "Aksaray, TR").upper()
    gh_repos = data["counts"]["gh_repos"]
    gl_repos = data["counts"]["gl_repos"]
    gh_orgs = data["counts"]["gh_orgs"]
    gl_groups = data["counts"]["gl_groups"]
    org_count = data["counts"]["orgs"]

    label = (
        "vrdons — Backend developer working with TypeScript, Rust, and Linux "
        f"across GitHub and GitLab ({loc})."
    )
    p: list[str] = []

    # Corner drafting crosshairs
    p.append(_crosshair(22, 22, t["line"]))
    p.append(_crosshair(W - 22, 22, t["line"]))
    if full_corners:
        p.append(_crosshair(22, H - 22, t["line"]))
        p.append(_crosshair(W - 22, H - 22, t["line"]))

    # Top drafting strip
    p.append(
        '<rect x="%d" y="31" width="8" height="8" rx="1.5" fill="%s"/>'
        % (M, t["accent"])
    )
    p.append(
        '<text x="%d" y="39" font-family="%s" font-size="11.5" font-weight="600" '
        'letter-spacing="0.1em" fill="%s">VRDONS // PROFILE</text>'
        % (M + 16, MONO, t["ink3"])
    )
    p.append(
        '<text x="%d" y="39" font-family="%s" font-size="11.5" letter-spacing="0.06em" '
        'fill="%s" text-anchor="end">%s</text>'
        % (W - M, MONO, t["ink3"], esc(loc))
    )
    p.append(
        '<line x1="%d" y1="54" x2="%d" y2="54" stroke="%s" stroke-width="1"/>'
        % (M, W - M, t["line"])
    )

    # Left column: geometric VRDONS wordmark + role copy
    wm_svg, wm_w, wm_h = render_wordmark("VRDONS", M, 88, 0.72, t["ink"])
    p.append(wm_svg)

    # Accent underline bar spanning half wordmark + hairline (draws in left-to-right on load)
    rule_y = 88 + wm_h + 22
    p.append(_anim_wipe("header-rule-clip", M, rule_y - 2, 652 - M + 4, 8, dur_s=1.10))
    p.append('<g clip-path="url(#header-rule-clip)">')
    p.append(
        '<rect x="%d" y="%.1f" width="76" height="3" rx="1.5" fill="%s"/>'
        % (M, rule_y, t["accent"])
    )
    p.append(
        '<rect x="%d" y="%.1f" width="24" height="3" rx="1.5" fill="%s"/>'
        % (M + 82, rule_y, t["rust"])
    )
    p.append(
        '<line x1="%d" y1="%.1f" x2="652" y2="%.1f" stroke="%s" stroke-width="1"/>'
        % (M + 114, rule_y + 1.5, rule_y + 1.5, t["line"])
    )
    p.append("</g>")

    # Role & domain lines
    p.append(
        '<text x="%d" y="%.1f" font-family="%s" font-size="19" font-weight="600" '
        'fill="%s">Backend developer · TypeScript, Rust &amp; Linux</text>'
        % (M, rule_y + 42, SANS, t["ink"])
    )

    # Bottom-left coordinate tags
    meta_y = H - 32
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="11" fill="%s">'
        'HANDLE: @vrdons   ·   ORGS: %d   ·   PUBLIC REPOS: %d GH / %d GL</text>'
        % (M, meta_y, MONO, t["ink3"], org_count, gh_repos, gl_repos)
    )

    # Right column: technical schematic inset panel
    px, py, pw, ph = 696, 114, 456, 174
    p.append(
        '<rect x="%d" y="%d" width="%d" height="%d" rx="10" fill="%s" '
        'stroke="%s" stroke-width="1.2"/>' % (px, py, pw, ph, t["surface"], t["line"])
    )

    # Panel top bar
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="10.5" fill="%s" text-anchor="end">'
        'REV %s</text>' % (px + pw - 18, py + 23, MONO, t["accent"], esc(data["built_on"]))
    )
    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1"/>'
        % (px + 18, py + 34, px + pw - 18, py + 34, t["line2"])
    )

    # Forge summary cards (GitHub + GitLab only)
    ny = py + 52
    nw = pw - 36
    nh = 46
    nodes = [
        (px + 18, ny, nw, nh, "GITHUB", "github.com/vrdons", f"{gh_repos} repos · {gh_orgs} orgs", t["accent"]),
        (px + 18, ny + nh + 10, nw, nh, "GITLAB", "gitlab.com/vrdons", f"{gl_repos} repos · {gl_groups} grps", t["rust"]),
    ]

    for n_idx, (nx, n_y, node_w, node_h, top_lbl, sub_lbl, stat_lbl, col) in enumerate(nodes):
        p.append('<g opacity="1">%s' % _anim_reveal(0.15 + n_idx * 0.22, 0.65))
        p.append(
            '<rect x="%d" y="%d" width="%d" height="%d" rx="6" fill="%s" '
            'stroke="%s" stroke-width="1.2"/>' % (nx, n_y, node_w, node_h, t["bg"], t["line"])
        )
        p.append(
            '<rect x="%d" y="%d" width="3.5" height="%d" rx="1.5" fill="%s"/>'
            % (nx + 1, n_y + 8, node_h - 16, col)
        )
        p.append(
            '<text x="%d" y="%d" font-family="%s" font-size="11" font-weight="700" '
            'fill="%s">%s</text>' % (nx + 14, n_y + 20, MONO, t["ink"], esc(top_lbl))
        )
        p.append(
            '<text x="%d" y="%d" font-family="%s" font-size="10" fill="%s">%s</text>'
            % (nx + 14, n_y + 36, MONO, t["ink3"], esc(sub_lbl))
        )
        p.append(
            '<text x="%d" y="%d" font-family="%s" font-size="10.5" fill="%s" '
            'text-anchor="end">%s</text>'
            % (nx + node_w - 14, n_y + 27, MONO, t["ink2"], esc(stat_lbl))
        )
        p.append("</g>")

    return p, H, label


def build_header(theme_name: str, data: dict) -> str:
    body, h, label = _header_body(theme_name, data)
    return _standalone(THEMES[theme_name], h, label, body, grid=True)


# ---------------------------------------------------------------------------
# 2. Cross-Forge Activity KPI Plate
# ---------------------------------------------------------------------------
def _metrics_body(theme_name: str, data: dict) -> tuple[list[str], int, str]:
    t = THEMES[theme_name]
    H = 192
    c = data["counts"]
    gh_c = c["gh_contributions"]
    gl_c = c["gl_contributions"]
    total_c = gh_c + gl_c
    best = data["calendar"]["best_day"]
    best_date = datetime.strptime(best["date"], "%Y-%m-%d").strftime("%b %d, %Y")

    label = f"{total_c} contributions and {data['calendar']['active_days']} active days."
    p = _header_bar(t, "0x01", "Activity", "")

    cols = [
        (
            "CONTRIBUTIONS",
            _fmt_num(total_c),
            f"{_fmt_num(gh_c)} GH · {_fmt_num(gl_c)} GL",
            t["accent"],
        ),
        (
            "ACTIVE DAYS",
            _fmt_num(data["calendar"]["active_days"]),
            f"peak {_fmt_num(best['count'])} on {best_date}",
            t["rust"],
        ),
        (
            "GITHUB COMMITS",
            _fmt_num(c["gh_commits"]),
            f"{c['gh_prs']} PRs · {c['gh_issues']} issues",
            t["teal"],
        ),
        (
            "PUBLIC FOOTPRINT",
            f"{c['gh_repos'] + c['gl_repos']} repos",
            f"{c['gh_orgs']} GH orgs · {c['gl_groups']} GL groups",
            t["ink2"],
        ),
    ]

    col_w = CONTENT / 4
    base_y = 82
    for i, (label, val, sub, col) in enumerate(cols):
        cx = M + i * col_w
        if i > 0:
            p.append(
                '<line x1="%.1f" y1="74" x2="%.1f" y2="%d" stroke="%s" stroke-width="1"/>'
                % (cx, cx, H - 24, t["line2"])
            )
        pad = 0 if i == 0 else 24
        tx = cx + pad
        p.append(
            '<text x="%.1f" y="%d" font-family="%s" font-size="10.5" font-weight="600" '
            'letter-spacing="0.08em" fill="%s">%s</text>'
            % (tx, base_y + 12, MONO, t["ink3"], esc(label))
        )
        p.append(
            '<text x="%.1f" y="%d" font-family="%s" font-size="34" font-weight="700" '
            'fill="%s">%s</text>' % (tx, base_y + 54, SANS, t["ink"], esc(val))
        )
        p.append(
            '<text x="%.1f" y="%d" font-family="%s" font-size="12" fill="%s">%s</text>'
            % (tx, base_y + 78, MONO, t["ink2"], esc(sub))
        )
        # Small indicator underline on first cell showing GH vs GL ratio
        if i == 0 and total_c > 0:
            bar_w = col_w - 28
            gh_w = max(8.0, bar_w * (gh_c / total_c))
            gl_w = max(4.0, bar_w - gh_w - 3)
            p.append(
                '<rect x="%.1f" y="%d" width="%.1f" height="3.5" rx="1.5" fill="%s"/>'
                % (tx, base_y + 88, gh_w, t["accent"])
            )
            p.append(
                '<rect x="%.1f" y="%d" width="%.1f" height="3.5" rx="1.5" fill="%s"/>'
                % (tx + gh_w + 3, base_y + 88, gl_w, t["rust"])
            )
        else:
            p.append(
                '<rect x="%.1f" y="%d" width="28" height="3.5" rx="1.5" fill="%s"/>'
                % (tx, base_y + 88, col)
            )

    return p, H, label


def build_metrics(theme_name: str, data: dict) -> str:
    body, h, label = _metrics_body(theme_name, data)
    return _standalone(THEMES[theme_name], h, label, body)


# ---------------------------------------------------------------------------
# 3. Unified GitHub + GitLab Contribution Heatmap
# ---------------------------------------------------------------------------
def _calendar_body(theme_name: str, data: dict) -> tuple[list[str], int, str]:
    t = THEMES[theme_name]
    H = 264
    cal = data["calendar"]
    weeks = cal["weeks"]
    n_weeks = len(weeks)
    start_lbl = datetime.strptime(cal["start_date"], "%Y-%m-%d").strftime("%b %Y")
    end_lbl = datetime.strptime(cal["end_date"], "%Y-%m-%d").strftime("%b %Y")

    label = "Contribution calendar."
    p = _header_bar(t, "0x02", "Contributions", "")

    # Grid geometry
    left_pad = 36
    grid_x = M + left_pad
    grid_w = CONTENT - left_pad  # 1068
    step = grid_w / max(n_weeks, 1)
    cell = min(15.5, step - 3.8)
    row_step = cell + 4.0
    grid_y = 94

    # Weekday labels
    for wd, lbl in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        ly = grid_y + wd * row_step + cell * 0.78
        p.append(
            '<text x="%d" y="%.1f" font-family="%s" font-size="10.5" fill="%s">%s</text>'
            % (M, ly, MONO, t["ink3"], lbl)
        )

    # Determine quantile thresholds from positive daily counts
    pos = sorted(
        d["count"] for w in weeks for d in w if d["count"] > 0
    )
    if pos:
        q1 = pos[int(len(pos) * 0.25)]
        q2 = pos[int(len(pos) * 0.55)]
        q3 = pos[int(len(pos) * 0.85)]
    else:
        q1, q2, q3 = 1, 3, 8

    def level(cnt: int) -> int:
        if cnt <= 0:
            return 0
        if cnt <= q1:
            return 1
        if cnt <= q2:
            return 2
        if cnt <= q3:
            return 3
        return 4

    # Month labels + cells (50ms per week column, 7ms per day within column)
    last_month = None
    last_label_x = -999.0
    best_date = cal["best_day"]["date"]
    best_pos = None

    for wi, week in enumerate(weeks):
        x = grid_x + wi * step
        if week:
            first_day = week[0]["date"]
            m_key = first_day[:7]
            if m_key != last_month and x - last_label_x >= 44:
                m_lbl = datetime.strptime(first_day, "%Y-%m-%d").strftime("%b")
                p.append(
                    '<text x="%.1f" y="%d" font-family="%s" font-size="10.5" fill="%s">%s</text>'
                    % (x, grid_y - 10, MONO, t["ink3"], m_lbl)
                )
                last_month = m_key
                last_label_x = x
        for d in week:
            y = grid_y + d["weekday"] * row_step
            lvl = level(d["count"])
            fill = t["heat"][lvl]
            c_delay = wi * 0.05 + d["weekday"] * 0.007
            c_dur = 0.24
            c_total = c_delay + c_dur
            c_kt = c_delay / c_total
            anim = (
                '<animate attributeName="opacity" values="0;0;1" keyTimes="0;%.4f;1" '
                'dur="%.4fs" calcMode="spline" keySplines="0 0 1 1;0.16 1 0.3 1" fill="freeze"/>'
                % (c_kt, c_total)
            ) if c_delay > 0 else (
                '<animate attributeName="opacity" from="0" to="1" dur="%.4fs" '
                'calcMode="spline" keySplines="0.16 1 0.3 1" fill="freeze"/>'
                % c_dur
            )
            p.append(
                '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="%s" opacity="1">%s</rect>'
                % (x, y, cell, cell, fill, anim)
            )
            if d["date"] == best_date:
                best_pos = (x, y, wi, d["weekday"])

    # Highlight peak day: appears with its cell, fires a big pulse ring, then softly continues
    if best_pos:
        bx, by, best_wi, best_wd = best_pos
        best_appear = best_wi * 0.05 + best_wd * 0.007
        p.append(
            '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3.5" '
            'fill="none" stroke="%s" stroke-width="1.8" opacity="1">'
            '%s'
            '<animate attributeName="stroke-opacity" values="1;0.45;1" dur="3.4s" begin="%.3fs" repeatCount="indefinite"/>'
            '</rect>'
            % (bx - 1.2, by - 1.2, cell + 2.4, cell + 2.4, t["rust"], _anim_reveal(best_appear, 0.24), best_appear + 0.3)
        )
        pulse_begin = best_appear + 0.14
        p.append(
            '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3.5" '
            'fill="none" stroke="%s" stroke-width="2.6" opacity="0">'
            '<animate attributeName="x" values="%.1f;%.1f;%.1f" keyTimes="0;0.24;1" dur="4.8s" begin="%.3fs" calcMode="spline" keySplines="0.16 1 0.3 1;0 0 1 1" repeatCount="indefinite"/>'
            '<animate attributeName="y" values="%.1f;%.1f;%.1f" keyTimes="0;0.24;1" dur="4.8s" begin="%.3fs" calcMode="spline" keySplines="0.16 1 0.3 1;0 0 1 1" repeatCount="indefinite"/>'
            '<animate attributeName="width" values="%.1f;%.1f;%.1f" keyTimes="0;0.24;1" dur="4.8s" begin="%.3fs" calcMode="spline" keySplines="0.16 1 0.3 1;0 0 1 1" repeatCount="indefinite"/>'
            '<animate attributeName="height" values="%.1f;%.1f;%.1f" keyTimes="0;0.24;1" dur="4.8s" begin="%.3fs" calcMode="spline" keySplines="0.16 1 0.3 1;0 0 1 1" repeatCount="indefinite"/>'
            '<animate attributeName="rx" values="3.5;7;7" keyTimes="0;0.24;1" dur="4.8s" begin="%.3fs" repeatCount="indefinite"/>'
            '<animate attributeName="stroke-width" values="2.8;0.8;0.8" keyTimes="0;0.24;1" dur="4.8s" begin="%.3fs" repeatCount="indefinite"/>'
            '<animate attributeName="opacity" values="0;0.95;0;0" keyTimes="0;0.04;0.24;1" dur="4.8s" begin="%.3fs" repeatCount="indefinite"/>'
            '</rect>'
            % (
                bx - 1.2, by - 1.2, cell + 2.4, cell + 2.4, t["rust"],
                bx - 1.2, bx - 9.0, bx - 9.0, pulse_begin,
                by - 1.2, by - 9.0, by - 9.0, pulse_begin,
                cell + 2.4, cell + 18.0, cell + 18.0, pulse_begin,
                cell + 2.4, cell + 18.0, cell + 18.0, pulse_begin,
                pulse_begin,
                pulse_begin,
                pulse_begin,
            )
        )

    # Bottom footer strip
    fy = H - 24
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="11" fill="%s">'
        'Longest streak: %d days  ·  Peak day: %d (%s)</text>'
        % (
            M,
            fy,
            MONO,
            t["ink3"],
            cal["longest_streak"],
            cal["best_day"]["count"],
            best_date,
        )
    )

    # Color legend on bottom right
    lx = W - M - 140
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="10.5" fill="%s">Less</text>'
        % (lx - 34, fy, MONO, t["ink3"])
    )
    for i, col in enumerate(t["heat"]):
        p.append(
            '<rect x="%d" y="%d" width="12" height="12" rx="2.5" fill="%s"/>'
            % (lx + i * 16, fy - 10, col)
        )
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="10.5" fill="%s">More</text>'
        % (lx + 5 * 16 + 6, fy, MONO, t["ink3"])
    )

    return p, H, label


def build_calendar(theme_name: str, data: dict) -> str:
    body, h, label = _calendar_body(theme_name, data)
    return _standalone(THEMES[theme_name], h, label, body)


# ---------------------------------------------------------------------------
# 4. Language Composition & Forge Split
# ---------------------------------------------------------------------------
def _languages_body(theme_name: str, data: dict) -> tuple[list[str], int, str]:
    t = THEMES[theme_name]
    H = 270
    langs = data["languages"]  # list of {name, bytes, pct}
    total_bytes = sum(item["bytes"] for item in langs) or 1

    label = "Language composition."
    p = _header_bar(t, "0x03", "Languages", "")

    # Stacked proportion bar (omit negligible <0.5% slivers)
    bar_y = 82
    bar_h = 18
    gap = 3
    significant = [x for x in langs if (x["bytes"] / total_bytes) >= 0.005]
    top = significant[:6] if significant else langs[:6]
    shown_bytes = sum(item["bytes"] for item in top)
    other_bytes = total_bytes - shown_bytes
    segments = [(x["name"], x["bytes"], lang_color(x["name"], t, i)) for i, x in enumerate(top)]
    if other_bytes > 0 and (other_bytes / total_bytes) >= 0.005:
        segments.append(("Other", other_bytes, t["tail"]))
    bar_total = sum(s[1] for s in segments) or 1

    usable_w = CONTENT - gap * max(len(segments) - 1, 0)
    cur_x = float(M)
    seg_delay = 0.0
    seg_timings: list[tuple[float, float]] = []
    for idx, (name, bts, col) in enumerate(segments):
        frac = bts / bar_total
        sw = max(8.0, usable_w * frac)
        if idx == len(segments) - 1:
            sw = max(6.0, (M + CONTENT) - cur_x)
        seg_clip = f"lang-seg-clip-{idx}"
        seg_dur = round(0.25 + frac * 1.05, 2)
        p.append(_anim_wipe(seg_clip, cur_x, float(bar_y), sw, float(bar_h), dur_s=seg_dur, delay_s=seg_delay))
        p.append('<g clip-path="url(#%s)">' % seg_clip)
        p.append(
            '<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="4" fill="%s"/>'
            % (cur_x, bar_y, sw, bar_h, col)
        )
        p.append("</g>")
        seg_timings.append((seg_delay, seg_dur))
        seg_delay = round(seg_delay + seg_dur + 0.05, 2)
        cur_x += sw + gap

    # 2x3 language detail grid (sequential: each waits for previous + 50ms, distinct durations)
    grid_y = 128
    col_w = CONTENT / 3
    item_delay = 0.15
    for i, (name, bts, col) in enumerate(segments[:6]):
        row = i // 3
        col_i = i % 3
        lx = M + col_i * col_w
        ly = grid_y + row * 38
        frac = bts / bar_total
        pct = frac * 100.0
        right_pad = 0 if col_i == 2 else 32
        item_dur = round(0.22 + frac * 0.65, 2)
        p.append('<g opacity="1">%s' % _anim_reveal(item_delay, item_dur))
        item_delay = round(item_delay + item_dur + 0.05, 2)
        p.append(
            '<rect x="%.1f" y="%d" width="10" height="10" rx="2" fill="%s"/>'
            % (lx, ly - 9, col)
        )
        p.append(
            '<text x="%.1f" y="%d" font-family="%s" font-size="14" font-weight="600" '
            'fill="%s">%s</text>' % (lx + 18, ly, SANS, t["ink"], esc(name))
        )
        p.append(
            '<text x="%.1f" y="%d" font-family="%s" font-size="12" fill="%s" '
            'text-anchor="end">%.1f%%  ·  %s</text>'
            % (lx + col_w - right_pad, ly, MONO, t["ink3"], pct, _fmt_kb(bts))
        )
        p.append("</g>")

    # Bottom forge + org strip
    div_y = 204
    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1"/>'
        % (M, div_y, W - M, div_y, t["line2"])
    )
    # The language rows are intentionally the only footer content.

    return p, H, label


def build_languages(theme_name: str, data: dict) -> str:
    body, h, label = _languages_body(theme_name, data)
    return _standalone(THEMES[theme_name], h, label, body)


# ---------------------------------------------------------------------------
# 5. Stack & Environment Specification Plate
# ---------------------------------------------------------------------------
def _stack_body(theme_name: str, data: dict) -> tuple[list[str], int, str]:
    t = THEMES[theme_name]
    rows = data["stack"]
    row_h = 36
    top_y = 74
    H = top_y + len(rows) * row_h + 20

    label = (
        "Technical stack: languages, runtimes, databases, DevOps tools, "
        "and currently learning."
    )
    p = _header_bar(t, "0x04", "Stack", "")

    for idx, row in enumerate(rows):
        ry = top_y + idx * row_h
        if idx > 0:
            p.append(
                '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1"/>'
                % (M, ry, W - M, ry, t["line2"])
            )
        cy = ry + row_h / 2
        is_learning = row.get("learning", False)
        p.append(
            '<text x="%d" y="%.1f" font-family="%s" font-size="10.5" fill="%s">%02d</text>'
            % (M, cy + 4, MONO, t["ink3"], idx + 1)
        )
        p.append(
            '<text x="%d" y="%.1f" font-family="%s" font-size="13.5" font-weight="600" '
            'fill="%s">%s</text>' % (M + 30, cy + 4.5, SANS, t["ink"], esc(row["label"]))
        )

        px = M + 216
        for item_idx, item in enumerate(row["items"]):
            # Tight optical pill width for 11.5px monospace labels (dot + 20px left + 12px right)
            pw = max(42, int(len(item) * 7.2 + 32))
            pill_fill = t["bg"] if is_learning else t["surface"]
            pill_stroke = t["rust"] if is_learning else t["line"]
            dot_col = t["rust"] if is_learning else t["accent"]
            dot_delay = idx * 0.3 + item_idx * 0.22
            if is_learning:
                p.append(
                    '<rect x="%d" y="%.1f" width="%d" height="23" rx="5" fill="%s" '
                    'stroke="%s" stroke-width="1" stroke-dasharray="3 2.5">'
                    '<animate attributeName="stroke-dashoffset" from="0" to="-11" dur="1.6s" repeatCount="indefinite"/>'
                    '</rect>'
                    % (px, cy - 11.5, pw, pill_fill, pill_stroke)
                )
                p.append(
                    '<circle cx="%d" cy="%.1f" r="2.5" fill="%s"/>'
                    % (px + 11, cy, dot_col)
                )
            else:
                p.append(
                    '<rect x="%d" y="%.1f" width="%d" height="23" rx="5" fill="%s" '
                    'stroke="%s" stroke-width="1"/>'
                    % (px, cy - 11.5, pw, pill_fill, pill_stroke)
                )
                p.append(
                    '<circle cx="%d" cy="%.1f" r="2.5" fill="%s"/>'
                    % (px + 11, cy, dot_col)
                )
            p.append(
                '<text x="%d" y="%.1f" font-family="%s" font-size="11.5" fill="%s">%s</text>'
                % (px + 20, cy + 4, MONO, t["ink"], esc(item))
            )
            px += pw + 8

    return p, H, label


def build_stack(theme_name: str, data: dict) -> str:
    body, h, label = _stack_body(theme_name, data)
    return _standalone(THEMES[theme_name], h, label, body)


# ---------------------------------------------------------------------------
# 6. Profiles card (Discord presence via Lanyard + public Telegram page)
# ---------------------------------------------------------------------------
def _profile_avatar(t: dict, cx: int, cy: int, r: int, data: dict, clip_id: str) -> list[str]:
    out = []
    avatar_data = data.get("avatar_data", "")
    avatar_mime = data.get("avatar_mime", "image/png")
    if avatar_data:
        out.append(
            '<defs><clipPath id="%s"><circle cx="%d" cy="%d" r="%d"/></clipPath></defs>'
            % (clip_id, cx, cy, r)
        )
        out.append(
            '<image x="%d" y="%d" width="%d" height="%d" preserveAspectRatio="xMidYMid slice" '
            'href="data:%s;base64,%s" clip-path="url(#%s)"/>'
            % (cx - r, cy - r, 2 * r, 2 * r, avatar_mime, avatar_data, clip_id)
        )
    else:
        out.append(
            '<circle cx="%d" cy="%d" r="%d" fill="%s"/>'
            % (cx, cy, r, t["surface"])
        )
        out.append(
            '<text x="%d" y="%d" font-family="%s" font-size="11" text-anchor="middle" '
            'fill="%s">NO AVATAR</text>' % (cx, cy + 4, MONO, t["ink3"])
        )
    out.append(
        '<circle cx="%d" cy="%d" r="%d" fill="none" stroke="%s" stroke-width="2"/>'
        % (cx, cy, r, t["line"])
    )
    return out


def _spotify_mark(cx: float, cy: float, r: float) -> list[str]:
    s = r / 12.0
    return [
        '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#1db954"/>' % (cx, cy, r),
        '<g transform="translate(%.1f %.1f) scale(%.4f)" fill="none" '
        'stroke="#ffffff" stroke-linecap="round">' % (cx, cy, s),
        '<path d="M-5.8,-2.2 C-1.8,-3.5 2.8,-3.1 6.2,-1.1" stroke-width="2.1"/>',
        '<path d="M-4.8,0.8 C-1.5,-0.2 2.2,0.1 5.0,1.8" stroke-width="1.75"/>',
        '<path d="M-3.8,3.6 C-1.1,2.8 1.8,3.0 3.9,4.3" stroke-width="1.45"/>',
        "</g>",
    ]


def _trunc(text: str, limit: int) -> str:
    text = str(text or "").strip()
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "\u2026"


def _profiles_body(theme_name: str, data: dict) -> tuple[list[str], int, str]:
    t = THEMES[theme_name]
    d = data.get("discord", {})
    tg = data.get("telegram", {})
    email = data.get("email", "")
    rpcs = (d.get("rpcs") or ([d["rpc"]] if d.get("rpc") else []))[:9]
    rpc_rows = [rpcs[i : i + 3] for i in range(0, len(rpcs), 3)]
    row_gap = 12
    multi_row = len(rpcs) > 3

    def _collect_rpc_lines(rpc: dict, wrap_chars: int, single_col: bool) -> list[tuple[str, str, str, float]]:
        """Collect wrapped detail lines (text, font, color_key, font_size)."""
        name_l = (rpc.get("name") or "").strip().lower()
        seen: set[str] = {name_l} if name_l else set()
        raw_items = [
            (rpc.get("details") or "", SANS if single_col else MONO, "ink2", 14.5 if single_col else 13.0, 2),
            (rpc.get("state") or "", MONO, "ink3", 13.0 if single_col else 12.0, 2),
            (rpc.get("large_text") or "", MONO, "ink3", 12.0 if single_col else 11.5, 1),
        ]
        out: list[tuple[str, str, str, float]] = []
        max_total = 4
        for raw, font, col_key, sz, max_wraps in raw_items:
            val = " ".join(str(raw).split())
            if not val:
                continue
            low = val.lower()
            if low in seen:
                continue
            seen.add(low)
            wrapped = textwrap.wrap(
                val,
                width=wrap_chars,
                break_long_words=True,
                break_on_hyphens=False,
            )
            if len(wrapped) > max_wraps:
                wrapped = wrapped[:max_wraps]
                wrapped[-1] = _trunc(wrapped[-1], max(8, wrap_chars - 1))
            for part in wrapped:
                out.append((part, font, col_key, sz))
                if len(out) >= max_total:
                    return out
        return out

    row_layouts: list[tuple[int, int, list[tuple[dict, list[tuple[str, str, str, float]]]]]] = []
    for row in rpc_rows:
        n_cols = 3 if multi_row else len(row)
        single_col = n_cols == 1
        wrap_chars = 86 if n_cols == 1 else (46 if n_cols == 2 else 28)
        card_entries: list[tuple[dict, list[tuple[str, str, str, float]]]] = []
        max_lines = 0
        for rpc in row:
            lines = _collect_rpc_lines(rpc, wrap_chars, single_col)
            max_lines = max(max_lines, len(lines))
            card_entries.append((rpc, lines))
        if single_col:
            row_h = {0: 92, 1: 96, 2: 106, 3: 124, 4: 142}.get(max_lines, 142)
        else:
            row_h = {0: 88, 1: 96, 2: 112, 3: 132, 4: 150}.get(max_lines, 150)
        row_layouts.append((n_cols, row_h, card_entries))

    rpc_top_y = 238
    rpc_total_h = (
        sum(rh for _, rh, _ in row_layouts) + row_gap * (len(row_layouts) - 1)
        if row_layouts
        else 0
    )
    H = rpc_top_y + rpc_total_h + 68 if row_layouts else 268

    discord_user = d.get("username", "irealvrdons")
    discord_name = d.get("display_name", "Project #19")
    tg_user = tg.get("username", "irealvrdons")
    tg_name = tg.get("display_name", "Vrdons")

    aria_label = f"Discord and Telegram profiles for {discord_name} and {tg_name}, contact {email}."
    p = _header_bar(t, "0x05", "Profiles", "CONTACT")

    col_w = (CONTENT - 48) / 2
    col1 = M
    col2 = M + col_w + 48
    p.append(
        '<line x1="%.1f" y1="80" x2="%.1f" y2="204" stroke="%s" stroke-width="1"/>'
        % (M + col_w + 24, M + col_w + 24, t["line2"])
    )

    status = (d.get("status") or "offline").lower()
    status_color = {
        "online": t["teal"],
        "idle": t["rust"],
        "dnd": "#e5484d",
    }.get(status, t["ink3"])
    status_label = "do not disturb" if status == "dnd" else status
    custom_status = (d.get("custom_status") or "").strip()
    custom_emoji = (d.get("custom_emoji") or "").strip()
    if custom_status and custom_emoji:
        discord_meta = _trunc(f"{custom_emoji} {custom_status}", 46)
    elif custom_status:
        discord_meta = _trunc(custom_status, 46)
    else:
        discord_meta = status_label

    columns = [
        (
            col1,
            "DISCORD",
            discord_name,
            f"@{discord_user}",
            status_color,
            discord_meta,
            d,
            d.get("avatar_mime", "image/png"),
            "discord-avatar",
        ),
        (
            col2,
            "TELEGRAM",
            tg_name,
            f"@{tg_user}",
            t["accent"],
            f"t.me/{tg_user}",
            tg,
            tg.get("avatar_mime", "image/jpeg"),
            "telegram-avatar",
        ),
    ]

    for (cx, col_label, name, handle, dot_color, meta, profile, mime, clip_id) in columns:
        p.append(
            '<text x="%d" y="86" font-family="%s" font-size="10.5" font-weight="600" '
            'letter-spacing="0.08em" fill="%s">%s</text>'
            % (cx, MONO, t["ink3"], esc(col_label))
        )
        p += _profile_avatar(
            t,
            cx + 46,
            146,
            46,
            {"avatar_data": profile.get("avatar_data", ""), "avatar_mime": mime},
            clip_id,
        )
        tx = cx + 114
        p.append(
            '<text x="%d" y="134" font-family="%s" font-size="24" font-weight="700" '
            'fill="%s">%s</text>' % (tx, SANS, t["ink"], esc(name))
        )
        p.append(
            '<text x="%d" y="160" font-family="%s" font-size="14.5" fill="%s">%s</text>'
            % (tx, MONO, t["ink3"], esc(handle))
        )
        p.append(
            '<circle cx="%d" cy="185" r="4" fill="%s"/>' % (tx + 4, dot_color)
        )
        p.append(
            '<text x="%d" y="190" font-family="%s" font-size="12.5" fill="%s">%s</text>'
            % (tx + 16, MONO, t["ink2"], esc(meta))
        )

    if row_layouts:
        cur_y = rpc_top_y
        idx = 0
        for n_cols, box_h, card_entries in row_layouts:
            box_y = cur_y
            cur_y += box_h + row_gap
            gap = 12 if n_cols == 3 else 14
            card_w = (CONTENT - gap * (n_cols - 1)) / n_cols
            for c_idx, (rpc, lines) in enumerate(card_entries):
                bx = M + c_idx * (card_w + gap)
                bw = card_w
                is_spotify = bool(rpc.get("is_spotify")) or (
                    (rpc.get("name") or "").lower() == "spotify"
                )
                p.append(
                    '<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="10" fill="%s" '
                    'stroke="%s" stroke-width="1"/>'
                    % (bx, box_y, bw, box_h, t["surface"], t["line"])
                )
                isize = 68 if n_cols == 1 else (62 if n_cols == 2 else 56)
                ix = bx + (14 if n_cols == 1 else 12)
                iy = box_y + (box_h - isize) / 2
                large_data = rpc.get("large_image_data", "")
                large_mime = rpc.get("large_image_mime", "image/png")
                lclip = f"rpc-large-clip-{idx}"
                sclip = f"rpc-small-clip-{idx}"
                if large_data:
                    p.append(
                        '<defs><clipPath id="%s"><rect x="%.1f" y="%.1f" width="%d" '
                        'height="%d" rx="8"/></clipPath></defs>' % (lclip, ix, iy, isize, isize)
                    )
                    p.append(
                        '<image x="%.1f" y="%.1f" width="%d" height="%d" preserveAspectRatio="xMidYMid slice" '
                        'href="data:%s;base64,%s" clip-path="url(#%s)"/>'
                        % (ix, iy, isize, isize, large_mime, large_data, lclip)
                    )
                    p.append(
                        '<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="8" fill="none" '
                        'stroke="%s" stroke-width="1"/>' % (ix, iy, isize, isize, t["line"])
                    )
                elif is_spotify:
                    p.append(
                        '<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="8" fill="%s" '
                        'stroke="%s" stroke-width="1"/>'
                        % (ix, iy, isize, isize, t["surface2"], t["line"])
                    )
                    p += _spotify_mark(ix + isize / 2, iy + isize / 2, isize * 0.34)
                else:
                    monogram = esc((rpc.get("name") or "RP")[:2].upper())
                    p.append(
                        '<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="8" fill="%s" '
                        'stroke="%s" stroke-width="1"/>'
                        % (ix, iy, isize, isize, t["surface2"], t["line"])
                    )
                    p.append(
                        '<text x="%.1f" y="%.1f" font-family="%s" font-size="%d" font-weight="700" '
                        'text-anchor="middle" fill="%s">%s</text>'
                        % (
                            ix + isize / 2,
                            iy + isize * 0.62,
                            MONO,
                            18 if n_cols == 1 else 15,
                            t["accent"],
                            monogram,
                        )
                    )

                small_data = rpc.get("small_image_data", "")
                small_mime = rpc.get("small_image_mime", "image/png")
                sr = 12 if n_cols == 1 else (11 if n_cols == 2 else 10)
                scx, scy = ix + isize - 3, iy + isize - 3
                if small_data:
                    p.append(
                        '<circle cx="%.1f" cy="%.1f" r="%d" fill="%s"/>'
                        % (scx, scy, sr + 2, t["surface"])
                    )
                    p.append(
                        '<defs><clipPath id="%s"><circle cx="%.1f" cy="%.1f" r="%d"/>'
                        '</clipPath></defs>' % (sclip, scx, scy, sr)
                    )
                    p.append(
                        '<image x="%.1f" y="%.1f" width="%d" height="%d" preserveAspectRatio="xMidYMid slice" '
                        'href="data:%s;base64,%s" clip-path="url(#%s)"/>'
                        % (scx - sr, scy - sr, 2 * sr, 2 * sr, small_mime, small_data, sclip)
                    )
                    p.append(
                        '<circle cx="%.1f" cy="%.1f" r="%d" fill="none" stroke="%s" stroke-width="1.2"/>'
                        % (scx, scy, sr, t["line"])
                    )
                elif is_spotify and large_data:
                    p.append(
                        '<circle cx="%.1f" cy="%.1f" r="%d" fill="%s"/>'
                        % (scx, scy, sr + 2, t["surface"])
                    )
                    p += _spotify_mark(scx, scy, sr)

                kind_raw = (rpc.get("kind") or "ACTIVE").strip()
                kind = kind_raw.upper()
                kind_title = kind_raw.capitalize()
                if is_spotify:
                    pill_bg = "#132a1e" if theme_name == "dark" else "#dcfce7"
                    pill_fg = "#1ed760" if theme_name == "dark" else "#15803d"
                elif kind == "STREAMING":
                    pill_bg, pill_fg = t["rust_soft"], t["rust"]
                else:
                    pill_bg, pill_fg = t["accent_soft"], t["accent"]

                if n_cols == 1:
                    rtx = ix + isize + 22
                    block_h = 22 + (24 + (len(lines) - 1) * 20 if lines else 0)
                    row1_y = box_y + int((box_h - block_h) / 2) + 16
                    app_name = _trunc(rpc.get("name", ""), 54)
                    p.append(
                        '<text x="%.1f" y="%d" font-family="%s" font-size="17" font-weight="700">'
                        '<tspan fill="%s">%s</tspan>'
                        '<tspan fill="%s" dx="5">·</tspan>'
                        '<tspan fill="%s" dx="5">%s</tspan>'
                        '</text>'
                        % (rtx, row1_y, SANS, pill_fg, esc(kind_title), t["ink3"], t["ink"], esc(app_name))
                    )
                    for l_idx, (l_text, l_font, l_col, l_sz) in enumerate(lines):
                        p.append(
                            '<text x="%.1f" y="%d" font-family="%s" font-size="%.1f" fill="%s">%s</text>'
                            % (rtx, row1_y + 24 + l_idx * 20, l_font, l_sz, t[l_col], esc(l_text))
                        )
                    small_lbl = (rpc.get("small_text") or "").strip()
                    right_tag = (
                        small_lbl.upper()
                        if small_lbl and small_lbl.lower() != (rpc.get("name") or "").strip().lower()
                        else "DISCORD RPC"
                    )
                    right_top_y = box_y + (int(box_h / 2) - 8 if rpc.get("elapsed") else int(box_h / 2 + 4))
                    p.append(
                        '<text x="%.1f" y="%d" font-family="%s" font-size="10" font-weight="600" '
                        'letter-spacing="0.08em" text-anchor="end" fill="%s">%s</text>'
                        % (bx + bw - 16, right_top_y, MONO, t["ink3"], esc(_trunc(right_tag, 24)))
                    )
                    if rpc.get("elapsed"):
                        p.append(
                            '<text x="%.1f" y="%d" font-family="%s" font-size="12" text-anchor="end" '
                            'fill="%s">%s</text>'
                            % (bx + bw - 16, right_top_y + 22, MONO, pill_fg, esc(rpc["elapsed"]))
                        )
                else:
                    rtx = ix + isize + 16
                    name_max = 36 if n_cols == 2 else 22
                    has_elapsed = bool(rpc.get("elapsed"))
                    meta_h = 16 if has_elapsed else 0
                    block_h = meta_h + 20 + (22 + (len(lines) - 1) * 18 if lines else 0)
                    top_y = box_y + int((box_h - block_h) / 2) + 12
                    if has_elapsed:
                        p.append(
                            '<text x="%.1f" y="%d" font-family="%s" font-size="10.5" text-anchor="end" '
                            'fill="%s">%s</text>'
                            % (bx + bw - 12, top_y, MONO, pill_fg, esc(_trunc(rpc["elapsed"], 18)))
                        )
                    title_y = top_y + (18 if has_elapsed else 6)
                    app_name = _trunc(rpc.get("name", ""), name_max)
                    p.append(
                        '<text x="%.1f" y="%d" font-family="%s" font-size="%s" font-weight="700">'
                        '<tspan fill="%s">%s</tspan>'
                        '<tspan fill="%s" dx="4">·</tspan>'
                        '<tspan fill="%s" dx="4">%s</tspan>'
                        '</text>'
                        % (
                            rtx,
                            title_y,
                            SANS,
                            "15.5" if n_cols == 2 else "14.5",
                            pill_fg,
                            esc(kind_title),
                            t["ink3"],
                            t["ink"],
                            esc(app_name),
                        )
                    )
                    for l_idx, (l_text, l_font, l_col, l_sz) in enumerate(lines):
                        p.append(
                            '<text x="%.1f" y="%d" font-family="%s" font-size="%.1f" fill="%s">%s</text>'
                            % (rtx, title_y + 21 + l_idx * 18, l_font, l_sz, t[l_col], esc(l_text))
                        )
                prog = rpc.get("progress")
                if isinstance(prog, (int, float)):
                    track_x = bx + 12
                    track_w = bw - 24
                    track_y = box_y + box_h - 6
                    fill_w = max(6.0, track_w * max(0.0, min(1.0, float(prog))))
                    p.append(
                        '<rect x="%.1f" y="%d" width="%.1f" height="2.2" rx="1.1" fill="%s" opacity="0.5"/>'
                        % (track_x, track_y, track_w, t["line"])
                    )
                    p.append(
                        '<rect x="%.1f" y="%d" width="%.1f" height="2.2" rx="1.1" fill="%s"/>'
                        % (track_x, track_y, fill_w, pill_fg)
                    )
                idx += 1

    div_y = H - 50
    footer_y = H - 24
    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1"/>'
        % (M, div_y, W - M, div_y, t["line2"])
    )
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="10.5" font-weight="600" '
        'letter-spacing="0.08em" fill="%s">EMAIL</text>' % (M, footer_y, MONO, t["ink3"])
    )
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="13" fill="%s">%s</text>'
        % (M + 64, footer_y, MONO, t["ink"], esc(email))
    )
    p.append(
        '<text x="%d" y="%d" font-family="%s" font-size="11.5" fill="%s" '
        'text-anchor="end">github.com/vrdons · gitlab.com/vrdons</text>'
        % (W - M, footer_y, MONO, t["ink3"])
    )
    return p, H, aria_label


def build_profiles(theme_name: str, data: dict) -> str:
    body, h, label = _profiles_body(theme_name, data)
    return _standalone(THEMES[theme_name], h, label, body)


# ---------------------------------------------------------------------------
# 7. Supporters / Stargazers (clean grid cards + forge repo breakdown)
# ---------------------------------------------------------------------------
def _supporter_tile_avatar(
    t: dict, x: float, y: float, size: int, person: dict, clip_id: str
) -> list[str]:
    out = []
    avatar_data = person.get("avatar_data", "")
    avatar_mime = person.get("avatar_mime", "image/png")
    if avatar_data:
        out.append(
            '<defs><clipPath id="%s"><rect x="%.1f" y="%.1f" width="%d" '
            'height="%d" rx="7"/></clipPath></defs>' % (clip_id, x, y, size, size)
        )
        out.append(
            '<image x="%.1f" y="%.1f" width="%d" height="%d" preserveAspectRatio="xMidYMid slice" '
            'href="data:%s;base64,%s" clip-path="url(#%s)"/>'
            % (x, y, size, size, avatar_mime, avatar_data, clip_id)
        )
    else:
        initials = esc((person.get("login") or "?")[:2].upper())
        out.append(
            '<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="7" fill="%s"/>'
            % (x, y, size, size, t["surface2"])
        )
        out.append(
            '<text x="%.1f" y="%.1f" font-family="%s" font-size="12" font-weight="700" '
            'text-anchor="middle" fill="%s">%s</text>'
            % (x + size / 2, y + size * 0.64, SANS, t["ink2"], initials)
        )
    out.append(
        '<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="7" fill="none" '
        'stroke="%s" stroke-width="1"/>' % (x, y, size, size, t["line"])
    )
    return out


def _supporters_body(theme_name: str, data: dict) -> tuple[list[str], int, str]:
    t = THEMES[theme_name]
    info = data.get("supporters", {})
    people = (info.get("people") or [])[:12]
    all_starred = [r for r in (info.get("repos") or []) if r.get("stars", 0) > 0]
    github_repos = [r for r in all_starred if r.get("source") == "github"][:4]
    gitlab_repos = [r for r in all_starred if r.get("source") == "gitlab"][:4]
    total_stars = info.get("total_stars", 0)
    supporters = info.get("supporters", len(info.get("people") or []))

    label = (
        f"GitHub and GitLab stargazers ranked by stars given: {total_stars} total stars "
        f"from {supporters} supporters."
    )
    p = _header_bar(t, "0x06", "Contributors", "")

    grid_top = 80
    cols = 4
    gap_x = 14
    gap_y = 12
    tile_w = (CONTENT - gap_x * (cols - 1)) / cols
    tile_h = 56
    rows = max(1, (len(people) + cols - 1) // cols) if people else 1
    grid_bottom = grid_top + rows * tile_h + (rows - 1) * gap_y
    div_y = grid_bottom + 24
    summary_y = div_y + 24
    n_repo_rows = max(len(github_repos), len(gitlab_repos), 1)
    footer_bottom = max(summary_y + 92, summary_y + 28 + (n_repo_rows - 1) * 21 + 24)
    H = footer_bottom + 14

    if people:
        for i, person in enumerate(people):
            r_idx = i // cols
            c_idx = i % cols
            tx = M + c_idx * (tile_w + gap_x)
            ty = grid_top + r_idx * (tile_h + gap_y)
            stars = max(1, int(person.get("stars", 1)))
            is_top = i == 0
            border_col = "#f5c542" if is_top else t["line"]
            star_col = "#f5c542" if is_top else t["ink2"]
            source_raw = str(person.get("source", "github")).upper()
            if "GITHUB" in source_raw and "GITLAB" in source_raw:
                forge_lbl = "GH + GL"
            elif "GITLAB" in source_raw:
                forge_lbl = "GITLAB"
            else:
                forge_lbl = "GITHUB"

            p.append('<g opacity="1">%s' % _anim_reveal(i * 0.10, 0.55))
            pulse_delay = i * 0.35
            if is_top:
                p.append(
                    '<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="8" fill="%s" '
                    'stroke="%s" stroke-width="%.1f">'
                    '<animate attributeName="stroke-opacity" values="1;0.35;1" dur="2.8s" begin="%.2fs" repeatCount="indefinite"/>'
                    '</rect>'
                    % (tx, ty, tile_w, tile_h, t["surface"], border_col, 1.4, pulse_delay)
                )
                p.append(
                    '<rect x="%.1f" y="%d" width="3" height="%d" rx="1.5" fill="#f5c542">'
                    '<animate attributeName="opacity" values="1;0.35;1" dur="2.8s" begin="%.2fs" repeatCount="indefinite"/>'
                    '</rect>'
                    % (tx + 1, ty + 10, tile_h - 20, pulse_delay)
                )
            else:
                p.append(
                    '<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="8" fill="%s" '
                    'stroke="%s" stroke-width="%.1f">'
                    '<animate attributeName="stroke-opacity" values="1;0.35;1" dur="3.0s" begin="%.2fs" repeatCount="indefinite"/>'
                    '</rect>'
                    % (tx, ty, tile_w, tile_h, t["surface"], border_col, 1.0, pulse_delay)
                )
            p += _supporter_tile_avatar(t, tx + 11, ty + 10, 36, person, f"contrib-avatar-{i}")
            text_x = tx + 57
            pname = _trunc(person.get("login", ""), 16)
            p.append(
                '<text x="%.1f" y="%d" font-family="%s" font-size="13" font-weight="600" '
                'fill="%s">%s</text>'
                % (text_x, ty + 25, SANS, t["ink"], esc(pname))
            )
            p.append(
                '<text x="%.1f" y="%d" font-family="%s" font-size="9.5" letter-spacing="0.06em" '
                'fill="%s">%s</text>'
                % (text_x, ty + 41, MONO, t["ink3"], esc(forge_lbl))
            )
            p.append(
                '<text x="%.1f" y="%d" font-family="%s" font-size="12" font-weight="600" '
                'text-anchor="end" fill="%s">%d ★</text>'
                % (tx + tile_w - 12, ty + 33, MONO, star_col, stars)
            )
            p.append(
                '<title>%s · %d star%s · %s</title>'
                % (
                    esc(person.get("login", "")),
                    stars,
                    "" if stars == 1 else "s",
                    esc(source_raw),
                )
            )
            p.append("</g>")
    else:
        p.append(
            '<text x="%d" y="%d" font-family="%s" font-size="12" text-anchor="middle" '
            'fill="%s">NO STARGAZERS YET</text>'
            % ((M + W - M) // 2, grid_top + 34, MONO, t["ink3"])
        )

    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1"/>'
        % (M, div_y, W - M, div_y, t["line2"])
    )
    p.append(
        '<line x1="228" y1="%d" x2="228" y2="%d" stroke="%s" stroke-width="1"/>'
        % (div_y + 12, H - 20, t["line2"])
    )

    for sy, label_text, value in (
        (summary_y, "TOTAL STARS", total_stars),
        (summary_y + 58, "SUPPORTERS", supporters),
    ):
        p.append(
            '<text x="%d" y="%d" font-family="%s" font-size="10.5" font-weight="600" '
            'letter-spacing="0.08em" fill="%s">%s</text>'
            % (M, sy, MONO, t["ink3"], label_text)
        )
        p.append(
            '<text x="%d" y="%d" font-family="%s" font-size="28" font-weight="700" '
            'fill="%s">%s</text>'
            % (M, sy + 30, SANS, t["ink"], esc(value))
        )

    def draw_repo_column(x: int, col_w: int, heading: str, entries: list[dict]):
        p.append(
            '<text x="%d" y="%d" font-family="%s" font-size="10.5" font-weight="600" '
            'letter-spacing="0.08em" fill="%s">STARS BY %s</text>'
            % (x, summary_y, MONO, t["ink3"], heading)
        )
        if not entries:
            p.append(
                '<text x="%d" y="%d" font-family="%s" font-size="11.5" fill="%s">None yet</text>'
                % (x, summary_y + 28, MONO, t["ink3"])
            )
            return
        for idx, repo in enumerate(entries):
            ry = summary_y + 28 + idx * 21
            name = _trunc(repo.get("name", "project"), 38)
            lang = (repo.get("language") or "").strip()
            col = lang_color(lang, t, idx) if lang else t["ink3"]
            p.append(
                '<rect x="%d" y="%d" width="8" height="8" rx="2" fill="%s">'
                '<title>%s</title></rect>'
                % (x, ry - 8, col, esc(lang or "Text"))
            )
            p.append(
                '<text x="%d" y="%d" font-family="%s" font-size="11.5" fill="%s">%s</text>'
                % (x + 16, ry, MONO, t["ink2"], esc(name))
            )
            p.append(
                '<text x="%d" y="%d" font-family="%s" font-size="11.5" fill="%s" '
                'text-anchor="end">%d ★</text>'
                % (x + col_w, ry, MONO, t["ink"], int(repo.get("stars", 0)))
            )

    draw_repo_column(264, 420, "GITHUB", github_repos)
    draw_repo_column(732, 420, "GITLAB", gitlab_repos)
    return p, H, label


def build_supporters(theme_name: str, data: dict) -> str:
    body, h, label = _supporters_body(theme_name, data)
    return _standalone(THEMES[theme_name], h, label, body)


def render_profiles(data: dict) -> dict[str, str]:
    """Return mapping of filename -> SVG text for the Discord/Telegram card."""
    return {
        f"profiles-{theme_name}.svg": build_profiles(theme_name, data)
        for theme_name in ("dark", "light")
    }


def render_all(data: dict) -> dict[str, str]:
    """Return mapping of filename -> SVG text for every card plus full profile."""
    builders = {
        "header": build_header,
        "metrics": build_metrics,
        "calendar": build_calendar,
        "languages": build_languages,
        "stack": build_stack,
        "supporters": build_supporters,
    }
    out = {}
    for name, fn in builders.items():
        for theme_name in ("dark", "light"):
            out[f"{name}-{theme_name}.svg"] = fn(theme_name, data)
    out.update(render_profiles(data))
    for theme_name in ("dark", "light"):
        out[f"profile-{theme_name}.svg"] = build_profile(theme_name, data)
    return out


def build_profile(theme_name: str, data: dict) -> str:
    """Single tall SVG stacking every section into one seamless blueprint card."""
    t = THEMES[theme_name]
    sections = [
        _header_body(theme_name, data, full_corners=False),
        _metrics_body(theme_name, data),
        _calendar_body(theme_name, data),
        _languages_body(theme_name, data),
        _stack_body(theme_name, data),
        _profiles_body(theme_name, data),
        _supporters_body(theme_name, data),
    ]
    total_h = sum(section[1] for section in sections)
    hero_h = sections[0][1]
    label = (
        "vrdons — TypeScript and Rust developer on Arch Linux: activity, "
        "contributions, languages, stack, contact profiles, and stargazers."
    )
    p = _svg_open(W, total_h, label)
    p.append(
        "<defs>"
        '<pattern id="bpgrid" width="24" height="24" patternUnits="userSpaceOnUse">'
        '<path d="M 24 0 L 0 0 0 24" fill="none" stroke="%s" stroke-width="0.75"/>'
        "</pattern>"
        '<clipPath id="cardclip">'
        '<rect x="1" y="1" width="%.1f" height="%.1f" rx="%.1f"/>'
        "</clipPath>"
        "</defs>" % (t["grid"], W - 2, total_h - 2, R - 1)
    )
    p += _plate(t, W, total_h)
    p.append(
        '<rect x="1" y="1" width="%.1f" height="%.1f" fill="url(#bpgrid)" '
        'clip-path="url(#cardclip)" opacity="0.75"/>' % (W - 2, hero_h - 1)
    )
    y = 0
    for i, (body, h, _) in enumerate(sections):
        if i > 0:
            p.append(
                '<line x1="1" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="1"/>'
                % (y, W - 1, y, t["line"])
            )
        p.append('<g transform="translate(0 %d)">' % y)
        p += body
        p.append("</g>")
        y += h
    p.append("</svg>")
    return "\n".join(p)
