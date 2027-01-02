"""The profile as SVG sections and linked contribution/package panels, driven by GitHub and PyPI data.

Reuses page.py's fonts/text helpers and build.py's logos. Needs `gh` authenticated as the profile
owner (private contributions are only visible to the owner). Run: `.venv/bin/python design/profile.py`."""
import json
import base64
import struct
import subprocess
import time
import tomllib
import urllib.error
import urllib.request

import build as B
import page as P
from build import OUT, esc, place
from page import adv, t, wrap

W = 880
PYPI_LOGO = base64.b64encode((OUT.parent / "design" / "logos" / "pypi.svg").read_bytes()).decode()
# The palette of javierrodeiro.com (src/global.css): dark is the site's night, light is the same page by day
# (cream ground, night-blue ink). `hot` is the site's one accent; `night` is its second, quieter blue.
THEMES = {
    "light": dict(bg="#F6ECDF", ink="#0B0F26", muted="#56566A", line="#D8CCBB", tile="#EEE2D2", hot="#985A00", night="#3E4A86"),
    "dark": dict(bg="#0B0F26", ink="#F6ECDF", muted="#989495", line="#464654", tile="#141936", hot="#FFD58A", night="#8E9BD0"),
}
DOMAINS = ["Programming", "Marketing", "Data"]

# The site's type: Instrument Serif for display and section titles, Instrument Sans for text, Geist Mono for labels.
# Same keys as page.py, so its adv()/wrap() measure the faces drawn here.
P.FACES.update(S=("InstrumentSans-Regular.woff2", 400), SB=("InstrumentSans-Bold.woff2", 700),
               D=("InstrumentSerif-Regular.woff2", 400), DI=("InstrumentSerif-Italic.woff2", 400))
P.STACK.update(S="S,'Helvetica Neue',Arial,sans-serif", SB="SB,'Helvetica Neue',Arial,sans-serif",
               D="D,Georgia,serif", DI="DI,Georgia,serif")
CSS = "".join(f"@font-face{{font-family:{k};src:url(data:font/woff2;base64,{B.woff2(f)}) format('woff2');"
              f"font-weight:{w}}}.{k}{{font-family:{P.STACK[k]}}}" for k, (f, w) in P.FACES.items()) + "text{font-kerning:normal}"


STACKS = [
    [("python", "Python"), ("typescript", "TypeScript"), ("fastapi", "FastAPI"), ("modelcontextprotocol", "MCP")],
    [("googleanalytics", "GA4"), ("googletagmanager", "GTM"), ("adobe", "Adobe Analytics"),
     ("lookerstudio", "Looker Studio")],
    [("googlebigquery", "BigQuery"), ("duckdb", "DuckDB"), ("sql", "SQL"), ("mlflow", "MLflow")],
]

HEADLINE = "AI Product Management & Growth · Product analytics, experimentation & AI agents"
ABOUT = ("I build AI and data products at cinfo. Before that, two years of web and app analytics for PULL&BEAR "
         "(Inditex) at Ayesa, where I built OmniZenit, the official debugger for Inditex's in-house analytics tool. "
         "I started as a data analyst at Bysidecar, improving lead conversion for insurance, energy and telecom clients.")
RESEARCH = [("Agents and MCP", "MCP servers that give models real tools: GTM, documentation, media."),
            ("Knowledge systems", "Agent memory, RAG and search over what I save and read."),
            ("Local-first AI", "Models, speech and file search running on my own machine."),
            ("Data platforms", "Lakehouses and pipelines with DuckDB, Dagster and MLflow.")]
GH = "https://github.com/"
MILESTONES = [("2026", "AI product management & growth at cinfo"),
              ("2025", "Talk at MeasureCamp Madrid on MCP servers in data and analytics"),
              ("2024–26", "Digital Data Analyst at Ayesa for PULL&BEAR (Inditex)"),
              ("2025–26", "MSc in Big Data, Data Science and AI, Complutense University"),
              ("2023–24", "Master in Web Analytics, KSchool"),
              ("2022–24", "Data Analyst, Call Center CRO at Bysidecar (insurance, energy and telecom clients)")]
# drawn badges: a night disc with an accent stitched ring, the logo in ink
CERTS = [("snowflake", "", "Snowflake University Platform Skills Badge"),
         ("googlebigquery", "", "Query GA4 Data in Google BigQuery (Simmer)"),
         ("googleanalytics", "", "Google Analytics Individual Qualification"),
         ("adobe", "", "Adobe Analytics Foundations")]
# issuer-made badges, cut out by design/cutout.py into assets/certs/<file>-{light,dark}.png
ISSUED = [("scrum-master", "Scrum Master (Scrum Manager)"), ("product-owner", "Product Owner (Scrum Manager)"),
          ("agile-foundation", "Agile Foundation (Scrum Manager)"), ("kanban", "Kanban Essentials (Scrum Manager)"),
          ("lean", "Lean (Scrum Manager)"),
          ("cambridge-c2", "Cambridge C2 Proficiency in English")]


def gq(query, **v):
    a = ["gh", "api", "graphql", "-f", f"query={query}"] + [x for k, val in v.items() for x in ("-F", f"{k}={val}")]
    return json.loads(subprocess.run(a, check=True, capture_output=True, text=True).stdout)["data"]


def stats():
    u = gq('''{viewer{createdAt contributionsCollection{contributionYears}
        repositoriesContributedTo(first:1,contributionTypes:[COMMIT,PULL_REQUEST]){totalCount}}}''')["viewer"]
    years = {}
    for y in sorted(u["contributionsCollection"]["contributionYears"]):
        c = gq("query($f:DateTime!,$t:DateTime!){viewer{contributionsCollection(from:$f,to:$t){"
               "contributionCalendar{totalContributions}}}}",
               f=f"{y}-01-01T00:00:00Z", t=f"{y}-12-31T23:59:59Z")["viewer"]["contributionsCollection"]
        years[y] = c["contributionCalendar"]["totalContributions"]
    return dict(years=years, since=min(years) if years else 0, start=u["createdAt"][:7],
                contributed=u["repositoriesContributedTo"]["totalCount"])


def frame(h, title, body, c):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{CSS}.DI{{font-style:italic}}</style>'
            f'<rect width="{W}" height="{h}" fill="{c["bg"]}"/>{body}</svg>')


def month(ym):
    y, m = ym.split("-")
    return f"{['January','February','March','April','May','June','July','August','September','October','November','December'][int(m) - 1]} {y}"


def stats_svg(s, c):
    yrs = s["years"]
    tot = sum(yrs.values())
    yearly = ", ".join(f"{y}: {v:,}" for y, v in yrs.items())
    b = [t(32, 62, f"{tot:,}", 48, c["ink"], "D"),
         t(32, 91, f"contributions since {month(s['start'])}", 15, c["muted"]),
         t(W - 32, 62, str(s["contributed"]), 48, c["ink"], "D", "end"),
         t(W - 32, 91, "repositories contributed to", 15, c["muted"], "S", "end")]
    step = (W - 64) / len(yrs)
    for i, (yr, value) in enumerate(yrs.items()):
        x = round(32 + i * step)
        b += [t(x, 128, str(yr), 12, c["hot"], "M"), t(x + 48, 128, f"{value:,}", 12, c["muted"], "M")]
    alt = f"GitHub activity: {tot:,} contributions; {s['contributed']} repositories contributed to. Yearly: {yearly}."
    return frame(146, alt, "".join(b), c)


def about_svg(c):
    b = [t(32, 56, "About", 34, c["ink"], "DI")]
    y = 90
    for ln in wrap(ABOUT, 19, W - 64):
        b.append(t(32, y, ln, 19, c["ink"]))
        y += 29
    y += 24
    b.append(t(32, y + 6, "Research lines", 34, c["ink"], "DI"))
    y += 52
    col = (W - 64 - 32) / 2
    for i, (h, d) in enumerate(RESEARCH):
        cx, cy = 32 + (i % 2) * (col + 32), y + (i // 2) * 96
        b.append(f'<line x1="{cx}" x2="{cx + col}" y1="{cy - 22}" y2="{cy - 22}" stroke="{c["line"]}"/>')
        b.append(t(cx, cy, h, 24, c["ink"], "D"))
        for j, ln in enumerate(wrap(d, 15, col)):
            b.append(t(cx, cy + 26 + j * 21, ln, 15, c["muted"]))
    return frame(y + 2 * 96 + 8, "About and research lines.", "".join(b), c)


def open_source():
    """Top public external repositories by PRs merged or open, and issues authored."""
    viewer = gq('{viewer{login organizations(first:100){nodes{login}}}}')["viewer"]
    login = viewer["login"]
    excluded = " ".join(f"-org:{o['login']}" for o in viewer["organizations"]["nodes"])
    query = f"is:public author:{login} -user:{login} {excluded}"
    repos, after = {}, None
    # ceiling: GitHub search exposes at most 1,000 results; ten pages cover that whole window.
    for _ in range(10):
        variables = {"q": query}
        if after:
            variables["after"] = after
        search = gq('''query($q:String!,$after:String){search(type:ISSUE,first:100,after:$after,query:$q){
            pageInfo{hasNextPage endCursor}
            nodes{__typename
                ... on PullRequest{state mergedAt createdAt repository{nameWithOwner description primaryLanguage{name}}}
                ... on Issue{createdAt repository{nameWithOwner description primaryLanguage{name}}}}}}''',
                    **variables)["search"]
        for node in search["nodes"]:
            if node["__typename"] == "PullRequest":
                if not node["mergedAt"] and node["state"] != "OPEN":
                    continue  # an unmerged closed PR is not a contribution to highlight
                kind = "merged" if node["mergedAt"] else "open_prs"
                date = node["mergedAt"] or node["createdAt"]
            else:
                kind, date = "issues", node["createdAt"]
            repo = node["repository"]
            name = repo["nameWithOwner"]
            entry = repos.setdefault(name, dict(repo, merged=0, open_prs=0, issues=0, latest=""))
            entry[kind] += 1
            entry["latest"] = max(entry["latest"], date)
        if not search["pageInfo"]["hasNextPage"]:
            break
        after = search["pageInfo"]["endCursor"]
    ranked = sorted(repos.values(), key=lambda r: r["latest"], reverse=True)
    ranked.sort(key=lambda r: (r["merged"] + r["open_prs"], r["merged"], r["issues"]), reverse=True)
    return login, ranked[:6]


def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme"})
    return json.load(urllib.request.urlopen(req, timeout=20))


def pypi():
    """Discover owned packages through their repository manifests, then refresh PyPI metadata and downloads.

    A package must link back to its candidate repository, so an unrelated distribution with the same name is
    never claimed. assets/pypi.json carries the last good figures through a transient PyPI/pypistats failure.
    """
    cache = OUT / "pypi.json"
    old = json.loads(cache.read_text()) if cache.exists() else {}
    for package in old.values():  # cache files written before summaries and repository links were stored
        package.setdefault("summary", "Python package")
        package.setdefault("repository", "")
    data = gq('''{viewer{repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
        nodes{nameWithOwner isArchived object(expression:"HEAD:pyproject.toml"){... on Blob{text}}}}}}''')
    packages = {}
    # ceiling: first 100 public owned repositories; add pagination if this account ever exceeds that.
    for node in data["viewer"]["repositories"]["nodes"]:
        if node["isArchived"] or not node["object"]:
            continue
        repo = node["nameWithOwner"]
        name = tomllib.loads(node["object"]["text"]).get("project", {}).get("name")
        if not name:
            continue
        try:
            info = http_json(f"https://pypi.org/pypi/{name}/json")["info"]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue  # a Python repo is not necessarily a published package
            if name not in old:
                raise
            packages[name] = old[name]
            continue
        except (OSError, ValueError) as e:
            print("pypi: kept last package data for", name, e)
            if name not in old:
                raise
            packages[name] = old[name]
            continue
        base = f"{GH}{repo}".lower()
        urls = [(u or "").rstrip("/").lower() for u in (info.get("project_urls") or {}).values()]
        if not any(u == base or u.startswith(base + "/") for u in urls):
            continue
        try:
            month = http_json(f"https://pypistats.org/api/packages/{name}/recent")["data"]["last_month"]
        except (OSError, ValueError) as e:
            print("pypi: kept last download figure for", name, e)
            if name not in old:
                raise
            month = old[name]["month"]
        packages[name] = dict(repository=repo, summary=info.get("summary") or "Python package",
                              version=info["version"], month=month)
        time.sleep(2)
    cache.write_text(json.dumps(packages, indent=1) + "\n")
    return packages


def link_rows():
    """One linked image per row; SVGs loaded through <img> cannot contain clickable links."""
    login, contributions = open_source()
    oss = []
    for repo in contributions:
        name = repo["nameWithOwner"]
        count = repo["merged"] + repo["open_prs"] + repo["issues"]
        detail = repo["description"] or (repo["primaryLanguage"] or {}).get("name") or "Open-source repository"
        parts = []
        if repo["merged"]:
            parts.append(f"{repo['merged']} merged PR" + ("s" if repo["merged"] != 1 else ""))
        if repo["open_prs"]:
            parts.append(f"{repo['open_prs']} open PR" + ("s" if repo["open_prs"] != 1 else ""))
        if repo["issues"]:
            parts.append(f"{repo['issues']} issue" + ("s" if repo["issues"] != 1 else ""))
        short = []
        if repo["merged"]:
            short.append(f"{repo['merged']} merged")
        if repo["open_prs"]:
            short.append(f"{repo['open_prs']} open PR" + ("s" if repo["open_prs"] != 1 else ""))
        if repo["issues"]:
            short.append(f"{repo['issues']} issue" + ("s" if repo["issues"] != 1 else ""))
        section = "issues" if not repo["merged"] and not repo["open_prs"] else "pulls"
        url = f"{GH}{name}/{section}?q=author%3A{login}"
        alt = f"{name}: {', '.join(parts)}. {detail}."
        oss.append((f"row-oss-{name.replace('/', '-')}", alt, url, name, detail, str(count), " · ".join(short), "", "oss"))
    packages = pypi()
    pk = []
    for name, p in sorted(packages.items(), key=lambda item: item[1]["month"], reverse=True):
        alt = f"{name} {p['version']}: {p['summary']}. {p['month']:,} downloads in the last 30 days."
        pk.append((f"row-{name}", alt, f"https://pypi.org/project/{name}/", name, p["summary"],
                   f"{p['month']:,}", "downloads · 30 days", f"v{p['version']}", "pypi"))
    return [("Packages on PyPI", pk), ("Open-source contributions", oss)]


def row_svg(r, c, theme):
    _, alt, _, name, detail, right, sub, ver, mark = r
    x = 84 if mark == "pypi" else 32
    lines = wrap(detail, 15, W - x - 190)
    detail = lines[0] + ("…" if len(lines) > 1 else "")
    b = [f'<line x1="32" x2="{W - 32}" y1="1" y2="1" stroke="{c["line"]}"/>']
    if mark == "pypi":
        logos = OUT.parent / "design" / "logos" / "packages"
        logo = logos / f"{name}-{theme}.svg"
        if not logo.exists():
            logo = logos / f"{name}.svg"
        encoded = base64.b64encode(logo.read_bytes()).decode() if logo.exists() else PYPI_LOGO
        b.append(f'<image x="30" y="16" width="40" height="40" href="data:image/svg+xml;base64,{encoded}"/>')
    value_size, value_color = (30, c["hot"]) if mark == "pypi" else (20, c["muted"])
    b += [t(x, 33, name, 22, c["ink"], "D"), t(x, 58, detail, 15, c["muted"]),
          t(W - 32, 35, right, value_size, value_color, "D", "end"), t(W - 32, 58, sub, 13, c["muted"], "S", "end")]
    if ver:
        b.append(t(round(x + 12 + adv(name, 22, "D")), 33, ver, 14, c["muted"], "M"))
    return frame(76, alt, "".join(b), c)


def badge(x, y, r, slug, mark, c, rot):
    """Round merit-badge patch: night disc, accent stitched ring, logo or text mark in ink."""
    g = [f'<circle r="{r}" fill="{c["tile"]}" stroke="{c["line"]}"/>',
         f'<circle r="{r - 7}" fill="none" stroke="{c["hot"]}" stroke-opacity=".8" stroke-width="1.5" stroke-dasharray="3 3"/>']
    if slug:
        inner, lw = place(slug, 0, 0, 34, c["ink"])
        g.append(f'<g transform="translate({-lw / 2:.1f} -17)">{inner}</g>')
    else:
        g.append(t(0, 10, mark, 28, c["ink"], "SB", "middle"))
    return f'<g transform="translate({x} {y}) rotate({rot})">{"".join(g)}</g>'


def milestones_svg(c):
    b = [t(32, 56, "Milestones", 34, c["ink"], "DI")]
    for i, (yr, what) in enumerate(MILESTONES):
        y = 92 + i * 44
        b.append(f'<line x1="32" x2="{W - 32}" y1="{y - 27}" y2="{y - 27}" stroke="{c["line"]}"/>')
        b.append(t(32, y, yr, 15, c["hot"], "M"))
        b.append(t(150, y, what, 17, c["ink"]))
    cy = 92 + len(MILESTONES) * 44 - 44
    return frame(cy + 32, "Milestones.", "".join(b), c)


TILE = 12  # each badge tile is 12% of the README width; rows are padded with same-colour fillers so the panel is seamless


def tile(c, inner, wu=100):
    """A wu x 100 unit SVG (one tile = 100 units) in the block background, so adjacent images read as one panel."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wu:.3f} 100" role="img">'
            f'<rect width="{wu:.3f}" height="100" fill="{c["bg"]}"/>{inner}</svg>')


def png_inner(f, theme, wu, bw, bh):
    """An issuer badge PNG embedded as a data URI, fitted in a bw x bh box centred in a wu x 100 tile."""
    raw = (OUT / "certs" / f"{f}-{theme}.png").read_bytes()
    w, h = struct.unpack(">II", raw[16:24])
    k = min(bw / w, bh / h)
    return (f'<image x="{(wu - w * k) / 2:.2f}" y="{(100 - h * k) / 2:.2f}" width="{w * k:.2f}" height="{h * k:.2f}" '
            f'href="data:image/png;base64,{base64.b64encode(raw).decode()}"/>')


def pad_of(items):
    """Width in % of the filler on each side of a row, so that the row is centred and stays under 100%."""
    return (99.6 - sum(p for _, _, p in items)) / 2


def cert_panel(theme, c):
    """Writes the certification tiles for one theme; returns README rows as (file, title, tile width in %) lists."""
    d = OUT / "certs"
    def w(name, svg):
        (d / f"t-{name}-{theme}.svg").write_text(svg)
        return f"t-{name}"
    drawn = [(w(k[0], tile(c, badge(50, 50, 40, k[0], "", c, 0))), k[2], TILE) for k in CERTS]
    agile = [(w(f, tile(c, png_inner(f, theme, 100, 80, 80))), n, TILE) for f, n in ISSUED if f != "cambridge-c2"]
    wide = 100 / TILE * 100  # a full-width row is 100/TILE tiles wide
    cam = [(w("cambridge-c2", tile(c, png_inner("cambridge-c2", theme, wide, wide * 0.4, 76), wide)), n, 100) for f, n in ISSUED if f == "cambridge-c2"]
    (d / f"t-head-{theme}.svg").write_text(frame(60, "Certifications", t(32, 44, "Certifications", 34, c["ink"], "DI"), c))
    (d / f"t-pad-{theme}.svg").write_text(frame(24, "", "", c))
    rows = [drawn, agile, cam]
    for r in rows:  # fillers are as tall as a tile and as wide as the row's padding
        if pad_of(r) > 0.05:
            (d / f"t-fill{pad_of(r):.1f}-{theme}.svg").write_text(tile(c, "", pad_of(r) / TILE * 100))
    return rows


def stacks_svg(c):
    rows, row_h, top = len(STACKS), 74, 64
    b = [t(32, 42, "Stack", 34, c["ink"], "DI")]
    names = []
    for r, (label, items) in enumerate(zip(DOMAINS, STACKS)):
        ry = top + r * row_h
        b.append(t(32, ry + 14, label, 12, c["muted"], "M"))
        x = 32.0
        for slug, name in items:
            inner, lw = place(slug, 0, 0, 18, c["ink"])
            pw = 14 + lw + (8 + adv(name, 14, "S") if name else 0) + 14
            b.append(f'<rect x="{x:.1f}" y="{ry + 24}" width="{pw:.1f}" height="39" rx="19.5" fill="{c["tile"]}" stroke="{c["line"]}"/>')
            b.append(f'<g transform="translate({x + 14:.1f} {ry + 34.5})">{inner}</g>')
            if name:
                b.append(t(round(x + 14 + lw + 8, 1), ry + 49, name, 14, c["ink"], "S"))
            x += pw + 10
            names.append(name)
    return frame(top + rows * row_h, "Stack: " + ", ".join(names) + ".", "".join(b), c)


CERT_ROWS = []  # filled by cert_panel() before readme() runs


def readme(s, panels):
    """README.md is generated too, so no number or list lives in it by hand (alt text included)."""
    tot = sum(s["years"].values())
    alts = {
        "stats": f"GitHub activity: {tot:,} contributions since {month(s['start'])}; {s['contributed']} repositories contributed to.",
        "stacks": "Stack. " + " ".join(f"{d}: {', '.join(n for _, n in items)}."
                                       for d, items in zip(DOMAINS, STACKS)),
        "about": f"About: {ABOUT} Research lines: {', '.join(h for h, _ in RESEARCH)}.",
        "milestones": "Milestones: " + "; ".join(f"{y}, {w}" for y, w in MILESTONES) + ".",
    }
    pics = "\n<br>\n".join(
        f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="assets/{n}-dark.svg" />\n'
        f'  <img alt="{esc(a).replace(chr(34), "&quot;")}" src="assets/{n}-light.svg" width="100%" />\n</picture>'
        for n, a in alts.items())
    def pic(f, title, pct, alt=None):
        alt = esc(title if alt is None else alt)
        return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/certs/{f}-dark.svg" />'
                f'<img src="assets/certs/{f}-light.svg" width="{pct:g}%" align="top" title="{alt}" alt="{alt}" /></picture>')

    def row(items):  # centred with same-colour fillers; 0.4% of slack keeps the row from wrapping on rounding
        pad = pad_of(items)
        fill = pic(f"t-fill{pad:.1f}", "", pad, "") if pad > 0.05 else ""
        return fill + "".join(pic(f, n, p) for f, n, p in items) + fill
    badges = "<br>".join([pic("t-head", "Certifications", 100), *(row(r) for r in CERT_ROWS), pic("t-pad", "", 100, "")])
    def img(f, alt):
        return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{f}-dark.svg" />'
                f'<img src="assets/{f}-light.svg" width="100%" align="top" alt="{esc(alt)}" /></picture>')
    def block(inner, attrs=""):  # a <div> has no margin; align every image to avoid a baseline gap below the panel
        return f"<div{attrs}>{inner}</div>"
    linked = [block("<br>".join([img(f"head-{i}", h), *(f'<a href="{esc(r[2])}">{img(r[0], r[1])}</a>' for r in rows)]))
              for i, (h, rows) in enumerate(panels)]
    stats_pic, stacks, about, milestones = pics.split("\n<br>\n")
    pics = "\n<br>\n".join([*linked, stats_pic, stacks, about, block(badges, ' align="center"'), milestones])
    pics = pics.replace("</div>\n<br>", "</div>")
    return f"""<h1 align="center">Javier Rodeiro</h1>
<p align="center">{esc(HEADLINE)}</p>

<p align="center">
  <a href="https://javierrodeiro.com">javierrodeiro.com</a> &nbsp;·&nbsp;
  <a href="https://linkedin.com/in/javier-rodeiro-rodriguez">LinkedIn</a> &nbsp;·&nbsp;
  <a href="https://www.linkedin.com/newsletters/puppets-scripts-7290366362223284224/">Puppets &amp; Scripts</a> &nbsp;·&nbsp;
  <a href="mailto:hello@javierrodeiro.com">hello@javierrodeiro.com</a>
</p>

{pics}
"""


if __name__ == "__main__":
    s, panels = stats(), link_rows()
    for name, mode in THEMES.items():
        for f, svg in (("stats", stats_svg(s, mode)), ("about", about_svg(mode)),
                       ("milestones", milestones_svg(mode)), ("stacks", stacks_svg(mode))):
            (OUT / f"{f}-{name}.svg").write_text(svg)
        for i, (h, rows) in enumerate(panels):
            (OUT / f"head-{i}-{name}.svg").write_text(frame(68, h, t(32, 50, h, 34, mode["ink"], "DI"), mode))
            for r in rows:
                (OUT / f"{r[0]}-{name}.svg").write_text(row_svg(r, mode, name))
        CERT_ROWS[:] = cert_panel(name, mode)
    (OUT.parent / "README.md").write_text(readme(s, panels))
    print("ok", s["since"], len(s["years"]), "years")
