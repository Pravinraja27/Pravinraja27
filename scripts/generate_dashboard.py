#!/usr/bin/env python3
"""
PRAVIN RAJA - GitHub Profile 4.0 Live Dashboard Generator
Fetches real GitHub stats, language distribution, recent activity, and
milestones via GitHub REST/GraphQL API and renders self-hosted cyber SVGs:
  - assets/dashboard.svg
  - assets/activity-panel.svg
  - assets/achievements-panel.svg
Zero external dependencies (Python 3 standard library only).
"""

import argparse
import datetime
import json
import os
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "Pravinraja27")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ASSETS_DIR = os.environ.get("ASSETS_DIR", "assets")

LANG_COLORS = {
    "Python": "#3572A5",
    "Java": "#B07219",
    "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "C": "#555555",
    "SQL": "#E38C00",
    "Shell": "#89E051",
    "Jupyter Notebook": "#DA5B0B",
}


def api_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Pravinraja27-Profile-4.0-Generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def graphql_contributions(username):
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "Pravinraja27-Profile-4.0-Generator",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            col = data["data"]["user"]["contributionsCollection"]
            return col["contributionCalendar"]["totalContributions"]
    except Exception:
        return None


def fetch_github_data(username):
    user = api_get(f"https://api.github.com/users/{username}")
    repos = api_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated")
    events = api_get(f"https://api.github.com/users/{username}/events/public?per_page=30")

    public_repos = user.get("public_repos", len(repos))
    followers = user.get("followers", 0)
    following = user.get("following", 0)
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)
    total_forks = sum(r.get("forks_count", 0) for r in repos)

    lang_bytes = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        lang_url = repo.get("languages_url")
        if lang_url:
            try:
                langs = api_get(lang_url)
                for k, v in langs.items():
                    lang_bytes[k] = lang_bytes.get(k, 0) + v
            except Exception:
                primary = repo.get("language")
                if primary:
                    lang_bytes[primary] = lang_bytes.get(primary, 0) + 1000
        elif repo.get("language"):
            primary = repo["language"]
            lang_bytes[primary] = lang_bytes.get(primary, 0) + 1000

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:5]
    top_langs = [(k, round((v / total_bytes) * 100, 1)) for k, v in sorted_langs]
    if not top_langs:
        top_langs = [("Python", 42.0), ("Java", 34.0), ("JavaScript", 14.0), ("HTML", 10.0)]

    contributions = graphql_contributions(username)
    if contributions is None:
        contributions = sum(
            len(e.get("payload", {}).get("commits", []))
            for e in events
            if e.get("type") == "PushEvent"
        )

    formatted_events = []
    for ev in events:
        etype = ev.get("type", "")
        repo_name = ev.get("repo", {}).get("name", "")
        created = ev.get("created_at", "")[:10]
        if etype == "PushEvent":
            n = len(ev.get("payload", {}).get("commits", [])) or 1
            formatted_events.append(("PUSH", f"Pushed {n} commit(s) to {repo_name}", created, "#00E5FF"))
        elif etype == "CreateEvent":
            ref_type = ev.get("payload", {}).get("ref_type", "repository")
            formatted_events.append(("CREATE", f"Created {ref_type} in {repo_name}", created, "#34D399"))
        elif etype == "PullRequestEvent":
            action = ev.get("payload", {}).get("action", "updated").capitalize()
            formatted_events.append(("PR", f"{action} pull request in {repo_name}", created, "#A855F7"))
        elif etype == "WatchEvent":
            formatted_events.append(("STAR", f"Starred {repo_name}", created, "#FBBF24"))
        elif etype == "ForkEvent":
            formatted_events.append(("FORK", f"Forked {repo_name}", created, "#60A5FA"))
        if len(formatted_events) >= 5:
            break

    if not formatted_events:
        today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        formatted_events = [
            ("PUSH", f"Synced profile automation in {username}/{username}", today, "#00E5FF"),
            ("BUILD", f"Active development on {username}/customer-intelligence-ai", today, "#34D399"),
            ("COLLAB", "Contributed to RAGHAVENDRA-11/civiclens-gemma4", today, "#A855F7"),
        ]

    return {
        "username": username,
        "public_repos": public_repos,
        "followers": followers,
        "following": following,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "contributions": contributions,
        "top_langs": top_langs,
        "events": formatted_events,
        "updated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


def demo_data(username):
    return {
        "username": username,
        "public_repos": 12,
        "followers": 10,
        "following": 12,
        "total_stars": 15,
        "total_forks": 4,
        "contributions": 180,
        "top_langs": [
            ("Python", 42.5),
            ("Java", 31.0),
            ("JavaScript", 13.5),
            ("HTML", 8.0),
            ("CSS", 5.0),
        ],
        "events": [
            ("PUSH", f"Upgraded {username}/{username} to Cyber Profile 4.0", "AUTO-SYNC", "#00E5FF"),
            ("BUILD", f"Enhanced AI analytics in {username}/customer-intelligence-ai", "FEATURED", "#34D399"),
            ("COLLAB", "Integrated AI civic pipeline in RAGHAVENDRA-11/civiclens-gemma4", "FEATURED", "#A855F7"),
            ("SYNC", "Run GitHub Action Update Live GitHub Dashboard to pull live telemetry", "READY", "#60A5FA"),
        ],
        "updated_utc": "Awaiting first GitHub Action sync",
    }


def render_dashboard_svg(d):
    bar_x = 32
    bar_w = 1036
    bar_segments = ""
    legend_items = ""
    cur_x = bar_x
    leg_x = 32
    palette = ["#00E5FF", "#3B82F6", "#8B5CF6", "#EC4899", "#34D399"]

    for idx, (lang, pct) in enumerate(d["top_langs"]):
        color = LANG_COLORS.get(lang, palette[idx % 5])
        seg_w = max(8, (pct / 100.0) * bar_w)
        if cur_x + seg_w > bar_x + bar_w:
            seg_w = max(0, (bar_x + bar_w) - cur_x)
        bar_segments += f'<rect x="{cur_x:.1f}" y="206" width="{seg_w:.1f}" height="12" fill="{color}"/>\n'
        cur_x += seg_w
        legend_items += (
            f'<circle cx="{leg_x + 6}" cy="242" r="5" fill="{color}"/>'
            f'<text x="{leg_x + 18}" y="246" class="mono" font-size="12" fill="#E2E8F0">'
            f'{escape(lang)} <tspan fill="#94A3B8">{pct}%</tspan></text>\n'
        )
        leg_x += 205

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 280" width="1100" height="280" role="img" aria-label="Live GitHub Analytics Dashboard">
  <defs>
    <linearGradient id="dBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070B19"/>
      <stop offset="100%" stop-color="#111630"/>
    </linearGradient>
    <linearGradient id="dLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00E5FF"/>
      <stop offset="50%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#A855F7"/>
    </linearGradient>
    <clipPath id="langClip">
      <rect x="32" y="206" width="1036" height="12" rx="6"/>
    </clipPath>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes liveBlink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
      .liveDot {{ animation: liveBlink 2s ease-in-out infinite; }}
    </style>
  </defs>

  <rect x="2" y="2" width="1096" height="276" rx="16" fill="url(#dBg)" stroke="url(#dLine)" stroke-width="1.6"/>

  <circle class="liveDot" cx="38" cy="34" r="5" fill="#10B981"/>
  <text x="52" y="39" class="mono" font-size="13" font-weight="700" fill="#00E5FF" letter-spacing="1.5">LIVE GITHUB TELEMETRY // @{escape(d["username"])}</text>
  <text x="1068" y="39" text-anchor="end" class="mono" font-size="11" fill="#64748B">SYNCED: {escape(d["updated_utc"])}</text>
  <line x1="32" y1="56" x2="1068" y2="56" stroke="#1E293B" stroke-width="1"/>

  <g transform="translate(32, 74)">
    <rect x="0" y="0" width="244" height="92" rx="12" fill="#0D1428" stroke="#1E3A5F" stroke-width="1.2"/>
    <text x="20" y="30" class="mono" font-size="11" font-weight="700" fill="#64748B" letter-spacing="1">PUBLIC REPOS</text>
    <text x="20" y="70" class="sans" font-size="34" font-weight="800" fill="#00E5FF">{d["public_repos"]}</text>

    <rect x="264" y="0" width="244" height="92" rx="12" fill="#0D1428" stroke="#1E3A5F" stroke-width="1.2"/>
    <text x="284" y="30" class="mono" font-size="11" font-weight="700" fill="#64748B" letter-spacing="1">TOTAL STARS</text>
    <text x="284" y="70" class="sans" font-size="34" font-weight="800" fill="#FBBF24">{d["total_stars"]}</text>

    <rect x="528" y="0" width="244" height="92" rx="12" fill="#0D1428" stroke="#1E3A5F" stroke-width="1.2"/>
    <text x="548" y="30" class="mono" font-size="11" font-weight="700" fill="#64748B" letter-spacing="1">FOLLOWERS</text>
    <text x="548" y="70" class="sans" font-size="34" font-weight="800" fill="#A855F7">{d["followers"]}</text>

    <rect x="792" y="0" width="244" height="92" rx="12" fill="#0D1428" stroke="#1E3A5F" stroke-width="1.2"/>
    <text x="812" y="30" class="mono" font-size="11" font-weight="700" fill="#64748B" letter-spacing="1">CONTRIBUTIONS</text>
    <text x="812" y="70" class="sans" font-size="34" font-weight="800" fill="#34D399">{d["contributions"]}+</text>
  </g>

  <text x="32" y="194" class="mono" font-size="11" font-weight="700" fill="#94A3B8" letter-spacing="1.2">TOP LANGUAGES DISTRIBUTION</text>
  <rect x="32" y="206" width="1036" height="12" rx="6" fill="#1E293B"/>
  <g clip-path="url(#langClip)">
    {bar_segments}
  </g>
  {legend_items}
</svg>
"""


def render_activity_svg(d):
    rows = ""
    y = 84
    for tag, msg, dt, color in d["events"][:5]:
        short_msg = (msg[:76] + "...") if len(msg) > 79 else msg
        rows += (
            f'<rect x="32" y="{y - 16}" width="72" height="22" rx="6" fill="{color}" fill-opacity="0.16" stroke="{color}" stroke-width="1"/>'
            f'<text x="68" y="{y - 1}" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{color}">{escape(tag)}</text>'
            f'<text x="120" y="{y}" class="sans" font-size="13.5" fill="#E2E8F0">{escape(short_msg)}</text>'
            f'<text x="1068" y="{y}" text-anchor="end" class="mono" font-size="11.5" fill="#64748B">{escape(dt)}</text>'
            f'<line x1="32" y1="{y + 14}" x2="1068" y2="{y + 14}" stroke="#1E293B" stroke-width="0.8"/>\n'
        )
        y += 38

    height = max(220, y + 20)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 {height}" width="1100" height="{height}" role="img" aria-label="Live GitHub Activity Feed">
  <defs>
    <linearGradient id="aBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070B19"/>
      <stop offset="100%" stop-color="#10172D"/>
    </linearGradient>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes pulseA {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
      .aDot {{ animation: pulseA 2s ease-in-out infinite; }}
    </style>
  </defs>
  <rect x="2" y="2" width="1096" height="{height - 4}" rx="16" fill="url(#aBg)" stroke="#1E3A5F" stroke-width="1.5"/>
  <circle class="aDot" cx="38" cy="32" r="5" fill="#00E5FF"/>
  <text x="52" y="37" class="mono" font-size="13" font-weight="700" fill="#00E5FF" letter-spacing="1.4">RECENT ACTIVITY STREAM</text>
  <text x="1068" y="37" text-anchor="end" class="mono" font-size="11" fill="#64748B">AUTO-UPDATED VIA GITHUB ACTIONS</text>
  <line x1="32" y1="54" x2="1068" y2="54" stroke="#1E293B" stroke-width="1"/>
  {rows}
</svg>
"""


def render_achievements_svg(d):
    cards = [
        ("CODE ARCHITECT", f"{d['public_repos']} Public Repos", "Consistent full-stack & AI builds", "#00E5FF"),
        ("DATA SCIENCE INTERN", "BICS Global", "Completed applied ML internship", "#34D399"),
        ("HACKATHON BUILDER", "Hacktoberfest", "Active community & team contributor", "#A855F7"),
        ("OPEN SOURCE PULSE", f"{d['contributions']}+ Contributions", f"{d['total_stars']} stars across repositories", "#FBBF24"),
    ]
    blocks = ""
    x = 32
    for title, stat, sub, color in cards:
        blocks += (
            f'<g transform="translate({x}, 68)">'
            f'<rect x="0" y="0" width="244" height="104" rx="12" fill="#0D1428" stroke="{color}" stroke-opacity="0.45" stroke-width="1.2"/>'
            f'<circle cx="24" cy="28" r="7" fill="{color}" fill-opacity="0.22" stroke="{color}" stroke-width="1.5"/>'
            f'<text x="40" y="32" class="mono" font-size="11" font-weight="700" fill="{color}" letter-spacing="0.8">{escape(title)}</text>'
            f'<text x="18" y="64" class="sans" font-size="18" font-weight="800" fill="#F8FAFC">{escape(stat)}</text>'
            f'<text x="18" y="86" class="sans" font-size="11.5" fill="#94A3B8">{escape(sub)}</text>'
            f'</g>\n'
        )
        x += 264

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 198" width="1100" height="198" role="img" aria-label="Developer Achievements and Milestones">
  <defs>
    <linearGradient id="acBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070B19"/>
      <stop offset="100%" stop-color="#130E29"/>
    </linearGradient>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
    </style>
  </defs>
  <rect x="2" y="2" width="1096" height="194" rx="16" fill="url(#acBg)" stroke="#4C1D95" stroke-width="1.5"/>
  <text x="32" y="38" class="mono" font-size="13" font-weight="700" fill="#C084FC" letter-spacing="1.4">DEVELOPER ACHIEVEMENT SYSTEM // MILESTONES</text>
  <text x="1068" y="38" text-anchor="end" class="mono" font-size="11" fill="#64748B">CLICK TO VIEW GITHUB ACHIEVEMENTS -&gt;</text>
  <line x1="32" y1="52" x2="1068" y2="52" stroke="#1E293B" stroke-width="1"/>
  {blocks}
</svg>
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Render initial offline placeholder SVGs")
    args = parser.parse_args()

    os.makedirs(ASSETS_DIR, exist_ok=True)
    if args.demo:
        data = demo_data(USERNAME)
    else:
        try:
            data = fetch_github_data(USERNAME)
        except (urllib.error.URLError, Exception) as exc:
            print(f"[WARN] GitHub API fetch failed ({exc}); falling back to demo data.")
            data = demo_data(USERNAME)

    with open(os.path.join(ASSETS_DIR, "dashboard.svg"), "w", encoding="utf-8") as f:
        f.write(render_dashboard_svg(data))
    with open(os.path.join(ASSETS_DIR, "activity-panel.svg"), "w", encoding="utf-8") as f:
        f.write(render_activity_svg(data))
    with open(os.path.join(ASSETS_DIR, "achievements-panel.svg"), "w", encoding="utf-8") as f:
        f.write(render_achievements_svg(data))

    print(f"[OK] Generated self-hosted 4.0 SVGs for @{USERNAME} in '{ASSETS_DIR}/'.")


if __name__ == "__main__":
    main()
