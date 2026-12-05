#!/usr/bin/env python3
"""Generates assets/stats.svg and assets/langs.svg from the public GitHub API.
Runs inside GitHub Actions (see .github/workflows/update-cards.yml); no extra tokens needed."""
import json, os, sys, time, datetime, urllib.request, urllib.error

USER = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "surjya2007"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
G, C, M, P = "#00ffa3", "#00d4ff", "#ff2e97", "#7137ff"
FONT = "font-family:'Fira Code','JetBrains Mono','Consolas','Courier New',monospace"
LANG_COLORS = {"JavaScript": "#f1e05a", "CSS": "#8a5cf5", "HTML": "#e34c26", "C": "#7a8ba8", "C++": "#f34b7d",
               "Java": "#e08a1e", "Python": "#3572A5", "TypeScript": "#3178c6", "Shell": "#89e051",
               "PHP": "#8892bf", "Jupyter Notebook": "#DA5B0B", "SCSS": "#c6538c"}
FALLBACK = [G, C, M, P, "#ffd166", "#ff6b35"]


def api(path, tries=6):
    url = path if path.startswith("http") else "https://api.github.com" + path
    headers = {"User-Agent": "profile-cards", "Accept": "application/vnd.github+json"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 502, 503) and i < tries - 1:
                time.sleep(3 + i * 4)
                continue
            raise
        except urllib.error.URLError:
            if i < tries - 1:
                time.sleep(3)
                continue
            raise


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def collect():
    user = api(f"/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    langs = {}
    for r in own:
        try:
            for k, v in api(f"/repos/{USER}/{r['name']}/languages").items():
                langs[k] = langs.get(k, 0) + v
        except Exception:
            if r.get("language"):
                langs[r["language"]] = langs.get(r["language"], 0) + 1
    def count(q):
        try:
            return api(q)["total_count"]
        except Exception:
            return None
    commits = count(f"/search/commits?q=author:{USER}&per_page=1")
    prs = count(f"/search/issues?q=author:{USER}+type:pr&per_page=1")
    return {
        "repos": user["public_repos"], "followers": user["followers"],
        "stars": sum(r["stargazers_count"] for r in own), "forks": sum(r["forks_count"] for r in own),
        "commits": commits, "prs": prs, "langs": langs,
    }


def shell(w, h, title, idx):
    return f'''<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1119"/><stop offset="1" stop-color="#070b10"/></linearGradient>
<filter id="gl"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<style>text{{{FONT}}} .run{{stroke-dasharray:90 1400;animation:r 5s linear infinite;animation-delay:-{idx}s}} @keyframes r{{to{{stroke-dashoffset:-1490}}}}</style>
<rect x="2" y="2" width="{w-4}" height="{h-4}" rx="10" fill="url(#bg)" stroke="{G}" stroke-opacity=".3" stroke-width="1.5"/>
<rect class="run" x="2" y="2" width="{w-4}" height="{h-4}" rx="10" fill="none" stroke="{G}" stroke-width="3" filter="url(#gl)"/>
<text x="24" y="36" fill="{G}" font-size="15" font-weight="700">{esc(title)}</text>'''


def stats_svg(d, today):
    w, h = 440, 200
    items = [("PUBLIC REPOS", d["repos"], G), ("TOTAL STARS", d["stars"], "#ffd166"), ("FOLLOWERS", d["followers"], C),
             ("COMMITS", d["commits"], M), ("PULL REQUESTS", d["prs"], P), ("FORKS", d["forks"], "#ff6b35")]
    cells = []
    for i, (label, val, col) in enumerate(items):
        x, y = 24 + (i % 3) * 138, 78 + (i // 3) * 62
        v = "-" if val is None else str(val)
        cells.append(f'<text x="{x}" y="{y}" fill="{col}" font-size="26" font-weight="700">{esc(v)}</text>'
                     f'<text x="{x}" y="{y+18}" fill="#8b949e" font-size="10" letter-spacing="1">{label}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
{shell(w, h, "> GITHUB STATS", 0)}
{chr(10).join(cells)}
<text x="{w-24}" y="{h-14}" text-anchor="end" fill="#4b5563" font-size="9">updated {today}</text>
</svg>'''


def langs_svg(d, today):
    w, h = 440, 200
    langs = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:6]
    total = sum(v for _, v in langs) or 1
    bar_x, bar_w = 24, w - 48
    segs, legend, x = [], [], bar_x
    for i, (name, val) in enumerate(langs):
        col = LANG_COLORS.get(name, FALLBACK[i % len(FALLBACK)])
        sw = bar_w * val / total
        segs.append(f'<rect x="{x:.1f}" y="58" width="{max(sw,2):.1f}" height="14" fill="{col}"/>')
        x += sw
        lx, ly = 24 + (i % 2) * 200, 100 + (i // 2) * 24
        legend.append(f'<circle cx="{lx+5}" cy="{ly-4}" r="5" fill="{col}"/>'
                      f'<text x="{lx+18}" y="{ly}" fill="#e6edf3" font-size="13">{esc(name)}</text>'
                      f'<text x="{lx+175}" y="{ly}" text-anchor="end" fill="#8b949e" font-size="12">{val*100/total:.1f}%</text>')
    if not langs:
        legend.append('<text x="24" y="110" fill="#8b949e" font-size="13">No language data yet</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
{shell(w, h, "> TOP LANGUAGES", 2)}
<clipPath id="bar"><rect x="{bar_x}" y="58" width="0" height="14" rx="7"><animate attributeName="width" from="0" to="{bar_w}" dur="1.6s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></rect></clipPath>
<rect x="{bar_x}" y="58" width="{bar_w}" height="14" rx="7" fill="#161b22"/>
<g clip-path="url(#bar)">{"".join(segs)}</g>
{chr(10).join(legend)}
<text x="{w-24}" y="{h-14}" text-anchor="end" fill="#4b5563" font-size="9">updated {today}</text>
</svg>'''


def main():
    d = collect()
    today = datetime.date.today().isoformat()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stats.svg"), "w") as f:
        f.write(stats_svg(d, today))
    with open(os.path.join(OUT, "langs.svg"), "w") as f:
        f.write(langs_svg(d, today))
    print("ok", {k: v for k, v in d.items() if k != "langs"}, d["langs"])


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("failed:", e)
        sys.exit(1)
