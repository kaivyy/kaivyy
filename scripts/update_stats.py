#!/usr/bin/env python3
"""Collect GitHub public repository telemetry and render light/dark SVG cards."""

from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "data" / "traffic_history.json"
LIGHT_SVG = ROOT_DIR / "photos" / "stats-light.svg"
DARK_SVG = ROOT_DIR / "photos" / "stats-dark.svg"
GH_BIN = "/usr/bin/gh"
OWNER = "kaivyy"


def run_gh_lines(endpoint: str) -> list[dict]:
    """Run gh api --paginate --jq '.[]' and parse one JSON object per line."""
    proc = subprocess.run(
        [GH_BIN, "api", "--paginate", endpoint, "--jq", ".[]"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"gh api failed for {endpoint}: {proc.stderr.strip()}")
    items: list[dict] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return items


def run_gh_object(endpoint: str) -> dict:
    """Run gh api on a single JSON object endpoint."""
    proc = subprocess.run(
        [GH_BIN, "api", endpoint],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"gh api failed for {endpoint}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def merge_daily(bucket: dict[str, dict[str, int]], entries: list[dict]) -> None:
    """Merge 14-day GitHub traffic entries into persistent date-keyed bucket."""
    for item in entries:
        ts = item.get("timestamp")
        if not ts:
            continue
        date_key = ts[:10]
        count = int(item.get("count", 0))
        uniques = int(item.get("uniques", 0))
        prev = bucket.get(date_key)
        if prev is None:
            bucket[date_key] = {"count": count, "uniques": uniques}
        else:
            prev["count"] = max(int(prev.get("count", 0)), count)
            prev["uniques"] = max(int(prev.get("uniques", 0)), uniques)


def load_history() -> dict:
    """Load existing traffic history JSON or initialize a clean schema."""
    if DATA_FILE.exists():
        with DATA_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data.setdefault("schema_version", 1)
            data.setdefault("repos", {})
            data.setdefault("summary", {})
            return data
    return {"schema_version": 1, "repos": {}, "summary": {}}


def render_svg(summary: dict, theme: str) -> str:
    """Render an 860x208 crisp telemetry SVG card matching kaivylabs brand palette."""
    if theme == "dark":
        palette = {
            "bg": "#0d1117",
            "tile": "#161b22",
            "border": "#30363d",
            "primary": "#e6edf3",
            "muted": "#8b949e",
            "accent": "#49a269",
            "label_accent": "#75d083",
        }
    else:
        palette = {
            "bg": "#ffffff",
            "tile": "#f6f8fa",
            "border": "#d0d7de",
            "primary": "#1f2e3b",
            "muted": "#57606a",
            "accent": "#318259",
            "label_accent": "#318259",
        }

    since = escape(str(summary["since"]))
    updated = escape(str(summary["updated_at"]))
    tiles = [
        ("CLONES", f"{summary['clones']:,}", f"since {since}"),
        ("REPO VIEWS", f"{summary['views']:,}", f"since {since}"),
        ("DOWNLOADS", f"{summary['downloads']:,}", f"{summary['releases']} releases"),
        ("STARS", f"{summary['stars']:,}", "public repos"),
        ("FORKS", f"{summary['forks']:,}", "community forks"),
        ("PUBLIC REPOS", f"{summary['public_repos']:,}", "original projects"),
    ]

    tile_parts: list[str] = []
    positions = [(24, 44), (299, 44), (574, 44), (24, 124), (299, 124), (574, 124)]
    for (tx, ty), (label, val, sub) in zip(positions, tiles):
        tile_parts.append(
            f'  <rect x="{tx}" y="{ty}" width="262" height="68" rx="6" '
            f'fill="{palette["tile"]}" stroke="{palette["border"]}" stroke-width="1"/>\n'
            f'  <text x="{tx + 16}" y="{ty + 22}" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" '
            f'font-size="11" font-weight="600" letter-spacing="0.5" fill="{palette["muted"]}">{escape(label)}</text>\n'
            f'  <text x="{tx + 16}" y="{ty + 51}" font-family="ui-monospace, SFMono-Regular, \'SF Mono\', Menlo, Consolas, monospace" '
            f'font-size="22" font-weight="700" fill="{palette["primary"]}">{escape(val)}</text>\n'
            f'  <text x="{tx + 246}" y="{ty + 50}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, \'SF Mono\', Menlo, Consolas, monospace" '
            f'font-size="11" fill="{palette["muted"]}">{escape(sub)}</text>'
        )

    tiles_svg = "\n".join(tile_parts)
    clip_id = f"card-clip-{theme}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="860" height="208" viewBox="0 0 860 208" role="img" aria-label="kaivyy telemetry summary">\n'
        f'  <defs>\n'
        f'    <clipPath id="{clip_id}">\n'
        f'      <rect x="0" y="0" width="860" height="208" rx="10"/>\n'
        f'    </clipPath>\n'
        f'  </defs>\n'
        f'  <g clip-path="url(#{clip_id})">\n'
        f'    <rect x="0" y="0" width="860" height="208" fill="{palette["bg"]}"/>\n'
        f'    <rect x="0" y="0" width="860" height="3" fill="{palette["accent"]}"/>\n'
        f'  </g>\n'
        f'  <rect x="0.5" y="0.5" width="859" height="207" rx="10" fill="none" stroke="{palette["border"]}" stroke-width="1"/>\n'
        f'  <circle cx="29" cy="23" r="3.5" fill="{palette["accent"]}"/>\n'
        f'  <text x="40" y="27" font-family="ui-monospace, SFMono-Regular, \'SF Mono\', Menlo, Consolas, monospace" '
        f'font-size="12" font-weight="600" fill="{palette["label_accent"]}">kaivyy / telemetry</text>\n'
        f'  <text x="836" y="27" text-anchor="end" font-family="ui-monospace, SFMono-Regular, \'SF Mono\', Menlo, Consolas, monospace" '
        f'font-size="11" fill="{palette["muted"]}">updated {updated} UTC</text>\n'
        f'{tiles_svg}\n'
        f'</svg>\n'
    )


def main() -> int:
    all_repos = run_gh_lines(f"users/{OWNER}/repos?per_page=100&type=owner")
    public_repos = [
        r for r in all_repos
        if not r.get("private", False) and not r.get("fork", False)
    ]
    public_names = {r["name"] for r in public_repos}

    history = load_history()
    # Strictly prune non-public or forked repos so private repos never leak into public repo
    history["repos"] = {
        name: rdata
        for name, rdata in history.get("repos", {}).items()
        if name in public_names
    }

    total_releases = 0
    total_downloads = 0
    traffic_success = 0
    traffic_errors = 0

    for repo in sorted(public_repos, key=lambda x: x["name"].lower()):
        name = repo["name"]
        entry = history["repos"].setdefault(name, {"clones": {}, "views": {}})
        entry.setdefault("clones", {})
        entry.setdefault("views", {})

        try:
            clones_data = run_gh_object(f"repos/{OWNER}/{name}/traffic/clones")
            merge_daily(entry["clones"], clones_data.get("clones", []))
            traffic_success += 1
        except RuntimeError as exc:
            traffic_errors += 1
            print(f"[warn] {exc}", file=sys.stderr)

        try:
            views_data = run_gh_object(f"repos/{OWNER}/{name}/traffic/views")
            merge_daily(entry["views"], views_data.get("views", []))
        except RuntimeError as exc:
            print(f"[warn] {exc}", file=sys.stderr)

        try:
            releases = run_gh_lines(f"repos/{OWNER}/{name}/releases?per_page=100")
            total_releases += len(releases)
            for rel in releases:
                for asset in rel.get("assets", []):
                    total_downloads += int(asset.get("download_count", 0))
        except RuntimeError as exc:
            print(f"[warn] {exc}", file=sys.stderr)

    if public_repos and traffic_success == 0 and traffic_errors > 0:
        print("[error] All traffic/clones API calls failed; aborting.", file=sys.stderr)
        return 1

    all_dates: list[str] = []
    total_clones = 0
    total_views = 0
    for rdata in history["repos"].values():
        for d, stats in rdata.get("clones", {}).items():
            all_dates.append(d)
            total_clones += int(stats.get("count", 0))
        for d, stats in rdata.get("views", {}).items():
            all_dates.append(d)
            total_views += int(stats.get("count", 0))

    today_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    since_date = min(all_dates) if all_dates else today_utc

    summary = {
        "public_repos": len(public_repos),
        "stars": sum(int(r.get("stargazers_count", 0)) for r in public_repos),
        "forks": sum(int(r.get("forks_count", 0)) for r in public_repos),
        "releases": total_releases,
        "downloads": total_downloads,
        "clones": total_clones,
        "views": total_views,
        "since": since_date,
        "updated_at": today_utc,
    }
    history["summary"] = summary

    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with DATA_FILE.open("w", encoding="utf-8") as fh:
        json.dump(history, fh, indent=2, sort_keys=True)
        fh.write("\n")

    LIGHT_SVG.parent.mkdir(parents=True, exist_ok=True)
    LIGHT_SVG.write_text(render_svg(summary, "light"), encoding="utf-8")
    DARK_SVG.write_text(render_svg(summary, "dark"), encoding="utf-8")

    print(
        f"Updated stats: repos={summary['public_repos']} stars={summary['stars']} "
        f"forks={summary['forks']} clones={summary['clones']} views={summary['views']} "
        f"downloads={summary['downloads']} since={summary['since']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
