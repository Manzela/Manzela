#!/usr/bin/env python3
"""Nightly self-maintenance for the profile README (github.com/Manzela).

Regenerates every dynamic surface of README.md from live sources, fail-closed:
on any fetch failure the last committed value is kept, the audit stamp flips to
a visible "stale" marker, and the process exits nonzero so the workflow-failure
email becomes the alert channel. Nothing is ever fabricated or silently
re-stamped.

Outputs (all inside README.md and profile/ — never anywhere else):
  profile/hero-{light,dark}.svg         branded Warm Paper / Espresso hero card
  profile/pills/*-{light,dark}.svg      tactile link capsules (alwayson, portfolio, etc.)
  profile/masthead-{light,dark}.svg     architectural schematic (4-step workflow)
  profile/cards/*-{light,dark}.svg      6 project card headers with live status pills
  profile/divider-{light,dark}.svg      editorial section dividers
  profile/telemetry-{light,dark}.svg    commit pulse + language footprint (GitHub GraphQL)
  profile/data/status.json              probe state machine
  profile/data/commits.json             authored public commits cache (auto-bot excluded)
  profile/data/languages.json           linguist byte composition cache
  README.md marker sections:            stamp, releases, writing
                                        (claims is owned by verify_claims.py)

Modes:
  (default)   full network run — used by .github/workflows/profile-refresh.yml
  --offline   no network: re-render everything from committed data only
  --check     no network, no writes: validate templates, markers, SVGs, and the
              sanitizer contract — used by the PR gate

Stdlib only. No PAT: GITHUB_TOKEN (built-in Actions token) is used for GraphQL
and always queries user(login: OWNER), never viewer.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "profile"
README = ROOT / "README.md"

OWNER = "Manzela"
MEDIUM_FEED = "https://medium.com/feed/@manzela"

# Public live endpoints probed nightly.
SYSTEMS = {
    "alwayson": "https://always-on.cloud",
    "workforce": "https://workforce-observability.grok.me/",
    "atelier": "https://atelier.autonomous-agent.dev",
    "agos": "https://pypi.org/pypi/ag-os/json",
}

# Body signatures of domain-parking redirects that still answer HTTP 200.
PARKED_BODY_RE = re.compile(
    r'window\.location\.href\s*=\s*["\']/lander["\']'
    r"|sedoparking\.com"
    r"|godaddy\.com/domainsearch"
    r"|domain\s+is\s+for\s+sale"
    r"|buy\s+this\s+domain"
    r"|afternic\.com"
    r"|dan\.com/buy-domain",
    re.IGNORECASE,
)

# Consecutive hard-404 or redirect-stub probes before a dot demotes to "archived".
ARCHIVE_AFTER_404S = 7

# Exclude the profile repo (hand-written portfolio HTML) from language shares.
LANG_EXCLUDE_REPOS = {"Manzela"}
LANG_EXCLUDE_LANGS = {"YAML", "Markdown", "Jupyter Notebook"}
RHYTHM_WINDOW_DAYS = 365

USER_AGENT = "Manzela-profile-refresh (github.com/Manzela/Manzela)"

# Markup stripped silently by GitHub's README sanitizer.
SANITIZER_FORBIDDEN = re.compile(
    r"<script|<style|<center|<iframe|\sstyle\s*=\s*[\"']|\sclass\s*=\s*[\"']",
    re.IGNORECASE,
)

MARKER_SECTIONS = (
    "stamp",
    "releases",
    "writing",
    "claims",
)

# ---------------------------------------------------------------- utilities


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    write_if_changed(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def write_if_changed(path: Path, content: str) -> bool:
    """Byte-compare before writing so no-change nights produce zero commits."""
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def http_get(
    url: str,
    timeout: int = 20,
    retries: int = 2,
    headers: dict | None = None,
    max_bytes: int | None = None,
):
    """GET with retries. Returns (status_code, body_bytes) or (None, None)."""
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    last_status = None
    for _ in range(retries + 1):
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(
                req, timeout=timeout, context=ssl.create_default_context()
            ) as resp:
                data = resp.read(max_bytes) if max_bytes else resp.read()
                return resp.status, data
        except urllib.error.HTTPError as exc:
            last_status = exc.code
        except Exception:
            last_status = None
    return last_status, None


def graphql(query: str) -> dict | None:
    """Execute a GitHub GraphQL query via GITHUB_TOKEN or authenticated `gh`."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query}).encode("utf-8"),
            headers={
                "Authorization": f"bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.loads(resp.read()).get("data")
        except Exception:
            return None
    if shutil.which("gh"):
        try:
            res = subprocess.run(
                ["gh", "api", "graphql", "-f", f"query={query}"],
                capture_output=True,
                text=True,
                timeout=45,
            )
            if res.returncode == 0 and res.stdout:
                return json.loads(res.stdout).get("data")
        except Exception:
            return None
    return None


def rewrite_section(text: str, name: str, content: str) -> str:
    """Replace the body between <!--START_SECTION:name--> ... <!--END_SECTION:name-->."""
    pattern = re.compile(
        rf"(<!--START_SECTION:{name}-->)(.*?)(<!--END_SECTION:{name}-->)", re.DOTALL
    )
    if not pattern.search(text):
        raise RuntimeError(f"marker pair missing for section '{name}'")
    return pattern.sub(lambda m: m.group(1) + content + m.group(3), text)


def xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# ------------------------------------------------------------------ fetches


def probe_systems(offline: bool) -> dict:
    """3-state probe machine: operational / unverified / archived.

    Detects registrar parked-domain stubs (HTTP 200 redirects to /lander) and
    treats them as dead rather than lighting up a false live dot.
    """
    state_path = PROFILE / "data" / "status.json"
    existing = load_json(state_path, {}) or {}
    state = {k: existing[k] for k in SYSTEMS if k in existing}
    today = now_utc().strftime("%Y-%m-%d")

    for sys_id, url in SYSTEMS.items():
        entry = state.setdefault(
            sys_id,
            {"state": "unverified", "consecutive_404s": 0, "last_ok": None, "last_checked": None},
        )
        entry["url"] = url
        if offline:
            continue
        entry["last_checked"] = today
        status, body = http_get(url, timeout=25, retries=2, max_bytes=8192)
        snippet = body.decode("utf-8", errors="ignore") if body else ""
        is_parked = bool(snippet and PARKED_BODY_RE.search(snippet))

        if status is not None and 200 <= status < 400 and not is_parked:
            entry.update(state="operational", consecutive_404s=0, last_ok=today)
            entry.pop("reason", None)
        elif status in (404, 410) or is_parked:
            entry["consecutive_404s"] += 1
            if is_parked:
                entry["reason"] = "parked-domain-stub"
            if entry["consecutive_404s"] >= ARCHIVE_AFTER_404S:
                entry["state"] = "archived"
            elif entry["state"] == "operational":
                entry["state"] = "unverified"
        else:
            entry["consecutive_404s"] = 0
            if entry["state"] == "operational":
                entry["state"] = "unverified"

    save_json(state_path, state)
    return state


def fetch_languages() -> bool:
    """Linguist byte counts across public, non-fork, owned repos."""
    agg: dict[str, int] = {}
    repos: list[str] = []
    cursor = "null"
    for _ in range(5):
        data = graphql(
            'query { user(login: "%s") { repositories(first: 100, privacy: PUBLIC,'
            " isFork: false, ownerAffiliations: [OWNER], after: %s) {"
            " pageInfo { hasNextPage endCursor }"
            " nodes { name isEmpty languages(first: 10, orderBy: {field: SIZE, direction: DESC})"
            " { edges { size node { name } } } } } } }" % (OWNER, cursor)
        )
        try:
            conn = data["user"]["repositories"]
        except (KeyError, TypeError):
            return False
        for node in conn["nodes"]:
            if not node.get("isEmpty"):
                repos.append(node["name"])
            if node["name"] in LANG_EXCLUDE_REPOS:
                continue
            for edge in node.get("languages", {}).get("edges", []):
                lang = edge["node"]["name"]
                if lang in LANG_EXCLUDE_LANGS:
                    continue
                agg[lang] = agg.get(lang, 0) + edge["size"]
        if not conn["pageInfo"]["hasNextPage"]:
            break
        cursor = json.dumps(conn["pageInfo"]["endCursor"])
    if not agg:
        return False
    langs = sorted(
        ({"lang": k, "bytes": v} for k, v in agg.items()),
        key=lambda x: -x["bytes"],
    )
    save_json(
        PROFILE / "data" / "languages.json",
        {
            "as_of": now_utc().strftime("%Y-%m-%d"),
            "source": "github-graphql linguist bytes, public non-fork owned repos",
            "repos": sorted(repos, key=str.lower),
            "langs": langs,
        },
    )
    return True


def fetch_commits() -> bool:
    """Authored commits across public non-fork owned repos (trailing 365 days).

    Excludes automated `chore(profile):` commits in Manzela/Manzela so nightly
    maintenance never inflates human engineering activity.
    """
    data = graphql('query { user(login: "%s") { id } }' % OWNER)
    try:
        node_id = data["user"]["id"]
    except (KeyError, TypeError):
        return False
    lang_cache = load_json(PROFILE / "data" / "languages.json") or {}
    repos = lang_cache.get("repos") or []
    if not repos:
        return False

    since_dt = now_utc() - timedelta(days=RHYTHM_WINDOW_DAYS)
    since = since_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    daily: dict[str, int] = {}

    def ingest(repo_name: str, nodes: list[dict]) -> None:
        for n in nodes:
            headline = n.get("messageHeadline") or ""
            if repo_name == OWNER and headline.startswith("chore(profile):"):
                continue
            dt = datetime.fromisoformat(n["authoredDate"])
            key = dt.date().isoformat()
            daily[key] = daily.get(key, 0) + 1

    for i in range(0, len(repos), 8):
        chunk = repos[i : i + 8]
        aliases = " ".join(
            f'r{j}: repository(owner: "{OWNER}", name: "{name}") {{'
            " defaultBranchRef { target { ... on Commit {"
            f' history(since: "{since}", author: {{id: "{node_id}"}}, first: 100) {{'
            " pageInfo { hasNextPage endCursor } nodes { authoredDate messageHeadline } } } } } }"
            for j, name in enumerate(chunk)
        )
        batch = graphql("query { " + aliases + " }")
        if batch is None:
            return False
        for j, name in enumerate(chunk):
            ref = (batch.get(f"r{j}") or {}).get("defaultBranchRef")
            if not ref:
                continue
            history = ref["target"]["history"]
            ingest(name, history["nodes"])
            cursor = history["pageInfo"]["endCursor"]
            more = history["pageInfo"]["hasNextPage"]
            pages = 0
            while more and pages < 9:
                page = graphql(
                    f'query {{ repository(owner: "{OWNER}", name: "{name}") {{'
                    " defaultBranchRef { target { ... on Commit {"
                    f' history(since: "{since}", author: {{id: "{node_id}"}},'
                    f' first: 100, after: "{cursor}") {{'
                    " pageInfo { hasNextPage endCursor } nodes { authoredDate messageHeadline } } } } } } }"
                )
                try:
                    history = page["repository"]["defaultBranchRef"]["target"]["history"]
                except (KeyError, TypeError):
                    return False
                ingest(name, history["nodes"])
                cursor = history["pageInfo"]["endCursor"]
                more = history["pageInfo"]["hasNextPage"]
                pages += 1

    total = sum(daily.values())
    if total == 0:
        return False
    start = since_dt.date()
    days = [
        {
            "date": (start + timedelta(days=i)).isoformat(),
            "count": daily.get((start + timedelta(days=i)).isoformat(), 0),
        }
        for i in range(RHYTHM_WINDOW_DAYS + 1)
    ]
    save_json(
        PROFILE / "data" / "commits.json",
        {
            "as_of": now_utc().strftime("%Y-%m-%d"),
            "source": "github-graphql authored commits, public non-fork owned repos, auto-bot excluded",
            "window_days": RHYTHM_WINDOW_DAYS,
            "total": total,
            "days": days,
        },
    )
    return True


def fetch_releases() -> list[str] | None:
    """Latest non-draft releases across public non-fork repos."""
    query = """
    query { user(login: "%s") {
      repositories(first: 50, privacy: PUBLIC, isFork: false,
                   orderBy: {field: PUSHED_AT, direction: DESC}) {
        nodes { name url
          releases(first: 1, orderBy: {field: CREATED_AT, direction: DESC}) {
            nodes { name tagName createdAt url isDraft } } } } } }
    """ % OWNER
    data = graphql(query)
    if not data:
        return None
    try:
        nodes = data["user"]["repositories"]["nodes"]
    except (KeyError, TypeError):
        return None
    releases = []
    for repo in nodes:
        for rel in repo.get("releases", {}).get("nodes", []):
            if rel.get("isDraft"):
                continue
            title = rel.get("name") or rel.get("tagName") or "release"
            month = (rel.get("createdAt") or "")[:7]
            releases.append(
                (rel.get("createdAt") or "", f"- [{repo['name']} — {title}]({rel['url']}) · {month}")
            )
    releases.sort(reverse=True)
    return [line for _, line in releases[:4]] or None


def fetch_writing() -> list[str] | None:
    """Latest essays from the Medium RSS feed."""
    status, body = http_get(MEDIUM_FEED)
    if status != 200 or not body:
        return None
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None
    lines = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").split("?")[0].strip()
        pub = (item.findtext("pubDate") or "").strip()
        try:
            month = datetime.strptime(pub[:16], "%a, %d %b %Y").strftime("%b %Y")
        except ValueError:
            month = ""
        if title and link:
            lines.append(f"- [{title}]({link})" + (f" · {month}" if month else ""))
        if len(lines) >= 4:
            break
    return lines or None


# ------------------------------------------------------------ SVG rendering

THEMES = {
    "light": {
        "bg0": "#f8f4ec",
        "bg1": "#f0e9db",
        "surface": "#ffffff",
        "track": "#e6dfd1",
        "pill_bg": "#f5f0e8",
        "edge": "#ddd2bd",
        "edge_soft": "#e8e0cd",
        "ink": "#141210",
        "ink2": "#4a433b",
        "dim": "#6b6257",
        "acc": "#b8512a",
        "acc2": "#d96730",
        "acc_btn": "#b8512a",
        "acc_btn_edge": "#9e4220",
        "acc_tint": "#f5e5dc",
        "acc_edge": "#e0baa7",
        "dot_op": "0.075",
        "glow_op": "0.10",
    },
    "dark": {
        "bg0": "#1a1714",
        "bg1": "#0f0e0d",
        "surface": "#221e1a",
        "track": "#2a2622",
        "pill_bg": "#1a1714",
        "edge": "#302b26",
        "edge_soft": "#2a2622",
        "ink": "#ece6da",
        "ink2": "#c6bfb2",
        "dim": "#9a917f",
        "acc": "#d96730",
        "acc2": "#ea8048",
        "acc_btn": "#c45724",
        "acc_btn_edge": "#d96730",
        "acc_tint": "#2a1b14",
        "acc_edge": "#5a3420",
        "dot_op": "0.085",
        "glow_op": "0.14",
    },
}

SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
SERIF = "Georgia,'Times New Roman',serif"
MONO = "ui-monospace,'SF Mono',Menlo,Consolas,monospace"

PILLS = {
    "alwayson": ("always-on.cloud", "primary", 140),
    "portfolio": ("Portfolio", "secondary", 98),
    "writing": ("Writing", "secondary", 90),
    "linkedin": ("LinkedIn", "secondary", 98),
    "email": ("danielq1603@gmail.com", "email", 178),
}

CARDS = {
    "alwayson": ("AlwaysOn Memory", "alwayson"),
    "agos": ("Antigravity OS", "agos"),
    "workforce": ("Workforce Observability", "workforce"),
    "sdlc": ("Agentic-Driven SDLC", None),
    "agdag": ("Agent DAG Pipeline", None),
    "atelier": ("Atelier", "atelier"),
}


def branded_card_shell(
    w: int, h: int, rx: int, theme: str, uid: str, top_bar: bool = False
) -> str:
    """Shared Warm Paper / Warm Espresso rounded card background with subtle dot grid."""
    t = THEMES[theme]
    lead = (
        f'<rect x="0" y="0" width="{w}" height="3" fill="url(#{uid}-lead)"/>'
        if top_bar
        else ""
    )
    return (
        "<defs>"
        f'<linearGradient id="{uid}-bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{t["bg0"]}"/>'
        f'<stop offset="100%" stop-color="{t["bg1"]}"/>'
        "</linearGradient>"
        f'<radialGradient id="{uid}-glow" cx="88%" cy="0%" r="58%">'
        f'<stop offset="0%" stop-color="{t["acc"]}" stop-opacity="{t["glow_op"]}"/>'
        f'<stop offset="100%" stop-color="{t["acc"]}" stop-opacity="0"/>'
        "</radialGradient>"
        f'<linearGradient id="{uid}-lead" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{t["acc"]}"/>'
        f'<stop offset="45%" stop-color="{t["acc2"]}"/>'
        f'<stop offset="85%" stop-color="{t["acc"]}" stop-opacity="0"/>'
        "</linearGradient>"
        f'<pattern id="{uid}-dots" width="18" height="18" patternUnits="userSpaceOnUse">'
        f'<circle cx="9" cy="9" r="0.85" fill="{t["acc"]}" fill-opacity="{t["dot_op"]}"/>'
        "</pattern>"
        f'<clipPath id="{uid}-clip">'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{rx}"/>'
        "</clipPath>"
        "</defs>"
        f'<g clip-path="url(#{uid}-clip)">'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-bg)"/>'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-dots)"/>'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-glow)"/>'
        f"{lead}"
        "</g>"
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{rx}" '
        f'fill="none" stroke="{t["edge"]}" stroke-width="1"/>'
    )


def glyph_run(
    text: str, glyphs: dict, size: float, x: float, baseline: float, fill: str
) -> tuple[str, float]:
    """Compose a numeric string from pre-outlined Fraunces italic glyph paths."""
    upem = glyphs["unitsPerEm"]
    scale = size / upem
    parts, cursor = [], x
    for ch in text:
        g = glyphs["glyphs"].get(ch)
        if g is None:
            raise RuntimeError(f"glyph missing for character {ch!r}")
        parts.append(
            f'<path fill="{fill}" transform="translate({cursor:.1f},{baseline:.1f}) '
            f'scale({scale:.6f},-{scale:.6f})" d="{g["d"]}"/>'
        )
        cursor += g["adv"] * scale
    return "".join(parts), cursor - x


def render_hero_svg(theme: str) -> str:
    """Branded Warm Paper / Warm Espresso hero banner with monogram and opening statement."""
    t = THEMES[theme]
    w, h = 840, 162
    aria = (
        "Daniel Manzela — I build AI products that take real work off people's plates"
        "—and the guardrails that make them safe to run without someone babysitting every step."
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{xml_escape(aria)}">',
        branded_card_shell(w, h, 14, theme, "hero", top_bar=True),
        # Brand monogram tile (matches portfolio index.html)
        f'<rect x="26" y="24" width="46" height="46" rx="10" '
        f'fill="{t["surface"]}" stroke="{t["edge"]}" stroke-width="1"/>',
        f'<text x="49" y="54" text-anchor="middle" font-family="{SERIF}" '
        f'font-size="20" font-weight="700" font-style="italic" fill="{t["acc"]}">DM</text>',
        # Editorial serif display name (matches portfolio index.html Fraunces/Georgia voice)
        f'<text x="86" y="56" font-family="{SERIF}" font-size="28" font-weight="700" '
        f'letter-spacing="-0.3" fill="{t["ink"]}">Daniel Manzela</text>',
        # Subtle Tel Aviv location pill
        f'<rect x="718" y="35" width="96" height="24" rx="12" '
        f'fill="{t["surface"]}" stroke="{t["edge"]}" stroke-width="1"/>',
        f'<circle cx="733" cy="47" r="3" fill="{t["acc"]}"/>',
        f'<text x="744" y="50.5" font-family="{MONO}" font-size="9.5" '
        f'letter-spacing="1.3" fill="{t["dim"]}">TEL AVIV</text>',
        # Editorial hairline
        f'<line x1="26" y1="88" x2="814" y2="88" stroke="{t["edge_soft"]}" stroke-width="1"/>',
        # Exact opening sentence (two balanced lines)
        f'<text x="26" y="116" font-family="{SANS}" font-size="16.3" font-weight="500" '
        f'fill="{t["ink"]}">I build AI products that take real work off people\'s plates—and the guardrails</text>',
        f'<text x="26" y="141" font-family="{SANS}" font-size="16.3" font-weight="500" '
        f'fill="{t["ink"]}">that make them safe to run without someone babysitting every step.</text>',
        "</svg>",
    ]
    return "".join(parts) + "\n"


def render_pill_svg(slug: str, theme: str) -> str:
    """Tactile capsule button for header links (34px viewBox gives wrapped rows clean spacing)."""
    t = THEMES[theme]
    label, kind, w = PILLS[slug]
    h, ch = 34, 28
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{xml_escape(label)}">',
        '<g transform="translate(0,3)">',
    ]
    if kind == "primary":
        ax = w - 20
        parts.extend(
            [
                f'<rect x="0.5" y="0.5" width="{w - 1}" height="{ch - 1}" rx="13.5" '
                f'fill="{t["acc_btn"]}" stroke="{t["acc_btn_edge"]}" stroke-width="1"/>',
                f'<text x="14" y="18" font-family="{SANS}" font-size="11.5" '
                'font-weight="600" fill="#fffaf5">'
                f"{xml_escape(label)}</text>",
                f'<path d="M{ax},17 L{ax + 6},11 M{ax + 1.5},11 H{ax + 6} V15.5" '
                'fill="none" stroke="#fffaf5" stroke-width="1.4" '
                'stroke-linecap="round" stroke-linejoin="round"/>',
            ]
        )
    elif kind == "email":
        parts.extend(
            [
                f'<rect x="0.5" y="0.5" width="{w - 1}" height="{ch - 1}" rx="13.5" '
                f'fill="{t["pill_bg"]}" stroke="{t["edge"]}" stroke-width="1"/>',
                f'<rect x="12" y="9.5" width="12" height="9" rx="1.6" '
                f'fill="none" stroke="{t["acc"]}" stroke-width="1.3"/>',
                f'<path d="M12.5,10.2 L18,14.5 L23.5,10.2" '
                f'fill="none" stroke="{t["acc"]}" stroke-width="1.3" '
                'stroke-linecap="round" stroke-linejoin="round"/>',
                f'<text x="30" y="18" font-family="{SANS}" font-size="11.5" '
                f'font-weight="500" fill="{t["ink"]}">{xml_escape(label)}</text>',
            ]
        )
    else:
        ax = w - 19
        parts.extend(
            [
                f'<rect x="0.5" y="0.5" width="{w - 1}" height="{ch - 1}" rx="13.5" '
                f'fill="{t["pill_bg"]}" stroke="{t["edge"]}" stroke-width="1"/>',
                f'<circle cx="13" cy="14" r="2.4" fill="{t["acc"]}"/>',
                f'<text x="21" y="18" font-family="{SANS}" font-size="11.5" '
                f'font-weight="500" fill="{t["ink"]}">{xml_escape(label)}</text>',
                f'<path d="M{ax},17 L{ax + 5.5},11.5 M{ax + 1.2},11.5 H{ax + 5.5} V15.8" '
                f'fill="none" stroke="{t["dim"]}" stroke-width="1.3" '
                'stroke-linecap="round" stroke-linejoin="round"/>',
            ]
        )
    parts.append("</g></svg>")
    return "".join(parts) + "\n"


def render_masthead_svg(theme: str) -> str:
    """Plain-English 4-step workflow diagram on branded Warm Paper / Espresso canvas."""
    t = THEMES[theme]
    w, h = 840, 202
    stages = [
        ("01", "FILTER", "Check inputs first", "Catch bad data in plain code"),
        ("02", "RUN", "Focused AI step", "One clear job at a time"),
        ("03", "VERIFY", "Separate check", "Never grades its own work"),
        ("04", "REMEMBER", "Shared memory", "Carry context across tools"),
    ]
    pad_x = 24
    card_w, card_h, gap, top_y = 183, 86, 20, 58
    mid_y = top_y + card_h / 2

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" '
        'aria-label="How these systems work: Check inputs first, run a focused AI step, verify separately, and keep shared memory across tools">',
        branded_card_shell(w, h, 14, theme, "mast", top_bar=False),
        # Header strip
        f'<text x="{pad_x}" y="30" font-family="{SANS}" font-size="10" font-weight="600" '
        f'letter-spacing="2.0" fill="{t["dim"]}">HOW THESE SYSTEMS WORK</text>',
        f'<text x="{w - pad_x}" y="30" text-anchor="end" font-family="{SANS}" font-size="10" '
        f'font-weight="600" letter-spacing="2.0" fill="{t["acc"]}">GUARDRAILS AROUND AI</text>',
        f'<line x1="{pad_x}" y1="42" x2="{w - pad_x}" y2="42" stroke="{t["edge"]}" stroke-width="1"/>',
    ]

    for i, (num, tag, title, sub) in enumerate(stages):
        x = pad_x + i * (card_w + gap)
        parts.append(
            f'<rect x="{x}" y="{top_y}" width="{card_w}" height="{card_h}" rx="8" '
            f'fill="{t["surface"]}" stroke="{t["edge"]}" stroke-width="1"/>'
        )
        # Subtle top terracotta tab on each elevated stage card
        parts.append(
            f'<rect x="{x + 14}" y="{top_y}" width="26" height="2" rx="1" fill="{t["acc"]}"/>'
        )
        parts.append(
            f'<text x="{x + 14}" y="{top_y + 25}" font-family="{MONO}" font-size="10" '
            f'font-weight="700" fill="{t["acc"]}">{num}</text>'
        )
        parts.append(
            f'<text x="{x + 35}" y="{top_y + 25}" font-family="{SANS}" font-size="9.5" '
            f'font-weight="600" letter-spacing="1.4" fill="{t["dim"]}">{xml_escape(tag)}</text>'
        )
        parts.append(
            f'<text x="{x + 14}" y="{top_y + 50}" font-family="{SANS}" font-size="13" '
            f'font-weight="600" fill="{t["ink"]}">{xml_escape(title)}</text>'
        )
        parts.append(
            f'<text x="{x + 14}" y="{top_y + 69}" font-family="{SANS}" font-size="10.5" '
            f'fill="{t["ink2"]}">{xml_escape(sub)}</text>'
        )
        if i < len(stages) - 1:
            ax0 = x + card_w + 3
            ax1 = x + card_w + gap - 5
            parts.append(
                f'<g><animate attributeName="opacity" values="0.5;1;0.5" dur="3.2s" '
                f'begin="{i * 0.5:.1f}s" repeatCount="indefinite"/>'
                f'<line x1="{ax0}" y1="{mid_y:.1f}" x2="{ax1}" y2="{mid_y:.1f}" '
                f'stroke="{t["acc"]}" stroke-width="1.5"/>'
                f'<polygon points="{ax1 + 4},{mid_y:.1f} {ax1 - 2},{mid_y - 3.5:.1f} '
                f'{ax1 - 2},{mid_y + 3.5:.1f}" fill="{t["acc"]}"/></g>'
            )

    # Return loop from stage 04 back to stage 01 with elevated center capsule
    x_right = pad_x + 3 * (card_w + gap) + card_w / 2
    x_left = pad_x + card_w / 2
    loop_y = 172
    pill_x, pill_w = 172, 496
    parts.append(
        f'<path d="M{x_right:.1f},{top_y + card_h} V{loop_y} H{pill_x + pill_w}" '
        f'fill="none" stroke="{t["dim"]}" stroke-opacity="0.6" stroke-width="1.2" stroke-dasharray="3,3"/>'
    )
    parts.append(
        f'<path d="M{pill_x},{loop_y} H{x_left:.1f} V{top_y + card_h + 6}" '
        f'fill="none" stroke="{t["dim"]}" stroke-opacity="0.6" stroke-width="1.2" stroke-dasharray="3,3"/>'
    )
    parts.append(
        f'<polygon points="{x_left:.1f},{top_y + card_h + 1} '
        f'{x_left - 3.5:.1f},{top_y + card_h + 7} '
        f'{x_left + 3.5:.1f},{top_y + card_h + 7}" fill="{t["dim"]}"/>'
    )
    parts.append(
        f'<rect x="{pill_x}" y="{loop_y - 11}" width="{pill_w}" height="22" rx="11" '
        f'fill="{t["surface"]}" stroke="{t["edge"]}" stroke-width="1"/>'
    )
    parts.append(
        f'<text x="{w / 2:.0f}" y="{loop_y + 3.2:.1f}" text-anchor="middle" font-family="{MONO}" '
        f'font-size="9.2" letter-spacing="0.9" fill="{t["ink2"]}">'
        "LOG EVERY MISTAKE · HARD SPEND LIMITS · HUMAN YES ON BIG DECISIONS</text>"
    )
    parts.append("</svg>")
    return "".join(parts) + "\n"


def render_card_header_svg(card_id: str, state: str | None, theme: str) -> str:
    """Branded Bento card header bar with left terracotta stripe and live status capsule."""
    t = THEMES[theme]
    title, sys_id = CARDS[card_id]
    w, h = 336, 42
    uid = f"c-{card_id}"

    if sys_id is None:
        badge_label = "OPEN SOURCE"
        aria = f"{title} — Open source"
        pill_w = 90
        pill_x = w - 12 - pill_w
        badge_svg = (
            f'<rect x="{pill_x}" y="10" width="{pill_w}" height="22" rx="11" '
            f'fill="{t["surface"]}" stroke="{t["edge"]}" stroke-width="1"/>'
            f'<text x="{pill_x + pill_w / 2:.1f}" y="24.2" text-anchor="middle" '
            f'font-family="{MONO}" font-size="8.8" letter-spacing="0.7" '
            f'fill="{t["dim"]}">{badge_label}</text>'
        )
    elif state == "operational":
        aria = f"{title} — live"
        pill_w = 58
        pill_x = w - 12 - pill_w
        badge_svg = (
            f'<rect x="{pill_x}" y="10" width="{pill_w}" height="22" rx="11" '
            f'fill="{t["acc_tint"]}" stroke="{t["acc_edge"]}" stroke-width="1"/>'
            f'<circle cx="{pill_x + 12.5}" cy="21" r="3.3" fill="{t["acc"]}">'
            '<animate attributeName="opacity" values="1;0.32;1" dur="2.4s" repeatCount="indefinite"/>'
            "</circle>"
            f'<text x="{pill_x + 22}" y="24.3" font-family="{MONO}" font-size="9.2" '
            f'font-weight="700" letter-spacing="0.8" fill="{t["acc"]}">LIVE</text>'
        )
    elif state == "archived":
        aria = f"{title} — archived"
        pill_w = 80
        pill_x = w - 12 - pill_w
        badge_svg = (
            f'<rect x="{pill_x}" y="10" width="{pill_w}" height="22" rx="11" '
            f'fill="{t["surface"]}" stroke="{t["edge"]}" stroke-width="1"/>'
            f'<circle cx="{pill_x + 12}" cy="21" r="3.1" fill="{t["dim"]}"/>'
            f'<text x="{pill_x + 20.5}" y="24.2" font-family="{MONO}" font-size="8.8" '
            f'letter-spacing="0.6" fill="{t["dim"]}">ARCHIVED</text>'
        )
    else:
        # Unverified: hollow dot per README status contract
        aria = f"{title} — unverified"
        pill_w = 90
        pill_x = w - 12 - pill_w
        badge_svg = (
            f'<rect x="{pill_x}" y="10" width="{pill_w}" height="22" rx="11" '
            f'fill="{t["surface"]}" stroke="{t["edge"]}" stroke-width="1"/>'
            f'<circle cx="{pill_x + 11.5}" cy="21" r="3.1" fill="none" '
            f'stroke="{t["dim"]}" stroke-width="1.4"/>'
            f'<text x="{pill_x + 20}" y="24.2" font-family="{MONO}" font-size="8.8" '
            f'letter-spacing="0.5" fill="{t["dim"]}">UNVERIFIED</text>'
        )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{xml_escape(aria)}">',
        "<defs>"
        f'<linearGradient id="{uid}-bg" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{t["bg0"]}"/>'
        f'<stop offset="100%" stop-color="{t["bg1"]}"/>'
        "</linearGradient>"
        f'<pattern id="{uid}-dots" width="16" height="16" patternUnits="userSpaceOnUse">'
        f'<circle cx="8" cy="8" r="0.75" fill="{t["acc"]}" fill-opacity="{t["dot_op"]}"/>'
        "</pattern>"
        f'<clipPath id="{uid}-clip">'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="8"/>'
        "</clipPath>"
        "</defs>",
        f'<g clip-path="url(#{uid}-clip)">'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-bg)"/>'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-dots)"/>'
        f'<rect x="0" y="0" width="3.5" height="{h}" fill="{t["acc"]}"/>'
        "</g>",
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="8" '
        f'fill="none" stroke="{t["edge"]}" stroke-width="1"/>',
        f'<text x="16" y="26" font-family="{SANS}" font-size="14.2" font-weight="700" '
        f'fill="{t["ink"]}">{xml_escape(title)}</text>',
        badge_svg,
        "</svg>",
    ]
    return "".join(parts) + "\n"


def render_divider_svg(theme: str) -> str:
    """Editorial terracotta-accented section divider."""
    t = THEMES[theme]
    w, h = 840, 12
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="presentation">'
        f'<rect x="0" y="5" width="36" height="2" rx="1" fill="{t["acc"]}"/>'
        f'<polygon points="45,3.2 47.8,6 45,8.8 42.2,6" fill="{t["acc"]}" fill-opacity="0.75"/>'
        f'<line x1="56" y1="6" x2="{w}" y2="6" stroke="{t["edge"]}" stroke-width="1"/>'
        "</svg>\n"
    )


def render_telemetry_svg(
    commits: dict,
    langdata: dict,
    stamp: str,
    stale_since: str | None,
    theme: str,
) -> str:
    """Unified side-by-side GitHub telemetry panel on branded Warm Paper / Espresso canvas."""
    t = THEMES[theme]
    glyphs = load_json(PROFILE / "glyphs" / "fraunces-glyphs.json")
    w, h = 840, 240
    pad_x = 24

    # --- Commit pulse data (weekly Monday buckets, trailing 52 weeks)
    weekly: dict[str, int] = {}
    for d in commits["days"]:
        day = date.fromisoformat(d["date"])
        wk = (day - timedelta(days=day.isoweekday() - 1)).isoformat()
        weekly[wk] = weekly.get(wk, 0) + d["count"]
    weeks = sorted(weekly)[-52:]
    values = [weekly[wk] for wk in weeks]
    total_commits = commits.get("total", sum(values))

    x0, x1 = float(pad_x), 494.0
    y_top, y_bot = 104.0, 168.0
    y_mid = (y_top + y_bot) / 2.0
    peak = max(values) or 1
    step = (x1 - x0) / max(len(values) - 1, 1)

    def yfor(v: int) -> float:
        return y_bot - (math.sqrt(v) / math.sqrt(peak)) * (y_bot - y_top)

    pts = [(x0 + i * step, yfor(v)) for i, v in enumerate(values)]
    line_d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area_d = (
        f"M{x0:.1f},{y_bot:.1f} L"
        + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        + f" L{x1:.1f},{y_bot:.1f} Z"
    )
    zero_dots = "".join(
        f'<circle fill="{t["dim"]}" fill-opacity="0.35" cx="{x0 + i * step:.1f}" '
        f'cy="{y_bot:.1f}" r="1.4"/>'
        for i, v in enumerate(values)
        if v == 0
    )
    peak_idx = max(range(len(values)), key=lambda i: values[i])
    px, py = pts[peak_idx]

    month_ticks = []
    last_tx = -999.0
    for i, wk in enumerate(weeks):
        d = date.fromisoformat(wk)
        tx = x0 + i * step
        if d.day <= 7 and (tx - last_tx) >= 38.0 and tx <= x1 - 18.0:
            month_ticks.append(
                f'<text x="{tx:.0f}" y="185" font-family="{SANS}" font-size="9" '
                f'fill="{t["dim"]}">{d.strftime("%b").upper()}</text>'
            )
            last_tx = tx

    total_str = f"{total_commits:,}"
    num_size = 34.0
    num_run, num_w = glyph_run(total_str, glyphs, num_size, float(pad_x), 84.0, t["ink"])

    # --- Language bars (top 4 + Other) with full-width recessed tracks
    langs = [l for l in langdata["langs"] if l["lang"] not in LANG_EXCLUDE_LANGS]
    top = langs[:4]
    other = sum(l["bytes"] for l in langs[4:])
    rows = [(l["lang"], l["bytes"]) for l in top] + ([("Other", other)] if other else [])
    total_bytes = sum(b for _, b in rows) or 1
    widest = rows[0][1] or 1
    opacities = [1.0, 0.82, 0.66, 0.52, 0.40] if theme == "dark" else [1.0, 0.80, 0.62, 0.48, 0.35]

    lang_svg = []
    label_x = 534.0
    bar_x = 614.0
    max_bar = 148.0
    for i, (name, b) in enumerate(rows):
        y = 64.0 + i * 25.0
        bar = max((b / widest) * max_bar, 6.0)
        pct = f"{b * 100 / total_bytes:.1f}%"
        lang_svg.append(
            f'<text x="{label_x:.0f}" y="{y + 7.5:.1f}" font-family="{SANS}" '
            f'font-size="11" font-weight="500" fill="{t["ink"]}">{xml_escape(name)}</text>'
        )
        lang_svg.append(
            f'<rect x="{bar_x:.0f}" y="{y:.0f}" width="{max_bar:.0f}" height="8" rx="4" '
            f'fill="{t["track"]}"/>'
        )
        lang_svg.append(
            f'<rect x="{bar_x:.0f}" y="{y:.0f}" width="{bar:.1f}" height="8" rx="4" '
            f'fill="{t["acc"]}" fill-opacity="{opacities[i]:.2f}"/>'
        )
        lang_svg.append(
            f'<text x="{w - pad_x}" y="{y + 7.5:.1f}" text-anchor="end" font-family="{MONO}" '
            f'font-size="10.5" fill="{t["ink2"]}">{pct}</text>'
        )

    left_footer = "PUBLIC REPOSITORIES · UPDATED NIGHTLY"
    footer_fill = t["dim"]
    if stale_since:
        left_footer = f"⚠ DATA STALE SINCE {stale_since} · " + left_footer
        footer_fill = t["acc"]

    aria = (
        f"GitHub activity: {total_commits} commits across public repositories in the last 12 months; "
        + ", ".join(f"{n} {b * 100 / total_bytes:.1f}%" for n, b in rows)
    )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{xml_escape(aria)}">',
        branded_card_shell(w, h, 14, theme, "tel", top_bar=False),
        "<defs>"
        '<linearGradient id="tel-area" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{t["acc"]}" stop-opacity="0.24"/>'
        f'<stop offset="100%" stop-color="{t["acc"]}" stop-opacity="0.02"/>'
        "</linearGradient>"
        "</defs>",
        # Column headers
        f'<text x="{pad_x}" y="30" font-family="{SANS}" font-size="10" font-weight="600" '
        f'letter-spacing="2.0" fill="{t["dim"]}">COMMITS · LAST 12 MONTHS</text>',
        f'<text x="{label_x:.0f}" y="30" font-family="{SANS}" font-size="10" font-weight="600" '
        f'letter-spacing="2.0" fill="{t["dim"]}">LANGUAGES · PUBLIC CODE</text>',
        f'<line x1="{pad_x}" y1="42" x2="{w - pad_x}" y2="42" stroke="{t["edge"]}" stroke-width="1"/>',
        # Left column: metric + sparkline + subtle reference grid
        num_run,
        f'<text x="{pad_x + num_w + 12:.1f}" y="79" font-family="{SANS}" font-size="11" '
        f'fill="{t["dim"]}">commits across my public repos</text>',
        f'<line x1="{x0:.0f}" y1="{y_top:.0f}" x2="{x1:.0f}" y2="{y_top:.0f}" '
        f'stroke="{t["edge_soft"]}" stroke-width="1" stroke-dasharray="2,4"/>',
        f'<line x1="{x0:.0f}" y1="{y_mid:.0f}" x2="{x1:.0f}" y2="{y_mid:.0f}" '
        f'stroke="{t["edge_soft"]}" stroke-width="1" stroke-dasharray="2,4"/>',
        f'<path fill="url(#tel-area)" d="{area_d}"/>',
        f'<path fill="none" stroke="{t["acc"]}" stroke-width="1.9" stroke-linejoin="round" d="{line_d}"/>',
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="{t["surface"]}" '
        f'stroke="{t["acc"]}" stroke-width="1.8"/>',
        f'<line x1="{x0:.0f}" y1="{y_bot:.0f}" x2="{x1:.0f}" y2="{y_bot:.0f}" '
        f'stroke="{t["edge"]}" stroke-width="1"/>',
        zero_dots,
        "".join(month_ticks),
        # Center vertical rule
        f'<line x1="514" y1="56" x2="514" y2="190" stroke="{t["edge"]}" stroke-width="1"/>',
        # Right column: language bars
        "".join(lang_svg),
        # Bottom rule + footer
        f'<line x1="{pad_x}" y1="204" x2="{w - pad_x}" y2="204" stroke="{t["edge"]}" stroke-width="1"/>',
        f'<text x="{pad_x}" y="223" font-family="{MONO}" font-size="9" letter-spacing="0.6" '
        f'fill="{footer_fill}">{xml_escape(left_footer)}</text>',
        f'<text x="{w - pad_x}" y="223" text-anchor="end" font-family="{MONO}" '
        f'font-size="9" letter-spacing="0.6" fill="{t["dim"]}">LAST SYNC {xml_escape(stamp)}</text>',
        "</svg>",
    ]
    return "".join(parts) + "\n"


# -------------------------------------------------------------- validation


def expected_svg_paths() -> list[Path]:
    paths: list[Path] = []
    for theme in ("light", "dark"):
        paths.extend(
            [
                PROFILE / f"hero-{theme}.svg",
                PROFILE / f"masthead-{theme}.svg",
                PROFILE / f"divider-{theme}.svg",
                PROFILE / f"telemetry-{theme}.svg",
            ]
        )
        for slug in PILLS:
            paths.append(PROFILE / "pills" / f"{slug}-{theme}.svg")
        for card_id in CARDS:
            paths.append(PROFILE / "cards" / f"{card_id}-{theme}.svg")
    return paths


def validate(readme_text: str) -> list[str]:
    problems = []
    for name in MARKER_SECTIONS:
        if (
            f"<!--START_SECTION:{name}-->" not in readme_text
            or f"<!--END_SECTION:{name}-->" not in readme_text
        ):
            problems.append(f"marker pair missing: {name}")
    hit = SANITIZER_FORBIDDEN.search(readme_text)
    if hit:
        problems.append(f"sanitizer-stripped markup in README: {hit.group(0)!r}")
    expected = expected_svg_paths()
    expected_set = {p.resolve() for p in expected}
    for svg in expected:
        if not svg.exists():
            problems.append(f"missing generated asset: {svg.relative_to(ROOT)}")
            continue
        try:
            ET.fromstring(svg.read_text(encoding="utf-8"))
        except ET.ParseError as exc:
            problems.append(f"malformed SVG {svg.relative_to(ROOT)}: {exc}")
    for ref in sorted(set(re.findall(r'(?:src|srcset)="(profile/[^"]+)"', readme_text))):
        if not (ROOT / ref).exists():
            problems.append(f"README references missing SVG: {ref}")
    for disk_svg in sorted(PROFILE.rglob("*.svg")):
        if disk_svg.resolve() not in expected_set:
            problems.append(f"orphan SVG under profile/: {disk_svg.relative_to(ROOT)}")
    return problems


# --------------------------------------------------------------------- main


def main() -> int:
    check = "--check" in sys.argv
    offline = check or "--offline" in sys.argv
    failures: list[str] = []

    if check:
        commits = load_json(PROFILE / "data" / "commits.json")
        langs = load_json(PROFILE / "data" / "languages.json")
        status_cache = load_json(PROFILE / "data" / "status.json") or {}
        if not commits or not langs:
            print("::error::missing committed telemetry data (commits.json / languages.json)")
            return 2
        problems = validate(README.read_text(encoding="utf-8"))
        for theme in ("light", "dark"):
            ET.fromstring(render_telemetry_svg(commits, langs, "0000-00-00", None, theme))
            deterministic = [
                (PROFILE / f"hero-{theme}.svg", render_hero_svg(theme)),
                (PROFILE / f"masthead-{theme}.svg", render_masthead_svg(theme)),
                (PROFILE / f"divider-{theme}.svg", render_divider_svg(theme)),
                *(
                    (PROFILE / "pills" / f"{slug}-{theme}.svg", render_pill_svg(slug, theme))
                    for slug in PILLS
                ),
            ]
            for card_id, (_, sys_id) in CARDS.items():
                for st in ("operational", "unverified", "archived"):
                    ET.fromstring(render_card_header_svg(card_id, st, theme))
                cur_state = (status_cache.get(sys_id) or {}).get("state", "unverified") if sys_id else None
                deterministic.append(
                    (
                        PROFILE / "cards" / f"{card_id}-{theme}.svg",
                        render_card_header_svg(card_id, cur_state, theme),
                    )
                )
            for path, rendered in deterministic:
                ET.fromstring(rendered)
                if path.exists() and path.read_text(encoding="utf-8") != rendered:
                    problems.append(
                        f"out-of-sync SVG {path.relative_to(ROOT)} (run: python profile/build_profile.py --offline)"
                    )
        for p in problems:
            print(f"::error::{p}")
        print("check:", "FAILED" if problems else "ok")
        return 2 if problems else 0

    today = now_utc().strftime("%Y-%m-%d")
    stale_since: str | None = None

    status = probe_systems(offline)

    releases = writing = None
    if not offline:
        langs_ok = fetch_languages()
        commits_ok = fetch_commits() if langs_ok else False
        if not langs_ok:
            cached = load_json(PROFILE / "data" / "languages.json") or {}
            stale_since = cached.get("as_of", today)
            failures.append("languages (GitHub GraphQL) fetch failed — keeping committed data")
        if not commits_ok:
            cached = load_json(PROFILE / "data" / "commits.json") or {}
            stale_since = stale_since or cached.get("as_of", today)
            failures.append("commits (GitHub GraphQL) fetch failed — keeping committed data")

        releases = fetch_releases()
        if releases is None:
            failures.append("releases (GitHub GraphQL) fetch failed — keeping last list")
        writing = fetch_writing()
        if writing is None:
            failures.append("writing (Medium RSS) fetch failed — keeping last list")

    commits = load_json(PROFILE / "data" / "commits.json")
    langs = load_json(PROFILE / "data" / "languages.json")
    if not commits or not langs:
        print("::error::telemetry data unavailable and no committed cache exists")
        return 2

    stamp = (commits.get("as_of") or langs.get("as_of") or today) if offline else today

    # ---- render assets
    for theme in ("light", "dark"):
        write_if_changed(PROFILE / f"hero-{theme}.svg", render_hero_svg(theme))
        write_if_changed(PROFILE / f"masthead-{theme}.svg", render_masthead_svg(theme))
        write_if_changed(PROFILE / f"divider-{theme}.svg", render_divider_svg(theme))
        write_if_changed(
            PROFILE / f"telemetry-{theme}.svg",
            render_telemetry_svg(commits, langs, stamp, stale_since, theme),
        )
        for slug in PILLS:
            write_if_changed(
                PROFILE / "pills" / f"{slug}-{theme}.svg",
                render_pill_svg(slug, theme),
            )
        for card_id, (_, sys_id) in CARDS.items():
            card_state = status[sys_id]["state"] if sys_id else None
            write_if_changed(
                PROFILE / "cards" / f"{card_id}-{theme}.svg",
                render_card_header_svg(card_id, card_state, theme),
            )

    # ---- rewrite README marker sections
    text = README.read_text(encoding="utf-8")
    stamp_note = f"⚠ stale since {stale_since}" if stale_since else stamp
    text = rewrite_section(text, "stamp", stamp_note)
    if releases:
        text = rewrite_section(text, "releases", "\n" + "\n".join(releases) + "\n")
    if writing:
        text = rewrite_section(text, "writing", "\n" + "\n".join(writing) + "\n")

    problems = validate(text)
    if problems:
        for p in problems:
            print(f"::error::{p}")
        return 2

    write_if_changed(README, text)

    for f in failures:
        print(f"::warning::{f}")
    print("refresh:", "degraded (stale values held)" if failures else "ok")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
