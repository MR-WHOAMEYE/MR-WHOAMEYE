#!/usr/bin/env python3
"""
Generates live GitHub Activity, Tech Stack, Contributions, and
Repositories / Starred button SVGs for MR-WHOAMEYE using GitHub's GraphQL API
with cursor pagination and consistent repository exclusions.
"""
import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "MR-WHOAMEYE")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

ACADEMIC_NAME_PATTERNS = [
    r"^[A-Z]{2,4}\d{3,4}(?:[-_].*)?$",   # Course codes (e.g., CSA0471, DSA0503)
    r"^(?:8085|8086)[-_]",                # Microprocessor lab repos
    r"^LOGIC[-_]GATE$",                   # Digital logic lab
    r"^Computer[-_]network$",             # Coursework repo
    r"^fun\d+$",                          # Scratch / empty test repo
]
ACADEMIC_DESC_KEYWORDS = ("CSA1266", "COMPUTER-ARCHITECTURE", "COURSEWORK", "ASSIGNMENT")

THEMES = {
    "dark": {
        "bg": "#09090B", "surface": "#111114", "surface2": "#18181C",
        "border": "#27272A", "border_strong": "#3F3F46",
        "text": "#FAFAFA", "text_muted": "#A1A1AA", "text_dim": "#71717A",
        "accent": "#F59E0B", "accent2": "#10B981",
        "iso_top": ["#1C1C22", "#3F3A26", "#785A18", "#B47B0E", "#F59E0B"],
        "iso_left": ["#141418", "#2E2A1C", "#5A4312", "#8A5E0A", "#D97706"],
        "iso_right": ["#101014", "#242116", "#47350E", "#6E4B08", "#B45309"],
        "bar_colors": ["#F59E0B", "#E4E4E7", "#A1A1AA", "#10B981", "#71717A", "#52525B", "#3F3F46"],
    },
    "light": {
        "bg": "#FAFAFA", "surface": "#FFFFFF", "surface2": "#F4F4F5",
        "border": "#E4E4E7", "border_strong": "#D4D4D8",
        "text": "#09090B", "text_muted": "#52525B", "text_dim": "#71717A",
        "accent": "#D97706", "accent2": "#059669",
        "iso_top": ["#E4E4E7", "#FDE68A", "#FBBF24", "#D97706", "#92400E"],
        "iso_left": ["#D4D4D8", "#FCD34D", "#F59E0B", "#B45309", "#78350F"],
        "iso_right": ["#C4C4CA", "#F59E0B", "#D97706", "#92400E", "#5C280B"],
        "bar_colors": ["#D97706", "#18181B", "#52525B", "#059669", "#71717A", "#A1A1AA", "#D4D4D8"],
    },
}

FONT_SANS = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

DETECT_RULES = {
    "AI & Machine Learning": [
        ("LangGraph", ["langgraph"]),
        ("LangChain", ["langchain", "langchain-core"]),
        ("Google ADK", ["google-adk"]),
        ("MCP", ["mcp"]),
        ("Temporal", ["temporalio"]),
        ("TensorFlow", ["tensorflow", "@tensorflow/tfjs"]),
        ("Scikit-learn", ["scikit-learn"]),
        ("OpenCV", ["opencv-python", "opencv-python-headless"]),
        ("MediaPipe", ["@mediapipe/tasks-vision"]),
        ("Whisper", ["faster-whisper"]),
    ],
    "Web & Mobile": [
        ("React", ["react"]),
        ("Vite", ["vite", "@vitejs/plugin-react", "vite.config.ts", "vite.config.js"]),
        ("Tailwind CSS", ["tailwindcss", "@tailwindcss/vite", "tailwind.config.ts", "tailwind.config.js"]),
        ("Three.js", ["three", "@react-three/fiber"]),
        ("Framer Motion", ["framer-motion"]),
        ("FastAPI", ["fastapi"]),
        ("Flask", ["flask"]),
        ("Express", ["express"]),
        ("WebSockets", ["websockets", "socket.io-client", "flask-socketio"]),
        ("Jetpack Compose", ["jetpack-compose"]),
    ],
    "Data & Tools": [
        ("PostgreSQL", ["psycopg2-binary", "psycopg2"]),
        ("MongoDB", ["pymongo", "mongoose", "flask-pymongo"]),
        ("MySQL", ["pymysql"]),
        ("Firebase", ["firebase", "firebase-admin"]),
        ("Prisma", ["@prisma/client"]),
        ("SQLAlchemy", ["sqlalchemy"]),
        ("Docker", ["dockerfile", "docker-compose.yml"]),
        ("GitHub Actions", [".github/workflows"]),
        ("Vercel", ["vercel.json"]),
        ("Scapy", ["scapy"]),
        ("PyQt6", ["pyqt6"]),
    ],
}

USER_OVERVIEW_QUERY = """
query($login: String!) {
  user(login: $login) {
    starredRepositories {
      totalCount
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

REPOS_PAGE_QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(first: 100, after: $cursor, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        name
        description
        isFork
        diskUsage
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name }
          }
        }
        pkgRoot: object(expression: "HEAD:package.json") { ... on Blob { text } }
        pkgFront: object(expression: "HEAD:frontend/package.json") { ... on Blob { text } }
        pkgBack: object(expression: "HEAD:backend/package.json") { ... on Blob { text } }
        reqRoot: object(expression: "HEAD:requirements.txt") { ... on Blob { text } }
        reqBack: object(expression: "HEAD:backend/requirements.txt") { ... on Blob { text } }
        reqSrv: object(expression: "HEAD:server/requirements.txt") { ... on Blob { text } }
        pyproj: object(expression: "HEAD:pyproject.toml") { ... on Blob { text } }
        gradleApp: object(expression: "HEAD:app/build.gradle.kts") { ... on Blob { text } }
        dockerfile: object(expression: "HEAD:Dockerfile") { oid }
        composeFile: object(expression: "HEAD:docker-compose.yml") { oid }
        vercelFile: object(expression: "HEAD:vercel.json") { oid }
        workflowsDir: object(expression: "HEAD:.github/workflows") { oid }
      }
    }
  }
}
"""

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def is_excluded(repo):
    name = repo.get("name") or ""
    desc = (repo.get("description") or "").upper()
    if name.lower() == USERNAME.lower():
        return True
    if repo.get("isFork") or (repo.get("diskUsage") or 0) == 0:
        return True
    for pat in ACADEMIC_NAME_PATTERNS:
        if re.match(pat, name, re.IGNORECASE):
            return True
    for kw in ACADEMIC_DESC_KEYWORDS:
        if kw in desc:
            return True
    return False


def graphql_query(query, variables):
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "MR-WHOAMEYE-Profile-Sync",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        result = json.loads(resp.read().decode("utf-8"))
        if "errors" in result:
            raise RuntimeError(f"GraphQL error: {result['errors']}")
        return result


def fetch_all_repositories(login):
    repos = []
    cursor = None
    while True:
        data = graphql_query(REPOS_PAGE_QUERY, {"login": login, "cursor": cursor})
        conn = data["data"]["user"]["repositories"]
        repos.extend(conn.get("nodes") or [])
        page_info = conn.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        cursor = page_info.get("endCursor")
    return repos


def extract_evidence(repos):
    dep_tokens, file_markers = set(), set()
    req_pattern = re.compile(r"""^["']?([a-zA-Z0-9_.\-]+)""")
    for r in repos:
        for key in ("pkgRoot", "pkgFront", "pkgBack"):
            blob = r.get(key)
            if blob and blob.get("text"):
                try:
                    pj = json.loads(blob["text"])
                    for d in list((pj.get("dependencies") or {}).keys()) + list((pj.get("devDependencies") or {}).keys()):
                        dep_tokens.add(d.lower())
                except Exception:
                    pass
        for key in ("reqRoot", "reqBack", "reqSrv", "pyproj"):
            blob = r.get(key)
            if blob and blob.get("text"):
                for line in blob["text"].splitlines():
                    m = req_pattern.match(line.strip())
                    if m:
                        dep_tokens.add(m.group(1).lower())
        gradle = r.get("gradleApp")
        if gradle and gradle.get("text"):
            txt = gradle["text"].lower()
            if "compose" in txt:
                dep_tokens.add("jetpack-compose")
            if "room" in txt:
                dep_tokens.add("android-room")
        if r.get("dockerfile"):
            file_markers.add("dockerfile")
        if r.get("composeFile"):
            file_markers.add("docker-compose.yml")
        if r.get("vercelFile"):
            file_markers.add("vercel.json")
        if r.get("workflowsDir"):
            file_markers.add(".github/workflows")
    return dep_tokens, file_markers


def build_count_frames(target, num_frames=30):
    """Build strictly increasing integer frames from 0 to target (up to num_frames)."""
    if target <= 0:
        return [0]
    if target < num_frames:
        return list(range(0, target + 1))
    vals = [0]
    for k in range(1, num_frames - 1):
        t = k / (num_frames - 1)
        eased = 1.0 - ((1.0 - t) ** 2.2)
        v = int(round(target * eased))
        if v <= vals[-1]:
            v = vals[-1] + 1
        if v >= target:
            v = target - 1
        vals.append(v)
    if vals[-1] != target:
        vals.append(target)
    return vals


def build_count_frames(target, num_frames=30):
    """Build strictly increasing integer frames from 0 to target (up to num_frames)."""
    if target <= 0:
        return [0]
    if target < num_frames:
        return list(range(0, target + 1))
    vals = [0]
    for k in range(1, num_frames - 1):
        t = k / (num_frames - 1)
        eased = 1.0 - ((1.0 - t) ** 2.2)
        v = int(round(target * eased))
        if v <= vals[-1]:
            v = vals[-1] + 1
        if v >= target:
            v = target - 1
        vals.append(v)
    if vals[-1] != target:
        vals.append(target)
    return vals


def build_count_frames(target, num_frames=30):
    """Build strictly increasing integer frames from 0 to target (up to num_frames)."""
    if target <= 0:
        return [0]
    if target < num_frames:
        return list(range(0, target + 1))
    vals = [0]
    for k in range(1, num_frames - 1):
        t = k / (num_frames - 1)
        eased = 1.0 - ((1.0 - t) ** 2.2)
        v = int(round(target * eased))
        if v <= vals[-1]:
            v = vals[-1] + 1
        if v >= target:
            v = target - 1
        vals.append(v)
    if vals[-1] != target:
        vals.append(target)
    return vals


def build_count_frames(target, num_frames=30):
    """Build strictly increasing integer frames from 0 to target (up to num_frames)."""
    if target <= 0:
        return [0]
    if target < num_frames:
        return list(range(0, target + 1))
    vals = [0]
    for k in range(1, num_frames - 1):
        t = k / (num_frames - 1)
        eased = 1.0 - ((1.0 - t) ** 2.2)
        v = int(round(target * eased))
        if v <= vals[-1]:
            v = vals[-1] + 1
        if v >= target:
            v = target - 1
        vals.append(v)
    if vals[-1] != target:
        vals.append(target)
    return vals


def build_count_frames(target, num_frames=30):
    """Build strictly increasing integer frames from 0 to target (up to num_frames)."""
    if target <= 0:
        return [0]
    if target < num_frames:
        return list(range(0, target + 1))
    vals = [0]
    for k in range(1, num_frames - 1):
        t = k / (num_frames - 1)
        eased = 1.0 - ((1.0 - t) ** 2.2)
        v = int(round(target * eased))
        if v <= vals[-1]:
            v = vals[-1] + 1
        if v >= target:
            v = target - 1
        vals.append(v)
    if vals[-1] != target:
        vals.append(target)
    return vals


def build_count_frames(target, num_frames=30):
    """Build strictly increasing integer frames from 0 to target (up to num_frames)."""
    if target <= 0:
        return [0]
    if target < num_frames:
        return list(range(0, target + 1))
    vals = [0]
    for k in range(1, num_frames - 1):
        t = k / (num_frames - 1)
        eased = 1.0 - ((1.0 - t) ** 2.2)
        v = int(round(target * eased))
        if v <= vals[-1]:
            v = vals[-1] + 1
        if v >= target:
            v = target - 1
        vals.append(v)
    if vals[-1] != target:
        vals.append(target)
    return vals


def render_stack_matrix(mode, verified_categories):
    t = THEMES[mode]
    panels = []
    for idx, (title, accent_key, items) in enumerate(verified_categories):
        col, row = idx % 2, idx // 2
        px, py = 28 + col * 582, 54 + row * 176
        accent = t[accent_key]
        panel_delay = round(0.08 + idx * 0.08, 2)
        chips, cx, cy = [], 22, 52
        for j, name in enumerate(items):
            w = max(80, len(name) * 8.8 + 26)
            if cx + w > 540:
                cx, cy = 22, cy + 36
            chip_delay = round(min(panel_delay + 0.08 + j * 0.08, 1.36), 2)
            chips.append(
                f'<g transform="translate({cx:.1f}, {cy})">'
                f'<g class="fade-up" style="animation-delay:{chip_delay}s">'
                f'<rect x="0" y="0" width="{w:.1f}" height="28" rx="6" fill="{t["surface2"]}" stroke="{t["border_strong"]}" stroke-width="1"/>'
                f'<text x="{w/2:.1f}" y="18.5" text-anchor="middle" class="t-mono" font-size="12.8" font-weight="600" fill="{t["text"]}">{esc(name)}</text>'
                f'</g>'
                f'</g>'
            )
            cx += w + 9
        panels.append(
            f'<g transform="translate({px}, {py})">'
            f'<rect x="0" y="0" width="562" height="162" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.2"/>'
            f'<g class="fade-up" style="animation-delay:{panel_delay}s">'
            f'<circle cx="24" cy="27" r="4.5" fill="{accent}"/>'
            f'<text x="38" y="32" class="t-mono" font-size="13.5" font-weight="700" fill="{t["text"]}" letter-spacing="1.2">{esc(title.upper())}</text>'
            f'</g>'
            f'{"".join(chips)}'
            f'</g>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 416" width="100%" role="img" aria-label="Tech Stack">
  <style>
    .t-sans {{ font-family: {FONT_SANS}; }}
    .t-mono {{ font-family: {FONT_MONO}; }}
    .fade-up {{ animation: fadeUp 0.6s cubic-bezier(0.22, 1, 0.36, 1) both; }}
    @keyframes fadeUp {{
      0% {{ opacity: 0; transform: translateY(8px); }}
      100% {{ opacity: 1; transform: translateY(0px); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .fade-up {{ animation: none !important; opacity: 1 !important; transform: none !important; }}
    }}
  </style>
  <rect x="0" y="0" width="1200" height="416" fill="{t['bg']}"/>
  <rect x="1" y="1" width="1198" height="414" rx="16" fill="{t['bg']}" stroke="{t['border']}" stroke-width="1.5"/>
  <g class="fade-up" style="animation-delay:0.04s">
    <text x="28" y="34" class="t-mono" font-size="14" font-weight="700" fill="{t['text']}" letter-spacing="1.8">TECH STACK</text>
  </g>
  {''.join(panels)}
</svg>"""


def render_telemetry(mode, total_contribs, included_count, active_days, longest_streak, lang_dist):
    t = THEMES[mode]
    kpis = [
        ("CONTRIBUTIONS (12M)", total_contribs, "", t["accent"]),
        ("REPOSITORIES", included_count, "", t["text"]),
        ("ACTIVE DAYS (12M)", active_days, "", t["accent2"]),
        ("LONGEST STREAK", longest_streak, "d", t["text"]),
    ]
    kpi_clips = []
    kpi_svg = []
    count_duration = 1.5
    for idx, (label, target_val, suffix, col) in enumerate(kpis):
        c, r = idx % 2, idx // 2
        x, y = 28 + c * 276, 56 + r * 96
        card_delay = round(0.08 + idx * 0.08, 2)
        clip_id = f"kpiClip-{mode}-{idx}"
        kpi_clips.append(f'<clipPath id="{clip_id}"><rect x="14" y="34" width="232" height="40"/></clipPath>')

        frames = build_count_frames(int(target_val), num_frames=30)
        n_frames = len(frames)
        step_dur = count_duration / max(1, n_frames)
        num_layers = []
        for k, fval in enumerate(frames[:-1]):
            f_delay = round(card_delay + k * step_dur, 3)
            num_layers.append(
                f'<text x="20" y="64" class="t-num cnt-step" opacity="0" '
                f'style="animation-duration:{step_dur:.3f}s;animation-delay:{f_delay}s" '
                f'font-size="32" font-weight="800" fill="{col}">{fval}{suffix}</text>'
            )
        final_delay = round(card_delay + (n_frames - 1) * step_dur, 3)
        num_layers.append(
            f'<text x="20" y="64" class="t-num cnt-final" '
            f'style="animation-delay:{final_delay}s" '
            f'font-size="32" font-weight="800" fill="{col}">{frames[-1]}{suffix}</text>'
        )

        kpi_svg.append(
            f'<g transform="translate({x}, {y})">'
            f'<rect x="0" y="0" width="260" height="82" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.2"/>'
            f'<g class="fade-up" style="animation-delay:{card_delay}s">'
            f'<text x="20" y="28" class="t-mono" font-size="11.5" font-weight="600" fill="{t["text_dim"]}" letter-spacing="1.2">{label}</text>'
            f'</g>'
            f'<g clip-path="url(#{clip_id})">{"".join(num_layers)}</g>'
            f'</g>'
        )

    bar_x, bar_y, bar_w, bar_h = 620, 106, 528, 18
    segs, cur_x = [], bar_x
    for i, (lang, pct) in enumerate(lang_dist):
        seg_w = max(8, bar_w * (pct / 100.0))
        if i == len(lang_dist) - 1:
            seg_w = max(6, (bar_x + bar_w) - cur_x)
        col = t["bar_colors"][i % len(t["bar_colors"])]
        rx = 4 if i == 0 or i == len(lang_dist) - 1 else 0
        delay = round(0.40 + i * 0.08, 2)
        segs.append(
            f'<rect class="fade-up" style="animation-delay:{delay}s" x="{cur_x:.1f}" y="{bar_y}" '
            f'width="{max(2, seg_w - 2):.1f}" height="{bar_h}" rx="{rx}" fill="{col}"/>'
        )
        cur_x += seg_w

    legend = []
    for i, (lang, pct) in enumerate(lang_dist[:6]):
        c, r = i % 2, i // 2
        lx, ly = 620 + c * 268, 150 + r * 30
        col = t["bar_colors"][i % len(t["bar_colors"])]
        l_delay = round(0.48 + i * 0.08, 2)
        legend.append(
            f'<g transform="translate({lx}, {ly})">'
            f'<g class="fade-up" style="animation-delay:{l_delay}s">'
            f'<rect x="0" y="-10" width="11" height="11" rx="3" fill="{col}"/>'
            f'<text x="20" y="0" class="t-sans" font-size="14.5" font-weight="600" fill="{t["text"]}">{esc(lang)}</text>'
            f'<text x="244" y="0" text-anchor="end" class="t-mono t-num" font-size="13.5" fill="{t["text_muted"]}">{pct:.1f}%</text>'
            f'</g>'
            f'</g>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 262" width="100%" role="img" aria-label="GitHub Activity: {total_contribs} contributions, {included_count} repositories, {active_days} active days, {longest_streak} day streak">
  <defs>{''.join(kpi_clips)}</defs>
  <style>
    .t-sans {{ font-family: {FONT_SANS}; }}
    .t-mono {{ font-family: {FONT_MONO}; }}
    .t-num {{ font-family: {FONT_SANS}; font-variant-numeric: tabular-nums; font-feature-settings: "tnum" 1; }}
    .fade-up {{ animation: fadeUp 0.6s cubic-bezier(0.22, 1, 0.36, 1) both; }}
    .cnt-step {{ animation-name: cntStep; animation-timing-function: linear; animation-iteration-count: 1; animation-fill-mode: both; }}
    .cnt-final {{ animation: cntFinal 0.24s cubic-bezier(0.22, 1, 0.36, 1) both; }}
    @keyframes fadeUp {{
      0% {{ opacity: 0; transform: translateY(8px); }}
      100% {{ opacity: 1; transform: translateY(0px); }}
    }}
    @keyframes cntStep {{
      0% {{ opacity: 0; transform: translateY(8px); }}
      20% {{ opacity: 1; transform: translateY(0px); }}
      80% {{ opacity: 1; transform: translateY(0px); }}
      100% {{ opacity: 0; transform: translateY(-8px); }}
    }}
    @keyframes cntFinal {{
      0% {{ opacity: 0; transform: translateY(8px); }}
      100% {{ opacity: 1; transform: translateY(0px); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .fade-up {{ animation: none !important; opacity: 1 !important; transform: none !important; }}
      .cnt-step {{ animation: none !important; opacity: 0 !important; }}
      .cnt-final {{ animation: none !important; opacity: 1 !important; transform: none !important; }}
    }}
  </style>
  <rect x="0" y="0" width="1200" height="262" fill="{t['bg']}"/>
  <rect x="1" y="1" width="1198" height="260" rx="16" fill="{t['bg']}" stroke="{t['border']}" stroke-width="1.5"/>
  <g class="fade-up" style="animation-delay:0.04s">
    <text x="28" y="34" class="t-mono" font-size="14" font-weight="700" fill="{t['text']}" letter-spacing="1.8">GITHUB ACTIVITY</text>
  </g>
  {''.join(kpi_svg)}
  <rect x="596" y="56" width="576" height="178" rx="10" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1.2"/>
  <g class="fade-up" style="animation-delay:0.36s">
    <text x="620" y="86" class="t-mono" font-size="12" font-weight="700" fill="{t['text_dim']}" letter-spacing="1.4">LANGUAGES BY CODE SIZE</text>
  </g>
  {''.join(segs)}
  {''.join(legend)}
</svg>"""


def render_contributions(mode, weeks, total_contribs, active_days):
    t = THEMES[mode]
    hw, hh = 7.4, 4.2
    heights = [3, 14, 26, 40, 56]
    recent_weeks = weeks[-52:]
    glow_rgba = "rgba(245,158,11,0.58)" if mode == "dark" else "rgba(217,119,6,0.45)"
    prisms = []
    for r in range(7):
        for c, wk in enumerate(recent_weeks):
            days_in_wk = wk["contributionDays"]
            if r >= len(days_in_wk):
                continue
            lvl = LEVEL_MAP.get(days_in_wk[r]["contributionLevel"], 0)
            h = heights[lvl]
            cx = 112 + c * 19.2 - r * 9.2
            cy = 122 + r * 14.2 + c * 0.45
            ty = cy - h
            p_top = f"{cx:.1f},{ty-hh:.1f} {cx+hw:.1f},{ty:.1f} {cx:.1f},{ty+hh:.1f} {cx-hw:.1f},{ty:.1f}"
            p_left = f"{cx-hw:.1f},{ty:.1f} {cx:.1f},{ty+hh:.1f} {cx:.1f},{cy+hh:.1f} {cx-hw:.1f},{cy:.1f}"
            p_right = f"{cx+hw:.1f},{ty:.1f} {cx:.1f},{ty+hh:.1f} {cx:.1f},{cy+hh:.1f} {cx+hw:.1f},{cy:.1f}"
            polys = (
                f'<polygon points="{p_left}" fill="{t["iso_left"][lvl]}"/>'
                f'<polygon points="{p_right}" fill="{t["iso_right"][lvl]}"/>'
                f'<polygon points="{p_top}" fill="{t["iso_top"][lvl]}"/>'
            )
            if lvl >= 1:
                grow_delay = round(0.14 + c * 0.026, 3)
                inner = f'<g class="bar-glow">{polys}</g>' if lvl == 4 else polys
                prisms.append(
                    f'<g class="bar-grow" style="transform-origin:{cx:.1f}px {cy:.1f}px;animation-delay:{grow_delay}s">'
                    f'{inner}'
                    f'</g>'
                )
            else:
                prisms.append(f'<g>{polys}</g>')

    legend_swatches = [
        f'<rect x="{1044 + lvl * 20}" y="20" width="13" height="13" rx="3" fill="{t["iso_top"][lvl]}" stroke="{t["border"]}" stroke-width="0.8"/>'
        for lvl in range(5)
    ]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 274" width="100%" role="img" aria-label="Contributions: {total_contribs} public contributions across {active_days} active days in the past year">
  <style>
    .t-mono {{ font-family: {FONT_MONO}; }}
    .fade-up {{ animation: fadeUp 0.6s cubic-bezier(0.22, 1, 0.36, 1) both; }}
    .bar-grow {{ animation: barGrow 0.45s cubic-bezier(0.22, 1, 0.36, 1) both; }}
    .bar-glow {{ animation: peakGlow 3.8s ease-in-out 2.0s infinite; }}
    @keyframes fadeUp {{
      0% {{ opacity: 0; transform: translateY(8px); }}
      100% {{ opacity: 1; transform: translateY(0px); }}
    }}
    @keyframes barGrow {{
      0% {{ opacity: 0; transform: scaleY(0.05); }}
      20% {{ opacity: 1; }}
      100% {{ opacity: 1; transform: scaleY(1); }}
    }}
    @keyframes peakGlow {{
      0%, 100% {{ filter: drop-shadow(0 0 0px rgba(0,0,0,0)); opacity: 1; }}
      50% {{ filter: drop-shadow(0 0 6px {glow_rgba}); opacity: 0.92; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .fade-up, .bar-grow, .bar-glow {{ animation: none !important; opacity: 1 !important; transform: none !important; filter: none !important; }}
    }}
  </style>
  <rect x="0" y="0" width="1200" height="274" fill="{t['bg']}"/>
  <rect x="1" y="1" width="1198" height="272" rx="16" fill="{t['bg']}" stroke="{t['border']}" stroke-width="1.5"/>
  <g class="fade-up" style="animation-delay:0.04s">
    <text x="28" y="33" class="t-mono" font-size="14" font-weight="700" fill="{t['text']}" letter-spacing="1.8">CONTRIBUTIONS</text>
    <text x="1034" y="31" text-anchor="end" class="t-mono" font-size="11.5" fill="{t['text_dim']}">LESS</text>
    {''.join(legend_swatches)}
    <text x="1152" y="31" class="t-mono" font-size="11.5" fill="{t['text_dim']}">MORE</text>
  </g>
  <g>{''.join(prisms)}</g>
  <g class="fade-up" style="animation-delay:0.24s">
    <text x="28" y="255" class="t-mono" font-size="12" fill="{t['text_dim']}">{total_contribs} PUBLIC CONTRIBUTIONS · {active_days} ACTIVE DAYS IN THE LAST YEAR</text>
  </g>
</svg>"""


def render_repos_button(mode, included_count):
    t = THEMES[mode]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 248 44" width="248" height="44" role="img" aria-label="Repositories ({included_count})">
  <style>
    .t-mono {{ font-family: {FONT_MONO}; }}
    .fade-up {{ animation: fadeUp 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.16s both; }}
    @keyframes fadeUp {{
      0% {{ opacity: 0; transform: translateY(8px); }}
      100% {{ opacity: 1; transform: translateY(0px); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .fade-up {{ animation: none !important; opacity: 1 !important; transform: none !important; }}
    }}
  </style>
  <rect x="0" y="0" width="248" height="44" fill="{t['bg']}"/>
  <rect x="1" y="1" width="246" height="42" rx="10" fill="{t['surface']}" stroke="{t['border_strong']}" stroke-width="1.2"/>
  <g class="fade-up">
    <circle cx="22" cy="22" r="4.5" fill="{t['accent2']}"/>
    <text x="36" y="26.5" class="t-mono" font-size="13" font-weight="700" fill="{t['text']}" letter-spacing="1.1">REPOSITORIES</text>
    <text x="230" y="26.5" text-anchor="end" class="t-mono" font-size="11.5" fill="{t['text_dim']}">{included_count} ↗</text>
  </g>
</svg>"""


def render_stars_button(mode, starred_count):
    t = THEMES[mode]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 248 44" width="248" height="44" role="img" aria-label="Starred ({starred_count})">
  <style>
    .t-mono {{ font-family: {FONT_MONO}; }}
    .fade-up {{ animation: fadeUp 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.24s both; }}
    @keyframes fadeUp {{
      0% {{ opacity: 0; transform: translateY(8px); }}
      100% {{ opacity: 1; transform: translateY(0px); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .fade-up {{ animation: none !important; opacity: 1 !important; transform: none !important; }}
    }}
  </style>
  <rect x="0" y="0" width="248" height="44" fill="{t['bg']}"/>
  <rect x="1" y="1" width="246" height="42" rx="10" fill="{t['surface']}" stroke="{t['border_strong']}" stroke-width="1.2"/>
  <g class="fade-up">
    <circle cx="22" cy="22" r="4.5" fill="{t['text']}"/>
    <text x="36" y="26.5" class="t-mono" font-size="13" font-weight="700" fill="{t['text']}" letter-spacing="1.1">STARRED</text>
    <text x="230" y="26.5" text-anchor="end" class="t-mono" font-size="11.5" fill="{t['text_dim']}">{starred_count} ↗</text>
  </g>
</svg>"""


def main():
    if not TOKEN:
        raise SystemExit("GITHUB_TOKEN environment variable is required.")

    overview = graphql_query(USER_OVERVIEW_QUERY, {"login": USERNAME})["data"]["user"]
    starred_count = overview["starredRepositories"]["totalCount"]

    all_repos = fetch_all_repositories(USERNAME)
    included = [r for r in all_repos if not is_excluded(r)]
    included_count = len(included)

    lang_bytes = Counter()
    for repo in included:
        for edge in (repo.get("languages") or {}).get("edges") or []:
            lang_bytes[edge["node"]["name"]] += edge["size"]
    total_bytes = sum(lang_bytes.values()) or 1
    top6 = lang_bytes.most_common(6)
    other_bytes = total_bytes - sum(b for _, b in top6)
    lang_dist = [(l, round(b / total_bytes * 100, 1)) for l, b in top6]
    if other_bytes > 0:
        lang_dist.append(("Other", round(other_bytes / total_bytes * 100, 1)))

    dep_tokens, file_markers = extract_evidence(included)

    def has_any(keys):
        for k in keys:
            kl = k.lower()
            if kl in dep_tokens or kl in file_markers or any(kl in tok for tok in dep_tokens):
                return True
        return False

    verified_langs = [l for l, b in lang_bytes.most_common() if b >= 20000 and l not in ("CSS", "HTML", "Makefile")]
    if lang_bytes.get("Makefile", 0) >= 5000:
        verified_langs.append("Make")

    verified_categories = [
        ("Languages", "accent", verified_langs),
        ("AI & Machine Learning", "accent2",
         [label for label, keys in DETECT_RULES["AI & Machine Learning"] if has_any(keys)]),
        ("Web & Mobile", "text",
         [label for label, keys in DETECT_RULES["Web & Mobile"] if has_any(keys)]),
        ("Data & Tools", "accent",
         [label for label, keys in DETECT_RULES["Data & Tools"] if has_any(keys)]),
    ]

    cal = overview["contributionsCollection"]["contributionCalendar"]
    total_contribs = cal["totalContributions"]
    weeks = cal["weeks"]
    all_days = [d for w in weeks for d in w["contributionDays"]]
    active_days = sum(1 for d in all_days if d["contributionCount"] > 0)
    longest, cur = 0, 0
    for d in all_days:
        if d["contributionCount"] > 0:
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for mode in ("dark", "light"):
        (ASSETS_DIR / f"stack-matrix-{mode}.svg").write_text(
            render_stack_matrix(mode, verified_categories), encoding="utf-8"
        )
        (ASSETS_DIR / f"telemetry-{mode}.svg").write_text(
            render_telemetry(mode, total_contribs, included_count, active_days, longest, lang_dist), encoding="utf-8"
        )
        (ASSETS_DIR / f"contributions-{mode}.svg").write_text(
            render_contributions(mode, weeks, total_contribs, active_days), encoding="utf-8"
        )
        (ASSETS_DIR / f"btn-repos-{mode}.svg").write_text(
            render_repos_button(mode, included_count), encoding="utf-8"
        )
        (ASSETS_DIR / f"btn-stars-{mode}.svg").write_text(
            render_stars_button(mode, starred_count), encoding="utf-8"
        )
    print(f"Updated SVGs for {USERNAME} ({included_count} repos, {total_contribs} contributions).")


if __name__ == "__main__":
    main()
