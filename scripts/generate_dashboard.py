#!/usr/bin/env python3
"""
PRAVIN RAJA - Dynamic Animated GitHub Telemetry Generator
Fetches live GitHub stats, language distribution, weekly activity velocity,
recent events, and milestones via GitHub REST/GraphQL API and renders
self-hosted animated cyber SVGs:
  - assets/dashboard.svg
  - assets/activity-panel.svg
  - assets/achievements-panel.svg
  - assets/repos-panel.svg
  - assets/leetcode-panel.svg
  - assets/now-coding.svg
  - assets/streak-sticker.svg
Zero external dependencies (Python 3 standard library only).
"""

import argparse
import datetime
import json
import math
import os
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "Pravinraja27")
LEETCODE_USERNAME = os.environ.get("LEETCODE_USERNAME", "PRAVIN_RAJA_M")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ASSETS_DIR = os.environ.get("ASSETS_DIR", "assets")

LANG_COLORS = {
    "Python": "#00E5FF",
    "Java": "#F59E0B",
    "JavaScript": "#FACC15",
    "TypeScript": "#38BDF8",
    "HTML": "#F97316",
    "CSS": "#A855F7",
    "C": "#94A3B8",
    "C++": "#EC4899",
    "SQL": "#34D399",
    "Shell": "#4ADE80",
    "Jupyter Notebook": "#FB923C",
}


def api_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Pravinraja27-Profile-Telemetry-Generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def graphql_calendar(username):
    """Fetch total contributions, weekly counts (last 12 weeks), and streaks."""
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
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
            "User-Agent": "Pravinraja27-Profile-Telemetry-Generator",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            weeks = cal.get("weeks", [])
            weekly_totals = [
                sum(day.get("contributionCount", 0) for day in w.get("contributionDays", []))
                for w in weeks[-12:]
            ]
            # Compute current & longest streak
            all_days = [
                day for w in weeks for day in w.get("contributionDays", [])
            ]
            longest = 0
            run = 0
            for d in all_days:
                if d.get("contributionCount", 0) > 0:
                    run += 1
                    longest = max(longest, run)
                else:
                    run = 0
            # Current streak (allowing today to be 0 if day isn't finished yet)
            current = 0
            for idx in range(len(all_days) - 1, -1, -1):
                if all_days[idx].get("contributionCount", 0) > 0:
                    current += 1
                elif idx == len(all_days) - 1:
                    continue
                else:
                    break
            return {
                "total": cal.get("totalContributions", 0),
                "weekly": weekly_totals,
                "days": all_days,
                "current_streak": current,
                "longest_streak": longest,
            }
    except Exception:
        return None


def compute_weekly_from_events(events):
    """Build a 12-slot activity sparkline from public events when GraphQL isn't available."""
    now = datetime.datetime.now(datetime.timezone.utc).date()
    buckets = [0] * 12
    for ev in events:
        dt_str = ev.get("created_at", "")[:10]
        if not dt_str:
            continue
        try:
            d = datetime.date.fromisoformat(dt_str)
        except ValueError:
            continue
        days_ago = (now - d).days
        if 0 <= days_ago < 84:
            slot = 11 - (days_ago // 7)
            weight = ev.get("payload", {}).get("size") or len(ev.get("payload", {}).get("commits", [])) or 1
            buckets[slot] += max(1, min(weight, 8))
    return buckets


def fetch_github_data(username):
    user = api_get(f"https://api.github.com/users/{username}")
    repos = api_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated")
    events = api_get(f"https://api.github.com/users/{username}/events/public?per_page=50")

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

    cal = graphql_calendar(username)
    if cal is not None:
        contrib_value = str(cal["total"])
        contrib_label = "CONTRIBUTIONS (1Y)"
        contrib_num = cal["total"]
        weekly = cal["weekly"]
        weekly_label = "12-WEEK CONTRIBUTION PULSE"
        current_streak = cal["current_streak"]
        longest_streak = cal["longest_streak"]
    else:
        recent_pushes = sum(
            (e.get("payload", {}).get("size") or len(e.get("payload", {}).get("commits", [])) or 1)
            for e in events
            if e.get("type") == "PushEvent"
        )
        contrib_value = str(recent_pushes if recent_pushes > 0 else len(events))
        contrib_label = "RECENT COMMITS" if recent_pushes > 0 else "PUBLIC EVENTS"
        contrib_num = recent_pushes if recent_pushes > 0 else len(events)
        weekly = compute_weekly_from_events(events)
        weekly_label = "RECENT 12-WEEK ACTIVITY"
        current_streak = None
        longest_streak = None

    # Build top 4 recently active non-fork repos (excluding profile README repo)
    active_candidates = [
        r for r in repos
        if not r.get("fork") and r.get("name", "").lower() != username.lower()
    ]
    active_candidates.sort(
        key=lambda r: (
            1 if (r.get("language") or r.get("description")) else 0,
            r.get("pushed_at") or r.get("updated_at") or "",
        ),
        reverse=True,
    )
    active_repos = []
    for r in active_candidates[:4]:
        active_repos.append({
            "name": r.get("name", "repo"),
            "description": (r.get("description") or "").strip(),
            "language": r.get("language") or "Code",
            "stars": r.get("stargazers_count", 0),
            "forks": r.get("forks_count", 0),
            "updated": (r.get("pushed_at") or r.get("updated_at") or "")[:10],
        })

    formatted_events = []
    # Aggregate PushEvents per repository so the stream stays diverse & clean
    repo_pushes = {}
    repo_push_latest = {}
    seen_order = []
    for ev in events:
        etype = ev.get("type", "")
        repo_name = ev.get("repo", {}).get("name", "")
        created = ev.get("created_at", "")[:10]
        payload = ev.get("payload", {})
        if etype == "PushEvent":
            n = payload.get("size") or len(payload.get("commits", [])) or 1
            if repo_name not in repo_pushes:
                repo_pushes[repo_name] = 0
                repo_push_latest[repo_name] = created
                seen_order.append(("PUSH", repo_name, created))
            repo_pushes[repo_name] += n
            if created > repo_push_latest[repo_name]:
                repo_push_latest[repo_name] = created
        elif etype == "CreateEvent":
            ref_type = payload.get("ref_type", "repository")
            seen_order.append(("CREATE", f"Created {ref_type} in {repo_name}", created))
        elif etype == "PullRequestEvent":
            action = payload.get("action", "updated").capitalize()
            seen_order.append(("PR", f"{action} pull request in {repo_name}", created))
        elif etype == "WatchEvent":
            seen_order.append(("STAR", f"Starred {repo_name}", created))
        elif etype == "ForkEvent":
            seen_order.append(("FORK", f"Forked {repo_name}", created))
        elif etype == "IssuesEvent":
            action = payload.get("action", "updated").capitalize()
            seen_order.append(("ISSUE", f"{action} issue in {repo_name}", created))

    tag_colors = {
        "PUSH": "#00E5FF",
        "CREATE": "#34D399",
        "PR": "#A855F7",
        "STAR": "#FBBF24",
        "FORK": "#60A5FA",
        "ISSUE": "#F472B6",
    }
    for kind, content, created in seen_order:
        if kind == "PUSH":
            n = repo_pushes[content]
            word = "commit" if n == 1 else "commits"
            dt = repo_push_latest[content]
            formatted_events.append(("PUSH", f"Pushed {n} {word} to {content}", dt, tag_colors["PUSH"]))
        else:
            formatted_events.append((kind, content, created, tag_colors.get(kind, "#00E5FF")))
        if len(formatted_events) >= 5:
            break

    if not formatted_events:
        today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        formatted_events = [
            ("PUSH", f"Synced animated profile in {username}/{username}", today, "#00E5FF"),
            ("BUILD", f"Active development on {username}/customer-intelligence-ai", today, "#34D399"),
            ("COLLAB", "Contributed to RAGHAVENDRA-11/civiclens-gemma4", today, "#A855F7"),
        ]

    created_year = user.get("created_at", "")[:4] or "2024"

    # Real coding rhythm & latest push computed strictly from public event timestamps (IST +05:30)
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    latest_repo = f"{username}/{username}"
    latest_when = "RECENT"
    hour_counts = {"EARLY BIRD": 0, "DAY BUILDER": 0, "EVENING CODER": 0, "NIGHT OWL": 0}
    for ev in events:
        ts = ev.get("created_at", "")
        if not ts:
            continue
        try:
            dt_utc = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
            dt_ist = dt_utc.astimezone(ist)
        except ValueError:
            continue
        if latest_when == "RECENT" and ev.get("type") in ("PushEvent", "CreateEvent", "PullRequestEvent"):
            latest_repo = ev.get("repo", {}).get("name", latest_repo)
            latest_when = dt_ist.strftime("%Y-%m-%d %H:%M IST")
        h = dt_ist.hour
        if 5 <= h <= 11:
            hour_counts["EARLY BIRD"] += 1
        elif 12 <= h <= 16:
            hour_counts["DAY BUILDER"] += 1
        elif 17 <= h <= 21:
            hour_counts["EVENING CODER"] += 1
        else:
            hour_counts["NIGHT OWL"] += 1

    rhythm = max(hour_counts.items(), key=lambda x: x[1])[0] if any(hour_counts.values()) else "ACTIVE BUILDER"

    return {
        "username": username,
        "public_repos": public_repos,
        "followers": followers,
        "following": following,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "contrib_value": contrib_value,
        "contrib_label": contrib_label,
        "contrib_num": contrib_num,
        "weekly": weekly,
        "weekly_label": weekly_label,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "top_langs": top_langs,
        "lang_count": len(lang_bytes),
        "events": formatted_events,
        "created_year": created_year,
        "updated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "active_repos": active_repos,
        "latest_repo": latest_repo,
        "latest_when": latest_when,
        "rhythm": rhythm,
    }


def demo_data(username):
    return {
        "username": username,
        "public_repos": 7,
        "followers": 1,
        "following": 7,
        "total_stars": 0,
        "total_forks": 0,
        "contrib_value": "30+",
        "contrib_label": "RECENT ACTIVITY",
        "contrib_num": 30,
        "weekly": [2, 4, 1, 5, 3, 6, 4, 7, 5, 8, 6, 9],
        "weekly_label": "12-WEEK ACTIVITY PULSE",
        "current_streak": None,
        "longest_streak": None,
        "top_langs": [
            ("Python", 42.5),
            ("Java", 31.0),
            ("JavaScript", 13.5),
            ("HTML", 8.0),
            ("CSS", 5.0),
        ],
        "lang_count": 5,
        "events": [
            ("PUSH", f"Deployed animated cyber profile in {username}/{username}", "LIVE", "#00E5FF"),
            ("BUILD", f"Enhanced AI analytics in {username}/customer-intelligence-ai", "FEATURED", "#34D399"),
            ("COLLAB", "Integrated AI civic pipeline in RAGHAVENDRA-11/civiclens-gemma4", "FEATURED", "#A855F7"),
            ("SYNC", "Run Update Live GitHub Dashboard workflow for real-time sync", "READY", "#60A5FA"),
        ],
        "created_year": "2024",
        "updated_utc": "Awaiting live GitHub Action sync",
        "active_repos": [
            {"name": "Java-Practice", "description": "Java programs and practice", "language": "Java", "stars": 0, "forks": 0, "updated": "RECENT"},
            {"name": "customer-intelligence-ai", "description": "Customer analytics & ML modeling platform", "language": "Python", "stars": 0, "forks": 0, "updated": "RECENT"},
            {"name": "seed-it-solutions", "description": "Problem solving solutions & algorithmic tracks", "language": "Java", "stars": 0, "forks": 0, "updated": "RECENT"},
            {"name": "PROJECT-SUBZERO", "description": "Active JavaScript codebase", "language": "JavaScript", "stars": 0, "forks": 0, "updated": "RECENT"},
        ],
        "latest_repo": f"{username}/Java-Practice",
        "latest_when": "SYNC ON ACTIONS",
        "rhythm": "ACTIVE BUILDER",
    }


def render_donut_svg(top_langs, cx, cy, r):
    """Build animated SVG donut chart arcs + rotating outer reticle."""
    circumference = 2 * math.pi * r
    offset = 0.0
    palette = ["#00E5FF", "#3B82F6", "#A855F7", "#EC4899", "#34D399"]
    arcs = []
    for idx, (lang, pct) in enumerate(top_langs):
        color = LANG_COLORS.get(lang, palette[idx % len(palette)])
        seg_len = max(2.0, (pct / 100.0) * circumference)
        gap = min(2.0, seg_len * 0.12)
        visible = max(1.0, seg_len - gap)
        delay = idx * 0.18
        arcs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="14" '
            f'stroke-dasharray="{visible:.2f} {circumference:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})">'
            f'<animate attributeName="stroke-opacity" values="0.72;1;0.72" dur="3.4s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            f'</circle>'
        )
        offset += seg_len
    return "\n    ".join(arcs)


def render_dashboard_svg(d):
    palette = ["#00E5FF", "#3B82F6", "#A855F7", "#EC4899", "#34D399"]

    # Horizontal animated language bars (left column)
    lang_rows = ""
    ly = 0
    for idx, (lang, pct) in enumerate(d["top_langs"]):
        color = LANG_COLORS.get(lang, palette[idx % len(palette)])
        bar_w = max(8, (pct / 100.0) * 320.0)
        dur = 4.8 + idx * 0.35
        lang_rows += (
            f'<g transform="translate(0, {ly})">'
            f'<circle cx="5" cy="7" r="4" fill="{color}"/>'
            f'<text x="16" y="11" class="mono" font-size="11.5" font-weight="600" fill="#E2E8F0">{escape(lang)}</text>'
            f'<text x="320" y="11" text-anchor="end" class="mono" font-size="11" font-weight="700" fill="{color}">{pct}%</text>'
            f'<rect x="0" y="18" width="320" height="7" rx="3.5" fill="#162038"/>'
            f'<rect x="0" y="18" width="{bar_w:.1f}" height="7" rx="3.5" fill="{color}">'
            f'<animate attributeName="width" values="{max(4, bar_w*0.90):.1f};{bar_w:.1f};{max(4, bar_w*0.95):.1f};{bar_w:.1f}" keyTimes="0;0.35;0.7;1" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f'</rect>'
            f'</g>\n'
        )
        ly += 33

    # Donut chart (center column)
    donut_cx, donut_cy, donut_r = 532, 272, 54
    donut_arcs = render_donut_svg(d["top_langs"], donut_cx, donut_cy, donut_r)

    # 12-week velocity bars (right column)
    weekly = d["weekly"] if d["weekly"] else [0] * 12
    while len(weekly) < 12:
        weekly.insert(0, 0)
    weekly = weekly[-12:]
    max_w = max(weekly) or 1
    spark_bars = ""
    bx = 0
    for idx, val in enumerate(weekly):
        h = max(8.0, (val / max_w) * 108.0) if val > 0 else 6.0
        by = 122.0 - h
        grad_id = "barActive" if val >= max_w * 0.65 and val > 0 else "barMid"
        if val == 0:
            fill_attr = "#1E293B"
        else:
            fill_attr = f"url(#{grad_id})"
        delay = idx * 0.14
        spark_bars += (
            f'<rect x="{bx}" y="{by:.1f}" width="21" height="{h:.1f}" rx="4" fill="{fill_attr}">'
            f'<animate attributeName="opacity" values="0.65;1;0.65" dur="2.8s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            f'</rect>\n'
        )
        bx += 28

    kpi2_label = "TOTAL STARS" if d["total_stars"] > 0 else "LANGUAGES"
    kpi2_value = d["total_stars"] if d["total_stars"] > 0 else d["lang_count"]
    kpi2_icon = (
        '<polygon points="374,40 376.5,45.5 382,46 377.8,49.8 379,55.5 374,52.4 369,55.5 370.2,49.8 366,46 371.5,45.5" fill="none" stroke="#FBBF24" stroke-width="1.3"/>'
        if d["total_stars"] > 0
        else '<path d="M 368 44 L 364 48 L 368 52 M 380 44 L 384 48 L 380 52 M 375.5 42 L 372.5 54" fill="none" stroke="#FBBF24" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
    )

    kpi5_label = "STREAK" if d["current_streak"] is not None else "SINCE"
    kpi5_value = f"{d['current_streak']}d" if d["current_streak"] is not None else str(d["created_year"])
    kpi5_sub = f"MAX {d['longest_streak']}d" if d["longest_streak"] is not None else "ACTIVE"

    streak_text = (
        f"STREAK: {d['current_streak']}d CUR • {d['longest_streak']}d MAX"
        if d["current_streak"] is not None
        else (f"MEMBER SINCE {d['created_year']} • FORKS: {d['total_forks']}" if d["total_forks"] > 0 else f"MEMBER SINCE {d['created_year']} • @{d['username']}")
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 398" width="1100" height="398" role="img" aria-label="Live GitHub Analytics Dashboard">
  <defs>
    <linearGradient id="dBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#050916"/>
      <stop offset="55%" stop-color="#0B132B"/>
      <stop offset="100%" stop-color="#140B2D"/>
    </linearGradient>
    <linearGradient id="dLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00E5FF"/>
      <stop offset="50%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#EC4899"/>
    </linearGradient>
    <linearGradient id="barActive" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#00E5FF"/>
      <stop offset="100%" stop-color="#3B82F6"/>
    </linearGradient>
    <linearGradient id="barMid" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#A855F7"/>
      <stop offset="100%" stop-color="#3B82F6"/>
    </linearGradient>
    <linearGradient id="kpiSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00E5FF" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <filter id="dGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="dashClip">
      <rect x="2" y="2" width="1096" height="394" rx="18"/>
    </clipPath>
    <pattern id="dCrt" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#000000" fill-opacity="0.2"/>
    </pattern>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes dRace {{ 0% {{ stroke-dashoffset: 2960; }} 100% {{ stroke-dashoffset: 0; }} }}
      @keyframes dSweep {{ 0% {{ transform: translateX(-220px) skewX(-20deg); }} 100% {{ transform: translateX(1320px) skewX(-20deg); }} }}
      @keyframes dGlC {{ 0%, 66%, 72%, 90%, 94%, 100% {{ opacity: 0; transform: translateX(0px); }} 67% {{ opacity: 0.85; transform: translateX(-4px); }} 69% {{ opacity: 0.6; transform: translateX(3px); }} 91% {{ opacity: 0.85; transform: translateX(-5px); }} }}
      @keyframes dGlM {{ 0%, 66%, 72%, 90%, 94%, 100% {{ opacity: 0; transform: translateX(0px); }} 67% {{ opacity: 0.85; transform: translateX(4px); }} 69% {{ opacity: 0.6; transform: translateX(-3px); }} 91% {{ opacity: 0.85; transform: translateX(5px); }} }}
      .dTrace {{ stroke-dasharray: 360 2600; animation: dRace 8.5s linear infinite; }}
      .dSweep {{ animation: dSweep 7.2s ease-in-out infinite; }}
      @keyframes dSpike {{ 0%, 60%, 64%, 84%, 88%, 100% {{ opacity: 0; }} 61% {{ opacity: 0.9; }} 85% {{ opacity: 0.85; }} }}
      .dgC {{ animation: dGlC 4.4s steps(1) infinite; }}
      .dgM {{ animation: dGlM 4.4s steps(1) infinite; }}
      .dSpk {{ animation: dSpike 3.6s steps(1) infinite; }}
    </style>
  </defs>

  <g clip-path="url(#dashClip)">
    <rect x="2" y="2" width="1096" height="394" rx="18" fill="url(#dBg)"/>
    <rect class="dSweep" x="0" y="0" width="170" height="398" fill="url(#kpiSheen)"/>

    <!-- Header -->
    <circle cx="36" cy="33" r="4.5" fill="#10B981">
      <animate attributeName="r" values="4.5;10;4.5" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.6;0;0.6" dur="2.2s" repeatCount="indefinite"/>
    </circle>
    <circle cx="36" cy="33" r="4.2" fill="#10B981" filter="url(#dGlow)"/>
    <text x="52" y="38" class="mono dgC" font-size="13" font-weight="700" fill="#00F0FF" letter-spacing="1.5">LIVE GITHUB TELEMETRY // @{escape(d["username"])}</text>
    <text x="52" y="38" class="mono dgM" font-size="13" font-weight="700" fill="#FF2AA8" letter-spacing="1.5">LIVE GITHUB TELEMETRY // @{escape(d["username"])}</text>
    <text x="52" y="38" class="mono" font-size="13" font-weight="700" fill="#00E5FF" letter-spacing="1.5">LIVE GITHUB TELEMETRY // @{escape(d["username"])}</text>
    <text x="1066" y="38" text-anchor="end" class="mono" font-size="11" fill="#64748B">SYNCED: {escape(d["updated_utc"])}</text>
    <line x1="32" y1="54" x2="1068" y2="54" stroke="#1E3A5F" stroke-width="1"/>

    <!-- 5 Dynamic KPI Stat Cards (incl. GitHub Streak column) -->
    <g transform="translate(32, 70)">
      <rect x="0" y="0" width="194" height="88" rx="12" fill="#0B142C" stroke="#00E5FF" stroke-opacity="0.38" stroke-width="1.2"/>
      <rect x="0" y="0" width="194" height="3" rx="1.5" fill="#00E5FF"/>
      <text x="16" y="27" class="mono" font-size="10" font-weight="700" fill="#64748B" letter-spacing="0.9">PUBLIC REPOS</text>
      <text x="16" y="67" class="sans" font-size="33" font-weight="900" fill="#00E5FF">{d["public_repos"]}</text>
      <circle cx="164" cy="48" r="13" fill="#00E5FF" fill-opacity="0.12" stroke="#00E5FF" stroke-opacity="0.4" stroke-width="1"/>
      <path d="M 158 45 L 164 41 L 170 45 L 170 52 L 164 56 L 158 52 Z" fill="none" stroke="#00E5FF" stroke-width="1.4"/>

      <rect x="210" y="0" width="194" height="88" rx="12" fill="#0B142C" stroke="#FBBF24" stroke-opacity="0.38" stroke-width="1.2"/>
      <rect x="210" y="0" width="194" height="3" rx="1.5" fill="#FBBF24"/>
      <text x="226" y="27" class="mono" font-size="10" font-weight="700" fill="#64748B" letter-spacing="0.9">{kpi2_label}</text>
      <text x="226" y="67" class="sans" font-size="33" font-weight="900" fill="#FBBF24">{kpi2_value}</text>
      <circle cx="374" cy="48" r="13" fill="#FBBF24" fill-opacity="0.12" stroke="#FBBF24" stroke-opacity="0.4" stroke-width="1"/>
      {kpi2_icon}

      <rect x="420" y="0" width="194" height="88" rx="12" fill="#0B142C" stroke="#A855F7" stroke-opacity="0.38" stroke-width="1.2"/>
      <rect x="420" y="0" width="194" height="3" rx="1.5" fill="#A855F7"/>
      <text x="436" y="27" class="mono" font-size="10" font-weight="700" fill="#64748B" letter-spacing="0.9">FOLLOWERS</text>
      <text x="436" y="67" class="sans" font-size="33" font-weight="900" fill="#C084FC">{d["followers"]}</text>
      <circle cx="584" cy="48" r="13" fill="#A855F7" fill-opacity="0.12" stroke="#A855F7" stroke-opacity="0.4" stroke-width="1"/>
      <circle cx="584" cy="44" r="3.4" fill="none" stroke="#C084FC" stroke-width="1.4"/>
      <path d="M 577 55 C 577 50 591 50 591 55" fill="none" stroke="#C084FC" stroke-width="1.4" stroke-linecap="round"/>

      <rect x="630" y="0" width="194" height="88" rx="12" fill="#0B142C" stroke="#34D399" stroke-opacity="0.38" stroke-width="1.2"/>
      <rect x="630" y="0" width="194" height="3" rx="1.5" fill="#34D399"/>
      <text x="646" y="27" class="mono" font-size="9.6" font-weight="700" fill="#64748B" letter-spacing="0.7">{escape(d["contrib_label"])}</text>
      <text x="646" y="67" class="sans" font-size="33" font-weight="900" fill="#34D399">{escape(d["contrib_value"])}</text>
      <circle cx="794" cy="48" r="13" fill="#34D399" fill-opacity="0.12" stroke="#34D399" stroke-opacity="0.4" stroke-width="1"/>
      <path d="M 787 52 L 792 46 L 796 50 L 801 43" fill="none" stroke="#34D399" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>

      <rect x="840" y="0" width="196" height="88" rx="12" fill="#0B142C" stroke="#EC4899" stroke-opacity="0.42" stroke-width="1.2"/>
      <rect x="840" y="0" width="196" height="3" rx="1.5" fill="#EC4899"/>
      <text x="856" y="27" class="mono" font-size="10" font-weight="700" fill="#64748B" letter-spacing="0.9">{kpi5_label}</text>
      <text x="856" y="67" class="sans" font-size="33" font-weight="900" fill="#F472B6">{escape(kpi5_value)}</text>
      <text x="1020" y="27" text-anchor="end" class="mono" font-size="9" font-weight="700" fill="#F472B6">{escape(kpi5_sub)}</text>
      <circle cx="1006" cy="54" r="13" fill="#EC4899" fill-opacity="0.12" stroke="#EC4899" stroke-opacity="0.42" stroke-width="1"/>
      <path d="M 1006 44 C 1008 48 1012 50 1011 56 C 1010.2 59.5 1007.8 61 1006 61 C 1003.2 61 1001 58.6 1001 55.5 C 1001 52.5 1003.2 50.5 1004.5 48 C 1005 49.5 1005.5 50 1006 44 Z" fill="none" stroke="#F472B6" stroke-width="1.4" stroke-linejoin="round"/>
    </g>

    <!-- Bottom Analytics Grid -->
    <!-- Column 1: Language Breakdown Bars -->
    <text x="36" y="188" class="mono" font-size="10.5" font-weight="700" fill="#94A3B8" letter-spacing="1.2">TOP LANGUAGES</text>
    <g transform="translate(36, 202)">
      {lang_rows}
    </g>

    <line x1="388" y1="184" x2="388" y2="356" stroke="#1E293B" stroke-width="1" stroke-dasharray="4 6"/>

    <!-- Column 2: Animated Donut Chart -->
    <text x="532" y="188" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="#94A3B8" letter-spacing="1.2">CODE MIX RADAR</text>
    <g>
      <circle cx="{donut_cx}" cy="{donut_cy}" r="74" fill="none" stroke="#00E5FF" stroke-opacity="0.35" stroke-width="1.2" stroke-dasharray="6 8">
        <animateTransform attributeName="transform" type="rotate" from="0 {donut_cx} {donut_cy}" to="360 {donut_cx} {donut_cy}" dur="22s" repeatCount="indefinite"/>
      </circle>
      <circle cx="{donut_cx}" cy="{donut_cy}" r="{donut_r}" fill="none" stroke="#162038" stroke-width="14"/>
      {donut_arcs}
      <text x="{donut_cx}" y="{donut_cy + 2}" text-anchor="middle" class="sans" font-size="24" font-weight="900" fill="#F8FAFC">{d["lang_count"]}</text>
      <text x="{donut_cx}" y="{donut_cy + 19}" text-anchor="middle" class="mono" font-size="9" font-weight="700" fill="#00E5FF" letter-spacing="1">LANGS</text>
    </g>

    <line x1="678" y1="184" x2="678" y2="356" stroke="#1E293B" stroke-width="1" stroke-dasharray="4 6"/>

    <!-- Column 3: 12-Week Velocity Sparkline -->
    <text x="716" y="188" class="mono" font-size="10.5" font-weight="700" fill="#94A3B8" letter-spacing="1.2">{escape(d["weekly_label"])}</text>
    <g transform="translate(716, 206)">
      <line x1="0" y1="122" x2="338" y2="122" stroke="#1E3A5F" stroke-width="1"/>
      <line x1="0" y1="68" x2="338" y2="68" stroke="#1E293B" stroke-width="0.7" stroke-dasharray="3 5"/>
      <line x1="0" y1="14" x2="338" y2="14" stroke="#1E293B" stroke-width="0.7" stroke-dasharray="3 5"/>
      {spark_bars}
      <text x="0" y="140" class="mono" font-size="9.5" fill="#64748B">12W AGO</text>
      <text x="332" y="140" text-anchor="end" class="mono" font-size="9.5" fill="#00E5FF">THIS WEEK</text>
    </g>

    <!-- Bottom Status Strip -->
    <line x1="32" y1="366" x2="1068" y2="366" stroke="#1E293B" stroke-width="0.8"/>
    <text x="36" y="384" class="mono" font-size="10" font-weight="600" fill="#64748B" letter-spacing="1">{escape(streak_text)}</text>
    <text x="1064" y="384" text-anchor="end" class="mono" font-size="10" font-weight="700" fill="#00E5FF" letter-spacing="1">AUTO-REFRESHED EVERY 6H VIA GITHUB ACTIONS</text>
    <path class="dSpk" d="M 32 168 L 280 168 L 292 152 L 304 184 L 316 168 L 760 168 L 774 150 L 788 186 L 802 168 L 1068 168" fill="none" stroke="#34D399" stroke-width="2" filter="url(#dGlow)"/>
    <rect class="dSpk" x="34" y="70" width="6" height="88" fill="#00F0FF" opacity="0.5"/>
    <rect class="dSpk" x="562" y="70" width="6" height="88" fill="#FF2AA8" opacity="0.45"/>
    <rect class="dgC" x="24" y="168" width="1052" height="2" fill="#00F0FF" fill-opacity="0.38"/>
    <rect class="dgM" x="24" y="318" width="1052" height="2" fill="#FF2AA8" fill-opacity="0.38"/>
    <rect x="2" y="2" width="1096" height="394" fill="url(#dCrt)" opacity="0.22"/>
  </g>

  <rect x="2" y="2" width="1096" height="394" rx="18" fill="none" stroke="#1E3A5F" stroke-width="1.5"/>
  <rect class="dTrace" x="2" y="2" width="1096" height="394" rx="18" fill="none" stroke="url(#dLine)" stroke-width="2.2" filter="url(#dGlow)"/>
</svg>
"""


def render_activity_svg(d):
    rows = ""
    y = 86
    for idx, (tag, msg, dt, color) in enumerate(d["events"][:5]):
        short_msg = (msg[:74] + "...") if len(msg) > 77 else msg
        delay = idx * 0.25
        rows += (
            f'<g>'
            f'<animate attributeName="opacity" values="0.78;1;0.78" dur="3.6s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            f'<rect x="32" y="{y - 16}" width="74" height="23" rx="6" fill="{color}" fill-opacity="0.16" stroke="{color}" stroke-width="1"/>'
            f'<circle cx="44" cy="{y - 4.5}" r="2.6" fill="{color}"/>'
            f'<text x="73" y="{y - 0.5}" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{color}">{escape(tag)}</text>'
            f'<text x="122" y="{y}" class="sans" font-size="13.5" font-weight="500" fill="#E2E8F0">{escape(short_msg)}</text>'
            f'<text x="1066" y="{y}" text-anchor="end" class="mono" font-size="11.5" fill="#94A3B8">{escape(dt)}</text>'
            f'<line x1="32" y1="{y + 15}" x2="1068" y2="{y + 15}" stroke="#1E293B" stroke-width="0.8"/>'
            f'</g>\n'
        )
        y += 40

    height = max(230, y + 18)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 {height}" width="1100" height="{height}" role="img" aria-label="Live GitHub Activity Feed">
  <defs>
    <linearGradient id="aBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#050916"/>
      <stop offset="100%" stop-color="#10172F"/>
    </linearGradient>
    <linearGradient id="aLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00E5FF"/>
      <stop offset="50%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#A855F7"/>
    </linearGradient>
    <linearGradient id="scanRow" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#00E5FF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00E5FF" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#00E5FF" stop-opacity="0"/>
    </linearGradient>
    <filter id="aGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="actClip">
      <rect x="2" y="2" width="1096" height="{height - 4}" rx="18"/>
    </clipPath>
    <pattern id="aCrt" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#000000" fill-opacity="0.2"/>
    </pattern>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes aRace {{ 0% {{ stroke-dashoffset: 2700; }} 100% {{ stroke-dashoffset: 0; }} }}
      @keyframes aGlC {{ 0%, 70%, 76%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 71% {{ opacity: 0.85; transform: translateX(-4px); }} 93% {{ opacity: 0.8; transform: translateX(4px); }} }}
      @keyframes aGlM {{ 0%, 70%, 76%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 71% {{ opacity: 0.85; transform: translateX(4px); }} 93% {{ opacity: 0.8; transform: translateX(-4px); }} }}
      .aTrace {{ stroke-dasharray: 320 2380; animation: aRace 8s linear infinite; }}
      @keyframes aTear {{ 0%, 58%, 63%, 84%, 88%, 100% {{ opacity: 0; transform: translateX(0px); }} 59% {{ opacity: 0.85; transform: translateX(-18px); }} 61% {{ opacity: 0.6; transform: translateX(14px); }} 85% {{ opacity: 0.8; transform: translateX(20px); }} }}
      .agC {{ animation: aGlC 4.2s steps(1) infinite; }}
      .agM {{ animation: aGlM 4.2s steps(1) infinite; }}
      .aTr {{ animation: aTear 3.4s steps(1) infinite; }}
    </style>
  </defs>

  <g clip-path="url(#actClip)">
    <rect x="2" y="2" width="1096" height="{height - 4}" rx="18" fill="url(#aBg)"/>

    <!-- Vertical Ambient Scan Bar -->
    <rect x="0" y="52" width="1100" height="36" fill="url(#scanRow)">
      <animate attributeName="y" values="52;{height - 10};52" dur="7s" repeatCount="indefinite"/>
    </rect>

    <circle cx="36" cy="33" r="4.5" fill="#00E5FF">
      <animate attributeName="r" values="4.5;10;4.5" dur="2s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.65;0;0.65" dur="2s" repeatCount="indefinite"/>
    </circle>
    <circle cx="36" cy="33" r="4.2" fill="#00E5FF" filter="url(#aGlow)"/>
    <text x="52" y="38" class="mono agC" font-size="13" font-weight="700" fill="#00F0FF" letter-spacing="1.5">RECENT ACTIVITY STREAM</text>
    <text x="52" y="38" class="mono agM" font-size="13" font-weight="700" fill="#FF2AA8" letter-spacing="1.5">RECENT ACTIVITY STREAM</text>
    <text x="52" y="38" class="mono" font-size="13" font-weight="700" fill="#00E5FF" letter-spacing="1.5">RECENT ACTIVITY STREAM</text>
    <text x="1066" y="38" text-anchor="end" class="mono" font-size="11" fill="#64748B">LIVE SYNCED VIA GITHUB ACTIONS</text>
    <line x1="32" y1="54" x2="1068" y2="54" stroke="#1E3A5F" stroke-width="1"/>
    {rows}
    <rect class="aTr" x="40" y="96" width="1020" height="3" fill="#FFFFFF" fill-opacity="0.32"/>
    <rect class="aTr" x="80" y="156" width="940" height="2.5" fill="#FF2AA8" fill-opacity="0.35"/>
    <rect class="agC" x="20" y="102" width="1060" height="2" fill="#00F0FF" fill-opacity="0.32"/>
    <rect class="agM" x="20" y="178" width="1060" height="2" fill="#FF2AA8" fill-opacity="0.35"/>
    <rect x="2" y="2" width="1096" height="{height - 4}" fill="url(#aCrt)" opacity="0.22"/>
  </g>

  <rect x="2" y="2" width="1096" height="{height - 4}" rx="18" fill="none" stroke="#1E3A5F" stroke-width="1.5"/>
  <rect class="aTrace" x="2" y="2" width="1096" height="{height - 4}" rx="18" fill="none" stroke="url(#aLine)" stroke-width="2" filter="url(#aGlow)"/>
</svg>
"""


def render_achievements_svg(d):
    repo_pct = min(100, int((d["public_repos"] / 15.0) * 100))
    pulse_pct = min(100, int((d["contrib_num"] / 100.0) * 100)) if d["contrib_num"] > 0 else 45
    top_lang = d["top_langs"][0][0] if d["top_langs"] else "Python"

    cards = [
        (
            "CODE ARCHITECT",
            f"{d['public_repos']} Public Repos",
            f"Top language: {top_lang}",
            "#00E5FF",
            max(35, repo_pct),
            '<path d="M 18 22 L 13 27 L 18 32 M 26 22 L 31 27 L 26 32 M 23 20 L 21 34" fill="none" stroke="#00E5FF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
        (
            "DATA SCIENCE INTERN",
            "BICS Global",
            "Applied ML & analytics delivery",
            "#34D399",
            100,
            '<path d="M 19 19 L 25 19 M 20 19 L 20 25 L 15 33 L 29 33 L 24 25 L 24 19" fill="none" stroke="#34D399" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
        (
            "HACKATHON BUILDER",
            "Hacktoberfest",
            "Community & team contributor",
            "#C084FC",
            100,
            '<polygon points="22,18 24.4,23.5 30,24.2 25.8,28 27,33.5 22,30.5 17,33.5 18.2,28 14,24.2 19.6,23.5" fill="none" stroke="#C084FC" stroke-width="1.6" stroke-linejoin="round"/>',
        ),
        (
            "OPEN SOURCE PULSE",
            f"{d['contrib_value']} Active",
            f"{d['followers']} follower(s) • {d['total_stars']} star(s)" if d["total_stars"] > 0 else f"{d['followers']} follower(s) • {d['lang_count']} languages",
            "#FBBF24",
            max(30, pulse_pct),
            '<path d="M 14 28 L 18 28 L 20.5 21 L 23.5 33 L 26 26 L 30 26" fill="none" stroke="#FBBF24" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
    ]

    blocks = ""
    x = 32
    for idx, (title, stat, sub, color, pct, icon_svg) in enumerate(cards):
        bar_w = (pct / 100.0) * 208.0
        delay = idx * 0.55
        blocks += (
            f'<g transform="translate({x}, 68)">'
            f'<rect x="0" y="0" width="244" height="122" rx="14" fill="#0B132A" stroke="{color}" stroke-opacity="0.45" stroke-width="1.2"/>'
            f'<rect x="0" y="0" width="244" height="3" rx="1.5" fill="{color}"/>'
            f'<circle cx="22" cy="27" r="13" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-opacity="0.4" stroke-width="1"/>'
            f'{icon_svg}'
            f'<text x="44" y="31" class="mono" font-size="10.2" font-weight="700" fill="{color}" letter-spacing="0.8">{escape(title)}</text>'
            f'<text x="18" y="66" class="sans" font-size="19" font-weight="900" fill="#F8FAFC">{escape(stat)}</text>'
            f'<text x="18" y="86" class="sans" font-size="11.5" fill="#94A3B8">{escape(sub)}</text>'
            f'<rect x="18" y="102" width="208" height="5" rx="2.5" fill="#1E293B"/>'
            f'<rect x="18" y="102" width="{bar_w:.1f}" height="5" rx="2.5" fill="{color}">'
            f'<animate attributeName="opacity" values="0.65;1;0.65" dur="2.8s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            f'</rect>'
            f'</g>\n'
        )
        x += 264

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 218" width="1100" height="218" role="img" aria-label="Developer Achievements and Milestones">
  <defs>
    <linearGradient id="acBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#050916"/>
      <stop offset="100%" stop-color="#140B2D"/>
    </linearGradient>
    <linearGradient id="acBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00E5FF"/>
      <stop offset="50%" stop-color="#A855F7"/>
      <stop offset="100%" stop-color="#FBBF24"/>
    </linearGradient>
    <linearGradient id="acSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#C084FC" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <filter id="acGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="acClip">
      <rect x="2" y="2" width="1096" height="214" rx="18"/>
    </clipPath>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes acRace {{ 0% {{ stroke-dashoffset: 2600; }} 100% {{ stroke-dashoffset: 0; }} }}
      @keyframes acSweep {{ 0% {{ transform: translateX(-220px) skewX(-20deg); }} 100% {{ transform: translateX(1320px) skewX(-20deg); }} }}
      @keyframes acGlC {{ 0%, 68%, 74%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 69% {{ opacity: 0.85; transform: translateX(-4px); }} 93% {{ opacity: 0.85; transform: translateX(4px); }} }}
      @keyframes acGlM {{ 0%, 68%, 74%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 69% {{ opacity: 0.85; transform: translateX(4px); }} 93% {{ opacity: 0.85; transform: translateX(-4px); }} }}
      .acTrace {{ stroke-dasharray: 300 2300; animation: acRace 8.2s linear infinite; }}
      .acSweep {{ animation: acSweep 7.6s ease-in-out infinite; }}
      @keyframes acPrism {{ 0%, 60%, 66%, 84%, 89%, 100% {{ opacity: 0; transform: translateX(0px); }} 61% {{ opacity: 0.85; transform: translateX(-6px); }} 63% {{ opacity: 0.7; transform: translateX(5px); }} 85% {{ opacity: 0.9; transform: translateX(-7px); }} }}
      @keyframes acHolo {{ 0%, 70%, 73%, 88%, 91%, 100% {{ opacity: 1; }} 71% {{ opacity: 0.45; }} 89% {{ opacity: 0.6; }} }}
      .acgC {{ animation: acGlC 4.4s steps(1) infinite; }}
      .acgM {{ animation: acGlM 4.4s steps(1) infinite; }}
      .acPr {{ animation: acPrism 3.6s steps(1) infinite; }}
      .acFlk1 {{ animation: acHolo 3.8s steps(1) infinite; }}
      .acFlk2 {{ animation: acHolo 4.3s steps(1) -1.4s infinite; }}
    </style>
  </defs>

  <g clip-path="url(#acClip)">
    <rect x="2" y="2" width="1096" height="214" rx="18" fill="url(#acBg)"/>
    <rect class="acSweep" x="0" y="0" width="160" height="218" fill="url(#acSheen)"/>

    <text x="34" y="38" class="mono acgC" font-size="13" font-weight="700" fill="#00F0FF" letter-spacing="1.5">ACHIEVEMENT SYSTEM // MILESTONES</text>
    <text x="34" y="38" class="mono acgM" font-size="13" font-weight="700" fill="#FF2AA8" letter-spacing="1.5">ACHIEVEMENT SYSTEM // MILESTONES</text>
    <text x="34" y="38" class="mono acPr" font-size="13" font-weight="700" fill="#FBBF24" letter-spacing="1.5">ACHIEVEMENT SYSTEM // MILESTONES</text>
    <text x="34" y="38" class="mono" font-size="13" font-weight="700" fill="#C084FC" letter-spacing="1.5">ACHIEVEMENT SYSTEM // MILESTONES</text>
    <text x="1066" y="38" text-anchor="end" class="mono" font-size="11" fill="#64748B">CLICK TO VIEW GITHUB ACHIEVEMENTS →</text>
    <line x1="32" y1="52" x2="1068" y2="52" stroke="#2D1B54" stroke-width="1"/>
    <rect x="0" y="0" width="1100" height="218" fill="none"/>
    {blocks}
    <rect x="2" y="2" width="1096" height="214" fill="url(#acCrt)" opacity="0.22"/>
  </g>

  <rect x="2" y="2" width="1096" height="214" rx="18" fill="none" stroke="#4C1D95" stroke-width="1.5"/>
  <rect class="acTrace" x="2" y="2" width="1096" height="214" rx="18" fill="none" stroke="url(#acBorder)" stroke-width="2" filter="url(#acGlow)"/>
</svg>
"""


def wrap_text(text, max_len=64, max_lines=2):
    words = text.split()
    if not words:
        return ["Active codebase — open on GitHub to explore source & updates."]
    lines = []
    cur = ""
    for i, w in enumerate(words):
        candidate = f"{cur} {w}".strip()
        if len(candidate) <= max_len:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            if len(lines) == max_lines - 1:
                rem = " ".join([w] + words[i + 1 :])
                lines.append((rem[: max_len - 3].rstrip() + "...") if len(rem) > max_len else rem)
                return lines
            cur = w
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


def render_repos_svg(d):
    repos = d.get("active_repos", [])[:4]
    cards = ""
    positions = [(32, 70), (562, 70), (32, 194), (562, 194)]
    for idx, repo in enumerate(repos):
        x, y = positions[idx]
        lang = repo.get("language") or "Code"
        color = LANG_COLORS.get(lang, "#00E5FF")
        name = repo.get("name", "repo")
        short_name = (name[:28] + "...") if len(name) > 31 else name
        desc_text = repo.get("description") or "Active codebase — open on GitHub to explore source & updates."
        # Strip leading lightning/emoji that renders inconsistently across headless fonts
        clean_desc = "".join(ch for ch in desc_text if ord(ch) < 0x2600 or ch in "—–•").strip()
        lines = wrap_text(clean_desc, max_len=66, max_lines=2)
        desc_svg = f'<text x="20" y="54" class="sans" font-size="12.5" fill="#CBD5E1">{escape(lines[0])}</text>'
        if len(lines) > 1:
            desc_svg += f'<text x="20" y="72" class="sans" font-size="12.5" fill="#94A3B8">{escape(lines[1])}</text>'
        pill_w = max(62, min(116, len(lang) * 7 + 28))
        pill_x = 486 - pill_w
        delay = idx * 0.35
        stars = int(repo.get("stars", 0))
        forks = int(repo.get("forks", 0))
        meta_left = (
            f'<text x="20" y="99" class="mono" font-size="10.2" fill="#94A3B8">★ {stars}   ⑂ {forks}</text>'
            if (stars > 0 or forks > 0)
            else f'<text x="20" y="99" class="mono" font-size="10.2" font-weight="700" fill="{color}">OPEN REPO →</text>'
        )
        cards += (
            f'<g transform="translate({x}, {y})">'
            f'<rect x="0" y="0" width="506" height="108" rx="14" fill="#0B142C" stroke="{color}" stroke-opacity="0.4" stroke-width="1.2"/>'
            f'<rect x="0" y="0" width="506" height="3" rx="1.5" fill="{color}">'
            f'<animate attributeName="opacity" values="0.6;1;0.6" dur="3.2s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            f'</rect>'
            f'<path d="M 20 20 L 20 34 M 20 20 L 31 20 L 31 34 L 20 34 M 23 25 L 28 25 M 23 29 L 28 29" fill="none" stroke="{color}" stroke-width="1.3" stroke-linecap="round"/>'
            f'<text x="40" y="31" class="sans" font-size="15.5" font-weight="800" fill="#F8FAFC">{escape(short_name)}</text>'
            f'<rect x="{pill_x}" y="15" width="{pill_w}" height="22" rx="11" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-opacity="0.55" stroke-width="1"/>'
            f'<circle cx="{pill_x + 12}" cy="26" r="3" fill="{color}"/>'
            f'<text x="{pill_x + 22}" y="30" class="mono" font-size="10" font-weight="700" fill="{color}">{escape(lang)}</text>'
            f'{desc_svg}'
            f'<line x1="20" y1="84" x2="486" y2="84" stroke="#1E293B" stroke-width="0.8"/>'
            f'{meta_left}'
            f'<text x="486" y="99" text-anchor="end" class="mono" font-size="10.2" fill="#64748B">UPDATED {escape(repo.get("updated", ""))}</text>'
            f'</g>\n'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 324" width="1100" height="324" role="img" aria-label="Auto-Synced Active GitHub Repositories">
  <defs>
    <linearGradient id="rBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#050916"/>
      <stop offset="100%" stop-color="#110D28"/>
    </linearGradient>
    <linearGradient id="rBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00E5FF"/>
      <stop offset="50%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#EC4899"/>
    </linearGradient>
    <linearGradient id="rSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00E5FF" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <filter id="rGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="repClip">
      <rect x="2" y="2" width="1096" height="320" rx="18"/>
    </clipPath>
    <pattern id="rCrt" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#000000" fill-opacity="0.2"/>
    </pattern>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes repRace {{ 0% {{ stroke-dashoffset: 2820; }} 100% {{ stroke-dashoffset: 0; }} }}
      @keyframes repSweep {{ 0% {{ transform: translateX(-220px) skewX(-20deg); }} 100% {{ transform: translateX(1320px) skewX(-20deg); }} }}
      @keyframes rGlC {{ 0%, 66%, 72%, 90%, 94%, 100% {{ opacity: 0; transform: translateX(0px); }} 67% {{ opacity: 0.85; transform: translateX(-4px); }} 91% {{ opacity: 0.85; transform: translateX(4px); }} }}
      @keyframes rGlM {{ 0%, 66%, 72%, 90%, 94%, 100% {{ opacity: 0; transform: translateX(0px); }} 67% {{ opacity: 0.85; transform: translateX(4px); }} 91% {{ opacity: 0.85; transform: translateX(-4px); }} }}
      .rTrace {{ stroke-dasharray: 340 2480; animation: repRace 8.5s linear infinite; }}
      .rSweep {{ animation: repSweep 7.4s ease-in-out infinite; }}
      @keyframes rArc {{ 0%, 58%, 63%, 84%, 88%, 100% {{ opacity: 0; }} 59% {{ opacity: 0.95; }} 61% {{ opacity: 0.4; }} 85% {{ opacity: 0.9; }} }}
      .rgC {{ animation: rGlC 4.2s steps(1) infinite; }}
      .rgM {{ animation: rGlM 4.2s steps(1) infinite; }}
      .rArcG {{ animation: rArc 3.3s steps(1) infinite; }}
    </style>
  </defs>

  <g clip-path="url(#repClip)">
    <rect x="2" y="2" width="1096" height="320" rx="18" fill="url(#rBg)"/>
    <rect class="rSweep" x="0" y="0" width="170" height="324" fill="url(#rSheen)"/>

    <circle cx="36" cy="33" r="4.5" fill="#00E5FF" filter="url(#rGlow)">
      <animate attributeName="opacity" values="1;0.3;1" dur="2s" repeatCount="indefinite"/>
    </circle>
    <text x="52" y="38" class="mono rgC" font-size="13" font-weight="700" fill="#00F0FF" letter-spacing="1.5">ACTIVE REPOSITORIES // AUTO-SYNCED</text>
    <text x="52" y="38" class="mono rgM" font-size="13" font-weight="700" fill="#FF2AA8" letter-spacing="1.5">ACTIVE REPOSITORIES // AUTO-SYNCED</text>
    <text x="52" y="38" class="mono" font-size="13" font-weight="700" fill="#00E5FF" letter-spacing="1.5">ACTIVE REPOSITORIES // AUTO-SYNCED</text>
    <text x="1066" y="38" text-anchor="end" class="mono" font-size="11" fill="#64748B">TOP 4 RECENTLY UPDATED</text>
    <line x1="32" y1="54" x2="1068" y2="54" stroke="#1E3A5F" stroke-width="1"/>
    {cards}
    <path class="rArcG" d="M 32 70 L 54 70 L 42 84 L 64 84 M 1068 194 L 1046 194 L 1058 208 L 1036 208 M 538 178 L 562 178 L 550 194 L 570 194" fill="none" stroke="#00F0FF" stroke-width="2" filter="url(#rGlow)"/>
    <path class="rArcG" d="M 562 70 L 584 70 L 574 86 M 32 302 L 58 302 L 46 288" fill="none" stroke="#F59E0B" stroke-width="2"/>
    <rect x="2" y="2" width="1096" height="320" fill="url(#rCrt)" opacity="0.22"/>
  </g>

  <rect x="2" y="2" width="1096" height="320" rx="18" fill="none" stroke="#1E3A5F" stroke-width="1.5"/>
  <rect class="rTrace" x="2" y="2" width="1096" height="320" rx="18" fill="none" stroke="url(#rBorder)" stroke-width="2.1" filter="url(#rGlow)"/>
</svg>
"""


def fetch_leetcode_data(username):
    query = """
    query($username: String!) {
      matchedUser(username: $username) {
        username
        submitStats: submitStatsGlobal {
          acSubmissionNum { difficulty count submissions }
        }
        userCalendar { streak totalActiveDays }
      }
      allQuestionsCount { difficulty count }
    }
    """
    payload = json.dumps({"query": query, "variables": {"username": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://leetcode.com/graphql",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
            "Referer": f"https://leetcode.com/u/{username}/",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    mu = raw["data"]["matchedUser"]
    if not mu:
        raise ValueError(f"LeetCode user '{username}' not found")
    solved = {"All": 0, "Easy": 0, "Medium": 0, "Hard": 0}
    subs = {"All": 0}
    for row in mu.get("submitStats", {}).get("acSubmissionNum", []):
        diff = row.get("difficulty")
        if diff in solved:
            solved[diff] = int(row.get("count", 0))
        if diff == "All":
            subs["All"] = int(row.get("submissions", 0))
    totals = {"All": 1, "Easy": 1, "Medium": 1, "Hard": 1}
    for row in raw.get("data", {}).get("allQuestionsCount", []):
        diff = row.get("difficulty")
        if diff in totals:
            totals[diff] = max(1, int(row.get("count", 1)))
    cal = mu.get("userCalendar") or {}
    return {
        "username": mu.get("username", username),
        "solved": solved,
        "totals": totals,
        "ac_submissions": subs["All"],
        "streak": int(cal.get("streak", 0)),
        "active_days": int(cal.get("totalActiveDays", 0)),
        "updated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


def render_leetcode_svg(lc):
    cx, cy, r = 128, 134, 52
    circ = 2 * math.pi * r
    total_solved = max(0, lc["solved"]["All"])
    denom = max(1, total_solved)
    easy = lc["solved"]["Easy"]
    med = lc["solved"]["Medium"]
    hard = lc["solved"]["Hard"]

    # Donut ring breakdown of solved problems (emerald / amber / rose)
    segments = [
        (easy, "#10B981"),
        (med, "#F59E0B"),
        (hard, "#F43F5E"),
    ]
    arcs = []
    offset = 0.0
    for idx, (val, col) in enumerate(segments):
        if val <= 0:
            continue
        seg_len = (val / denom) * circ
        vis = max(2.0, seg_len - (2.0 if len([s for s in segments if s[0] > 0]) > 1 else 0.0))
        arcs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="12" '
            f'stroke-dasharray="{vis:.2f} {circ:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})">'
            f'<animate attributeName="stroke-opacity" values="0.78;1;0.78" dur="3.2s" begin="{idx * 0.2:.2f}s" repeatCount="indefinite"/>'
            f'</circle>'
        )
        offset += seg_len
    arcs_svg = "\n      ".join(arcs)

    # Rock-steady difficulty bars
    bar_w_max = 408.0
    def diff_bar(label, count, total, color, y_off, delay):
        pct_of_solved = min(1.0, count / denom)
        bw = max(12.0, pct_of_solved * bar_w_max) if count > 0 else 0.0
        pct_txt = f"{(count / denom) * 100:.0f}%" if total_solved > 0 else "0%"
        return (
            f'<g transform="translate(238, {y_off})">'
            f'<text x="0" y="12" class="mono" font-size="11" font-weight="700" fill="{color}" letter-spacing="1">{label}</text>'
            f'<text x="408" y="12" text-anchor="end" class="mono" font-size="11" font-weight="700" fill="#E2E8F0">{count} <tspan fill="#64748B">/ {total}</tspan>  <tspan fill="{color}">{pct_txt}</tspan></text>'
            f'<rect x="0" y="20" width="408" height="9" rx="4.5" fill="#162038"/>'
            + (
                f'<rect x="0" y="20" width="{bw:.1f}" height="9" rx="4.5" fill="{color}">'
                f'<animate attributeName="opacity" values="0.78;1;0.78" dur="2.9s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
                f'</rect>'
                if bw > 0 else ""
            )
            + f'</g>'
        )

    bars_svg = "\n    ".join([
        diff_bar("EASY", easy, lc["totals"]["Easy"], "#10B981", 80, 0.0),
        diff_bar("MEDIUM", med, lc["totals"]["Medium"], "#F59E0B", 122, 0.25),
        diff_bar("HARD", hard, lc["totals"]["Hard"], "#F43F5E", 164, 0.5),
    ])

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 220" width="1100" height="220" role="img" aria-label="Live LeetCode Telemetry">
  <defs>
    <linearGradient id="lcBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#050916"/>
      <stop offset="60%" stop-color="#111022"/>
      <stop offset="100%" stop-color="#1B1224"/>
    </linearGradient>
    <linearGradient id="lcBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#F59E0B"/>
      <stop offset="50%" stop-color="#00E5FF"/>
      <stop offset="100%" stop-color="#EC4899"/>
    </linearGradient>
    <linearGradient id="lcSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#F59E0B" stop-opacity="0"/>
      <stop offset="50%" stop-color="#F59E0B" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#00E5FF" stop-opacity="0"/>
    </linearGradient>
    <pattern id="lcCrt" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#000000" fill-opacity="0.18"/>
    </pattern>
    <filter id="lcGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="lcClip">
      <rect x="2" y="2" width="1096" height="216" rx="18"/>
    </clipPath>
    <style>
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes lcRace {{ 0% {{ stroke-dashoffset: 2620; }} 100% {{ stroke-dashoffset: 0; }} }}
      @keyframes lcSweep {{ 0% {{ transform: translateX(-220px) skewX(-20deg); }} 100% {{ transform: translateX(1320px) skewX(-20deg); }} }}
      @keyframes lcGlC {{ 0%, 68%, 74%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 69% {{ opacity: 0.8; transform: translateX(-4px); }} 93% {{ opacity: 0.8; transform: translateX(4px); }} }}
      @keyframes lcGlA {{ 0%, 68%, 74%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 69% {{ opacity: 0.85; transform: translateX(4px); }} 93% {{ opacity: 0.85; transform: translateX(-4px); }} }}
      @keyframes lcTick {{ 0%, 62%, 66%, 86%, 90%, 100% {{ opacity: 0; }} 63% {{ opacity: 0.9; }} 87% {{ opacity: 0.85; }} }}
      .lcTrace {{ stroke-dasharray: 310 2310; animation: lcRace 8s linear infinite; }}
      .lcSweep {{ animation: lcSweep 7.6s ease-in-out infinite; }}
      .lcgC {{ animation: lcGlC 4.5s steps(1) infinite; }}
      .lcgA {{ animation: lcGlA 4.5s steps(1) infinite; }}
      .lcTk {{ animation: lcTick 3.8s steps(1) infinite; }}
    </style>
  </defs>

  <g clip-path="url(#lcClip)">
    <rect x="2" y="2" width="1096" height="216" rx="18" fill="url(#lcBg)"/>
    <rect class="lcSweep" x="0" y="0" width="160" height="220" fill="url(#lcSheen)"/>

    <!-- Header -->
    <circle cx="36" cy="33" r="4.5" fill="#F59E0B">
      <animate attributeName="r" values="4.5;10;4.5" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.65;0;0.65" dur="2.2s" repeatCount="indefinite"/>
    </circle>
    <circle cx="36" cy="33" r="4.2" fill="#F59E0B" filter="url(#lcGlow)"/>
    <text x="52" y="38" class="mono lcgC" font-size="13" font-weight="700" fill="#00F0FF" letter-spacing="1.5">LEETCODE TELEMETRY // @{escape(lc["username"])}</text>
    <text x="52" y="38" class="mono lcgA" font-size="13" font-weight="700" fill="#F59E0B" letter-spacing="1.5">LEETCODE TELEMETRY // @{escape(lc["username"])}</text>
    <text x="52" y="38" class="mono" font-size="13" font-weight="700" fill="#FBBF24" letter-spacing="1.5">LEETCODE TELEMETRY // @{escape(lc["username"])}</text>
    <text x="1066" y="38" text-anchor="end" class="mono" font-size="10.5" fill="#64748B">DSA &amp; PROBLEM SOLVING • SYNCED {escape(lc["updated_utc"])}</text>
    <line x1="32" y1="54" x2="1068" y2="54" stroke="#3B2B1E" stroke-width="1"/>

    <!-- Left Radial Progress Ring -->
    <g>
      <circle cx="{cx}" cy="{cy}" r="68" fill="none" stroke="#F59E0B" stroke-opacity="0.32" stroke-width="1.2" stroke-dasharray="5 7">
        <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="24s" repeatCount="indefinite"/>
      </circle>
      <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#162038" stroke-width="12"/>
      {arcs_svg}
      <text x="{cx}" y="{cy + 4}" text-anchor="middle" class="sans" font-size="30" font-weight="900" fill="#F8FAFC">{total_solved}</text>
      <text x="{cx}" y="{cy + 21}" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="#FBBF24" letter-spacing="1">SOLVED</text>
    </g>

    <!-- Center Difficulty Bars (Calm & Crisp) -->
    {bars_svg}

    <line x1="680" y1="74" x2="680" y2="196" stroke="#1E293B" stroke-width="1" stroke-dasharray="4 6"/>

    <!-- Right Compact Metric Tiles -->
    <g transform="translate(708, 78)">
      <rect x="0" y="0" width="170" height="54" rx="11" fill="#0B132A" stroke="#10B981" stroke-opacity="0.4" stroke-width="1.1"/>
      <rect x="0" y="0" width="170" height="2.8" rx="1.4" fill="#10B981"/>
      <text x="14" y="21" class="mono" font-size="9.5" font-weight="700" fill="#64748B" letter-spacing="0.8">MAX STREAK</text>
      <text x="14" y="44" class="sans" font-size="22" font-weight="900" fill="#34D399">{lc["streak"]}d</text>

      <rect x="184" y="0" width="174" height="54" rx="11" fill="#0B132A" stroke="#F59E0B" stroke-opacity="0.4" stroke-width="1.1"/>
      <rect x="184" y="0" width="174" height="2.8" rx="1.4" fill="#F59E0B"/>
      <text x="198" y="21" class="mono" font-size="9.5" font-weight="700" fill="#64748B" letter-spacing="0.8">ACTIVE DAYS</text>
      <text x="198" y="44" class="sans" font-size="22" font-weight="900" fill="#FBBF24">{lc["active_days"]}</text>

      <rect x="0" y="66" width="358" height="52" rx="11" fill="#0B132A" stroke="#00E5FF" stroke-opacity="0.38" stroke-width="1.1"/>
      <rect x="0" y="66" width="358" height="2.8" rx="1.4" fill="url(#lcBorder)"/>
      <text x="16" y="88" class="mono" font-size="9.5" font-weight="700" fill="#64748B" letter-spacing="0.9">ACCEPTED SUBMISSIONS</text>
      <text x="342" y="101" text-anchor="end" class="sans" font-size="24" font-weight="900" fill="#00E5FF">{lc["ac_submissions"]}</text>
      <text x="16" y="106" class="mono" font-size="10" fill="#94A3B8">leetcode.com/u/{escape(lc["username"])}</text>
    </g>

    <!-- Gold-Edge Subtle Glitch Accent Ticks (zero text jitter) -->
    <rect class="lcTk" x="18" y="76" width="5" height="32" fill="#F59E0B"/>
    <rect class="lcTk" x="1077" y="128" width="5" height="36" fill="#00F0FF"/>
    <rect class="lcTk" x="238" y="198" width="120" height="2" fill="#F59E0B" opacity="0.65"/>
    <rect x="2" y="2" width="1096" height="216" fill="url(#lcCrt)" opacity="0.22"/>
  </g>

  <rect x="2" y="2" width="1096" height="216" rx="18" fill="none" stroke="#3B2B1E" stroke-width="1.5"/>
  <rect class="lcTrace" x="2" y="2" width="1096" height="216" rx="18" fill="none" stroke="url(#lcBorder)" stroke-width="2.1" filter="url(#lcGlow)"/>
</svg>
"""


def render_now_coding_svg(d):
    repo = d.get("latest_repo", f"{d['username']}/{d['username']}")
    when = d.get("latest_when", "RECENT")
    rhythm = d.get("rhythm", "ACTIVE BUILDER")
    short_repo = (repo[:36] + "...") if len(repo) > 39 else repo

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 66" width="1100" height="66" role="img" aria-label="Live Coding Status Pulse">
  <defs>
    <linearGradient id="ncBg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#050916"/>
      <stop offset="50%" stop-color="#0C132D"/>
      <stop offset="100%" stop-color="#130B29"/>
    </linearGradient>
    <linearGradient id="ncBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#10B981"/>
      <stop offset="45%" stop-color="#00E5FF"/>
      <stop offset="100%" stop-color="#EC4899"/>
    </linearGradient>
    <pattern id="ncCrt" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="4" height="1" fill="#000000" fill-opacity="0.22"/>
    </pattern>
    <filter id="ncGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="ncClip">
      <rect x="2" y="2" width="1096" height="62" rx="14"/>
    </clipPath>
    <style>
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      @keyframes ncWave {{ from {{ transform: translateX(0px); }} to {{ transform: translateX(-80px); }} }}
      @keyframes ncGlC {{ 0%, 72%, 76%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 73% {{ opacity: 0.85; transform: translateX(-4px); }} 93% {{ opacity: 0.8; transform: translateX(4px); }} }}
      @keyframes ncGlM {{ 0%, 72%, 76%, 92%, 96%, 100% {{ opacity: 0; transform: translateX(0px); }} 73% {{ opacity: 0.85; transform: translateX(4px); }} 93% {{ opacity: 0.8; transform: translateX(-4px); }} }}
      .ncOsc {{ animation: ncWave 2.4s linear infinite; }}
      .ncgC {{ animation: ncGlC 4.2s steps(1) infinite; }}
      .ncgM {{ animation: ncGlM 4.2s steps(1) infinite; }}
    </style>
  </defs>

  <g clip-path="url(#ncClip)">
    <rect x="2" y="2" width="1096" height="62" rx="14" fill="url(#ncBg)"/>

    <!-- Live Pulse Beacon -->
    <circle cx="28" cy="33" r="4.5" fill="#10B981">
      <animate attributeName="r" values="4.5;11;4.5" dur="2s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.7;0;0.7" dur="2s" repeatCount="indefinite"/>
    </circle>
    <circle cx="28" cy="33" r="4.2" fill="#10B981" filter="url(#ncGlow)"/>

    <!-- Status Text (100% real latest GitHub push + IST timestamp) -->
    <text x="46" y="27" class="mono ncgC" font-size="9.5" font-weight="700" fill="#00F0FF" letter-spacing="1.4">LATEST ACTIVITY // LIVE SYNC</text>
    <text x="46" y="27" class="mono ncgM" font-size="9.5" font-weight="700" fill="#FF2AA8" letter-spacing="1.4">LATEST ACTIVITY // LIVE SYNC</text>
    <text x="46" y="27" class="mono" font-size="9.5" font-weight="700" fill="#34D399" letter-spacing="1.4">LATEST ACTIVITY // LIVE SYNC</text>
    <text x="46" y="46" class="mono" font-size="13.5" font-weight="700" fill="#F8FAFC">{escape(short_repo)}  <tspan fill="#64748B" font-size="11.5" font-weight="500">• {escape(when)}</tspan></text>

    <!-- Animated CRT Oscilloscope Strip -->
    <g transform="translate(690, 12)">
      <clipPath id="oscClip"><rect x="0" y="0" width="176" height="42"/></clipPath>
      <rect x="0" y="0" width="176" height="42" rx="8" fill="#071024" stroke="#1E3A5F" stroke-width="1"/>
      <line x1="0" y1="21" x2="176" y2="21" stroke="#1E3A5F" stroke-width="0.7" stroke-dasharray="3 4"/>
      <g clip-path="url(#oscClip)">
        <path class="ncOsc" d="M 0 21 L 12 21 L 18 9 L 25 33 L 32 14 L 38 21 L 80 21 L 92 21 L 98 9 L 105 33 L 112 14 L 118 21 L 160 21 L 172 21 L 178 9 L 185 33 L 192 14 L 198 21 L 240 21 L 252 21 L 258 9 L 265 33 L 272 14 L 278 21" fill="none" stroke="#00F0FF" stroke-width="1.8" filter="url(#ncGlow)"/>
      </g>
    </g>

    <!-- Real Computed Coding Rhythm Pill -->
    <rect x="888" y="16" width="186" height="34" rx="17" fill="#120E2C" stroke="#A855F7" stroke-opacity="0.58" stroke-width="1.2"/>
    <circle cx="908" cy="33" r="3.5" fill="#EC4899" filter="url(#ncGlow)">
      <animate attributeName="opacity" values="1;0.3;1" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <text x="989" y="37" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="#E2E8F0" letter-spacing="1.2">{escape(rhythm)}</text>

    <rect class="ncgC" x="0" y="12" width="1100" height="1.5" fill="#00F0FF" fill-opacity="0.4"/>
    <rect class="ncgM" x="0" y="54" width="1100" height="1.5" fill="#FF2AA8" fill-opacity="0.38"/>
    <rect x="2" y="2" width="1096" height="62" fill="url(#ncCrt)" opacity="0.24"/>
  </g>

  <rect x="2" y="2" width="1096" height="62" rx="14" fill="none" stroke="url(#ncBorder)" stroke-width="1.6"/>
</svg>
"""


def render_streak_sticker_svg(d):
    has_streak = d.get("current_streak") is not None
    cur = f"{d['current_streak']}d" if has_streak else str(d.get("created_year", "2024"))
    label = "STREAK" if has_streak else "ACTIVE"
    sub = f"MAX {d['longest_streak']}d" if d.get("longest_streak") is not None else "GITHUB"
    aria = (
        f"GitHub Streak: {d['current_streak']} days, Max {d['longest_streak']} days"
        if has_streak
        else f"GitHub Active Since {cur}"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 216 38" width="216" height="38" role="img" aria-label="{escape(aria)}">
  <defs>
    <linearGradient id="stBg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#140920"/>
      <stop offset="55%" stop-color="#0B1126"/>
      <stop offset="100%" stop-color="#091529"/>
    </linearGradient>
    <linearGradient id="stBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FF2AA8"/>
      <stop offset="50%" stop-color="#F59E0B"/>
      <stop offset="100%" stop-color="#00F0FF"/>
    </linearGradient>
    <linearGradient id="flameOut" x1="0%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="#FF2AA8"/>
      <stop offset="55%" stop-color="#F97316"/>
      <stop offset="100%" stop-color="#FACC15"/>
    </linearGradient>
    <filter id="stGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="1.8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <style>
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
      .sans {{ font-family: 'Segoe UI', Ubuntu, -apple-system, sans-serif; }}
      @keyframes stGlC {{ 0%, 74%, 78%, 94%, 97%, 100% {{ opacity: 0; transform: translateX(0px); }} 75% {{ opacity: 0.85; transform: translateX(-2.5px); }} 95% {{ opacity: 0.8; transform: translateX(2.5px); }} }}
      @keyframes stGlM {{ 0%, 74%, 78%, 94%, 97%, 100% {{ opacity: 0; transform: translateX(0px); }} 75% {{ opacity: 0.85; transform: translateX(2.5px); }} 95% {{ opacity: 0.8; transform: translateX(-2.5px); }} }}
      @keyframes flameFlicker {{
        0%, 100% {{ transform: scaleY(1) scaleX(1); }}
        35% {{ transform: scaleY(1.09) scaleX(0.95); }}
        65% {{ transform: scaleY(0.93) scaleX(1.05); }}
      }}
      @keyframes stRace {{ 0% {{ stroke-dashoffset: 480; }} 100% {{ stroke-dashoffset: 0; }} }}
      .stgC {{ animation: stGlC 3.8s steps(1) infinite; }}
      .stgM {{ animation: stGlM 3.8s steps(1) infinite; }}
      .flk {{ transform-origin: 21px 28px; animation: flameFlicker 1.2s ease-in-out infinite; }}
      .stTrace {{ stroke-dasharray: 90 390; animation: stRace 4.2s linear infinite; }}
    </style>
  </defs>

  <polygon points="10,2 206,2 214,10 214,28 206,36 10,36 2,28 2,10" fill="url(#stBg)" stroke="#2A1B3D" stroke-width="1.2"/>
  <polygon class="stTrace" points="10,2 206,2 214,10 214,28 206,36 10,36 2,28 2,10" fill="none" stroke="url(#stBorder)" stroke-width="1.8" filter="url(#stGlow)"/>

  <g class="flk" filter="url(#stGlow)">
    <path d="M 21 8 C 25 14 29 17 28 23.5 C 27.3 27.5 24.4 29.5 21 29.5 C 17.2 29.5 14.3 27 14.2 23 C 14.1 19 16.8 16.2 18.6 13 C 19.2 15.2 20.2 16 21 8 Z" fill="url(#flameOut)"/>
    <path d="M 21 16 C 23 19.2 24.4 21 24 24.2 C 23.6 26.2 22.4 27.2 21 27.2 C 19.4 27.2 18.2 26 18.2 24 C 18.2 21.8 19.8 20 21 16 Z" fill="#FEF08A"/>
  </g>
  <circle cx="17" cy="12" r="1.3" fill="#FACC15">
    <animate attributeName="cy" values="14;5;14" dur="1.9s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0;1;0" dur="1.9s" repeatCount="indefinite"/>
  </circle>
  <circle cx="26" cy="10" r="1.1" fill="#FF2AA8">
    <animate attributeName="cy" values="15;4;15" dur="2.3s" begin="-0.8s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0;1;0" dur="2.3s" begin="-0.8s" repeatCount="indefinite"/>
  </circle>

  <text x="38" y="24" class="sans stgC" font-size="14.5" font-weight="900" fill="#00F0FF">{escape(cur)} {escape(label)}</text>
  <text x="38" y="24" class="sans stgM" font-size="14.5" font-weight="900" fill="#FF2AA8">{escape(cur)} {escape(label)}</text>
  <text x="38" y="24" class="sans" font-size="14.5" font-weight="900" fill="#F8FAFC">{escape(cur)} <tspan fill="#F472B6">{escape(label)}</tspan></text>

  <rect x="142" y="10" width="60" height="18" rx="9" fill="#FF2AA8" fill-opacity="0.16" stroke="#FF2AA8" stroke-opacity="0.55" stroke-width="1"/>
  <text x="172" y="22.5" text-anchor="middle" class="mono" font-size="9" font-weight="700" fill="#FBCFE8">{escape(sub)}</text>
</svg>
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Render offline placeholder SVGs")
    args = parser.parse_args()

    os.makedirs(ASSETS_DIR, exist_ok=True)
    if args.demo:
        data = demo_data(USERNAME)
    else:
        try:
            data = fetch_github_data(USERNAME)
        except (urllib.error.URLError, Exception) as exc:
            existing = os.path.join(ASSETS_DIR, "dashboard.svg")
            if os.path.exists(existing):
                print(f"[WARN] GitHub API fetch failed ({exc}); keeping existing live GitHub SVGs untouched.")
                data = None
            else:
                print(f"[WARN] GitHub API fetch failed ({exc}); falling back to demo data.")
                data = demo_data(USERNAME)

    if data is not None:
        with open(os.path.join(ASSETS_DIR, "dashboard.svg"), "w", encoding="utf-8") as f:
            f.write(render_dashboard_svg(data))
        with open(os.path.join(ASSETS_DIR, "activity-panel.svg"), "w", encoding="utf-8") as f:
            f.write(render_activity_svg(data))
        with open(os.path.join(ASSETS_DIR, "achievements-panel.svg"), "w", encoding="utf-8") as f:
            f.write(render_achievements_svg(data))
        with open(os.path.join(ASSETS_DIR, "repos-panel.svg"), "w", encoding="utf-8") as f:
            f.write(render_repos_svg(data))
        with open(os.path.join(ASSETS_DIR, "now-coding.svg"), "w", encoding="utf-8") as f:
            f.write(render_now_coding_svg(data))
        with open(os.path.join(ASSETS_DIR, "streak-sticker.svg"), "w", encoding="utf-8") as f:
            f.write(render_streak_sticker_svg(data))
        print(f"[OK] Generated 6 animated live GitHub SVGs for @{USERNAME} in '{ASSETS_DIR}/'.")

    try:
        lc = fetch_leetcode_data(LEETCODE_USERNAME)
        with open(os.path.join(ASSETS_DIR, "leetcode-panel.svg"), "w", encoding="utf-8") as f:
            f.write(render_leetcode_svg(lc))
        print(f"[OK] Generated animated LeetCode SVG for @{LEETCODE_USERNAME} in '{ASSETS_DIR}/'.")
    except (urllib.error.URLError, Exception) as exc:
        print(f"[WARN] LeetCode fetch failed ({exc}); keeping existing leetcode-panel.svg if present.")


if __name__ == "__main__":
    main()
