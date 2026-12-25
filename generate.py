import base64, re, os, sys, json, math, random, datetime as dt, urllib.request
from html import escape

USER = os.getenv("GH_USER", "demo")
TOKEN = os.getenv("GH_TOKEN", "")
TZ = dt.timezone(dt.timedelta(hours=7))  # giờ Việt Nam

def gql(query, **v):
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": query, "variables": v}).encode(),
        {"Authorization": f"bearer {TOKEN}"})
    r = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in r:
        sys.exit(r["errors"])
    return r["data"]

def fetch():
    u = gql("""query($u:String!){user(login:$u){id
      pullRequests{totalCount} issues(states:CLOSED){totalCount}
      contributionsCollection{contributionYears}}}""", u=USER)["user"]
    days, commits = {}, 0
    for y in u["contributionsCollection"]["contributionYears"]:
        c = gql("""query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){
          contributionsCollection(from:$f,to:$t){totalCommitContributions
          contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}""",
          u=USER, f=f"{y}-01-01T00:00:00Z", t=f"{y}-12-31T23:59:59Z")["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    repos, cur = [], None
    while True:
        p = gql("""query($u:String!,$c:String,$id:ID!){user(login:$u){
          repositories(first:50,after:$c,ownerAffiliations:OWNER,isFork:false,
          orderBy:{field:PUSHED_AT,direction:DESC}){pageInfo{hasNextPage endCursor}
          nodes{stargazerCount forkCount
          languages(first:100){edges{size node{name}}}
          defaultBranchRef{target{... on Commit{history(first:4,author:{id:$id}){
          nodes{messageHeadline committedDate}}}}}}}}}""",
          u=USER, c=cur, id=u["id"])["user"]["repositories"]
        repos += p["nodes"]
        cur = p["pageInfo"]["endCursor"]
        if not p["pageInfo"]["hasNextPage"]:
            break
    langs, latest = {}, []
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        if r["defaultBranchRef"]:
            latest += r["defaultBranchRef"]["target"]["history"]["nodes"]
    latest.sort(key=lambda x: x["committedDate"], reverse=True)
    return dict(days=days, commits=commits, langs=langs, latest=latest[:4],
        stars=sum(r["stargazerCount"] for r in repos),
        forks=sum(r["forkCount"] for r in repos),
        prs=u["pullRequests"]["totalCount"], closed=u["issues"]["totalCount"])

def demo():
    now = dt.datetime.now(TZ)
    return dict(days={str(now.date() - dt.timedelta(i)): (i < 4) * 3 + (10 < i < 17) for i in range(200)},
        commits=556, stars=8, forks=0, prs=12, closed=3,
        langs={"Rust": 709, "Python": 247, "Lua": 32, "Slint": 12},
        latest=[{"messageHeadline": "Add files via upload", "committedDate": now.isoformat()}] * 4)

def streaks(days, today):
    best = run = 0
    for d in sorted(k for k in days if k <= str(today)):
        run = run + 1 if days[d] else 0
        best = max(best, run)
    cur, d = 0, today
    if not days.get(str(d)):          # hôm nay chưa commit thì chuỗi chưa đứt
        d -= dt.timedelta(1)
    while days.get(str(d)):
        cur, d = cur + 1, d - dt.timedelta(1)
    return cur, best

def ago(iso):
    s = (dt.datetime.now(TZ) - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds()
    return f"{int(s//86400)}d" if s >= 86400 else f"{int(s//3600)}h" if s >= 3600 else f"{max(0,int(s//60))}m"

def text(x, y, s, size=11, fill="#e8e6ff", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{escape(str(s))}</text>'

def wheel(x, y):
    spokes = "".join(f'<path d="M0 0L0 -17" transform="rotate({a})"/>' for a in range(0, 360, 72))
    return (f'<g transform="translate({x} {y})"><circle r="27" fill="#07080c"/><circle r="19" fill="#23262f" stroke="#c9ced8" stroke-width="2"/>'
            f'<path d="M-13 -6A14 14 0 0 1 2 -14" stroke="#ffcc00" stroke-width="6" fill="none"/>'
            f'<g class="w" stroke="#e5e8ef" stroke-width="3">{spokes}</g><circle r="4" fill="#ff2d3d"/></g>')

def flame(x, y, lit):
    outer, inner = ("#ff2d3d", "#ffa51f") if lit else ("#9a9cab", "#c9cbd6")
    return (f'<g transform="translate({x} {y})" fill="#2b1b4a"><g class="{"fl" if lit else ""}">'
            f'<path d="M0 -30C5 -16 24 -10 23 9C22 24 11 31 0 31C-13 31 -23 22 -23 9C-23 -3 -13 -7 -12 -18C-6 -13 -5 -8 -3 -4C4 -11 4 -20 0 -30Z" fill="{outer}" stroke="#2b1b4a" stroke-width="3"/>'
            f'<path d="M1 -6C5 3 15 8 14 17C13 25 7 28 0 28C-8 28 -14 23 -14 16C-14 7 -3 4 1 -6Z" fill="{inner}"/></g></g>')

def gauge(x, y, name, pct, color, i):
    r = 25
    arc = f'M{x-r*.866:.1f} {y+r*.5:.1f}A{r} {r} 0 1 1 {x+r*.866:.1f} {y+r*.5:.1f}'
    return (f'<g class="bob" style="animation-delay:-{i*.4}s"><circle cx="{x}" cy="{y}" r="36" fill="#fff8e7" stroke="#2b1b4a" stroke-width="3"/>'
            f'<path d="{arc}" fill="none" stroke="#e4dcf0" stroke-width="7" stroke-linecap="round"/>'
            f'<path d="{arc}" fill="none" stroke="{color}" stroke-width="7" stroke-linecap="round" stroke-dasharray="{pct/100*r*4.18879:.1f} 999"/>'
            f'<g transform="rotate({-120+pct*2.4:.1f} {x} {y})"><path class="nd" style="transform-origin:{x}px {y}px" d="M{x} {y}V{y-19}" stroke="#2b1b4a" stroke-width="3" stroke-linecap="round"/></g>'
            f'<circle cx="{x}" cy="{y}" r="4" fill="#2b1b4a"/>'
            + text(x, y+22, f"{pct:.1f}%", 10, "#2b1b4a", 'text-anchor="middle" font-weight="bold"')
            + f'<rect x="{x-32}" y="{y+31}" width="64" height="16" rx="8" fill="{color}" stroke="#2b1b4a" stroke-width="2"/>'
            + text(x, y+43, name[:10], 10, "#2b1b4a", 'text-anchor="middle" font-weight="bold"') + '</g>')

def star(x, y, r, i):
    return (f'<g transform="translate({x} {y})"><path class="tw" style="animation-delay:-{i*.3:.1f}s" d="M0 -{r}Q0 0 {r} 0Q0 0 0 {r}Q0 0 -{r} 0Q0 0 0 -{r}Z" fill="#fff6a8"/></g>')

def render(data):
    today = dt.datetime.now(TZ).date()
    cur, best = streaks(data["days"], today)
    lit = bool(data["days"].get(str(today)))
    K = "#2b1b4a"
    random.seed(4)
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="600" height="390" viewBox="0 0 600 390" font-family="Comic Sans MS,Chalkboard SE,Segoe UI,sans-serif">',
         '<style>.d{animation:d 1s linear infinite}@keyframes d{to{stroke-dashoffset:-60}}'
         '.f{opacity:0;animation:f 6s steps(1,end) infinite}.f0{opacity:1}@keyframes f{0%{opacity:1}2.7778%,100%{opacity:0}}'
         '.fl{animation:fl .5s ease-in-out infinite alternate}@keyframes fl{to{transform:scale(.9,1.1) rotate(4deg)}}'
         '.bob{animation:bob 1.6s ease-in-out infinite alternate}@keyframes bob{to{transform:translateY(4px)}}'
         '.car{animation:car .45s ease-in-out infinite alternate}@keyframes car{to{transform:translateY(-3px)}}'
         '.nd{animation:nd .3s ease-in-out infinite alternate}@keyframes nd{to{transform:rotate(7deg)}}'
         '.tw{animation:tw 1.4s ease-in-out infinite}@keyframes tw{50%{transform:scale(.2) rotate(90deg)}}'
         '.cl{animation:cl 18s linear infinite}@keyframes cl{from{transform:translateX(-120px)}to{transform:translateX(640px)}}'
         '.sp{transform-origin:50% 100%;transform-box:fill-box;animation:sp 2.5s ease-in-out infinite alternate}@keyframes sp{from{transform:rotate(-12deg)}to{transform:rotate(12deg)}}'
         '.bl{animation:bl 1.3s ease-in-out infinite alternate}@keyframes bl{to{opacity:.1}}'
         '.dr{animation:dr 30s linear infinite}@keyframes dr{to{transform:translateX(-600px)}}'
         '.sh{animation:sh 5s linear infinite}@keyframes sh{0%{transform:translate(0,0);opacity:1}18%{transform:translate(-260px,113px);opacity:0}100%{opacity:0}}'
         '.go{animation:go 2.8s linear infinite}@keyframes go{from{transform:translateX(-120px)}to{transform:translateX(620px)}}'
         '.sw{animation:sw 4s ease-in-out infinite}@keyframes sw{to{transform:translateX(900px)}}'
         '.zz,.pop{animation:bob .8s ease-in-out infinite alternate}'
         '</style>',
         '<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#03040c"/><stop offset=".6" stop-color="#0c1033"/><stop offset="1" stop-color="#241a52"/></linearGradient><clipPath id="cp"><rect width="600" height="390" rx="18"/></clipPath></defs>',
         '<g clip-path="url(#cp)"><rect width="600" height="250" fill="url(#sky)"/>']
    for i in range(80):  # sao trôi và nhấp nháy
        sx, sy, r = random.randint(0, 600), random.randint(5, 205), random.choice([.8, 1.2, 1.8])
        for dx in (0, 600):  # hai bản để trôi liền mạch
            o.append(f'<g class="dr" style="animation-duration:{40 if r < 1.5 else 22}s"><circle class="bl" style="animation-delay:-{i%17/8:.2f}s" cx="{sx+dx}" cy="{sy}" r="{r}" fill="#fff"/></g>')
    for i, (sx, sy) in enumerate([(230, 90), (480, 20), (600, 110)]):  # sao băng
        o.append(f'<path class="sh" style="animation-delay:{i*1.7}s" d="M{sx} {sy}l46 -20" stroke="#fff" stroke-width="2.5" stroke-linecap="round" opacity="0"/>')
    x = 0
    while x < 600:  # thành phố
        w, h = random.randint(28, 52), random.randint(20, 62)
        o.append(f'<rect x="{x}" y="{215-h}" width="{w}" height="{h}" fill="#141235"/>')
        for wx in range(x+6, x+w-6, 12):
            o.append(f'<rect class="tw" style="transform-box:fill-box;transform-origin:center;animation-delay:-{random.random():.1f}s" x="{wx}" y="{222-h}" width="5" height="6" fill="#ffe66b"/>')
        x += w + 3
    o.append(f'<rect y="212" width="600" height="178" fill="#0b0a1c"/><path d="M0 212H600" stroke="{K}" stroke-width="3"/>')
    for px in (64, 270):  # đèn sân khấu
        o.append(f'<path class="sp" d="M{px-5} 244L{px-34} 100H{px+34}L{px+5} 244Z" fill="#fff6a8" opacity=".3"/><circle cx="{px}" cy="242" r="9" fill="#ffd23f" stroke="{K}" stroke-width="3"/>')
    for i, (c, y) in enumerate([("#22d3ee", 224), ("#ff3b6b", 236), ("#ffd23f", 248)]):
        o.append(f'<g class="go" style="animation-delay:-{i*.9}s"><path d="M0 {y}h90" stroke="{c}" stroke-width="9" opacity=".25" stroke-linecap="round"/><path d="M30 {y}h60" stroke="{c}" stroke-width="3" stroke-linecap="round"/></g>')
    total = sum(data["langs"].values()) or 1
    colors = ["#ff5a6a", "#ffd23f", "#4de1f5", "#a8ec4f", "#d9a0ff"]
    for i, (name, size) in enumerate(sorted(data["langs"].items(), key=lambda x: -x[1])[:5]):
        o.append(f'<g transform="translate({62+i*75.5} 34) scale(.76) translate({-68-i*116} -48)">' + gauge(68+i*116, 48, name, size/total*100, colors[i], i) + '</g>')
    img = base64.b64encode(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "car.png"), "rb").read()).decode()
    # bàn xoay + xe đã tách nền
    o.append('<ellipse cx="181" cy="219" rx="165" ry="32" fill="#171a24"/><ellipse cx="181" cy="213" rx="165" ry="32" fill="#252a37" stroke="#22d3ee" stroke-width="2"/>'
             '<ellipse class="d" cx="181" cy="213" rx="150" ry="27" fill="none" stroke="#ffcc00" stroke-width="2" stroke-dasharray="8 22"/>'
             '<ellipse cx="184" cy="225" rx="135" ry="10" fill="#000" opacity=".5"/>')
    o.append(f'<g class="car"><image x="31" y="102" width="300" height="128.7" href="data:image/png;base64,{img}"/></g>')
    o.append('<path class="sw" d="M-90 0H-30L-110 250H-170Z" fill="#bfe9ff" opacity=".13"/>')  # vệt đèn quét
    o.append(f'<g transform="translate(-60 -100)"><g class="pop"><path d="M420 135h72a10 10 0 0 1 10 10v16a10 10 0 0 1-10 10h-56l-18 11 6-13a10 10 0 0 1-14-9v-15a10 10 0 0 1 10-10Z" fill="#fff" stroke="{K}" stroke-width="3"/>'
             + text(456, 159, "hallo", 16, "#ff2d43", 'text-anchor="middle" font-weight="bold"') + '</g></g>')
    W = "#e8e6ff"
    for x, y, w, h in ((378, 100, 208, 120), (8, 312, 416, 70), (434, 254, 158, 128)):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#12112b" stroke="#4b3f8f" stroke-width="3"/>')
    # commits
    for i, ch in enumerate(str(data["commits"]).zfill(5)):
        o.append(text(392+i*19, 120, ch, 15, "#ffd23f", 'font-weight="bold"'))
    o.append(text(496, 120, "commits", 11, W, 'font-weight="bold"'))
    start = today - dt.timedelta((today.weekday() + 1) % 7 + 22 * 7)
    for i in range((today - start).days + 1):
        n = data["days"].get(str(start + dt.timedelta(i)), 0)
        c = "#25234a" if not n else "#7a2440" if n < 3 else "#d4364c" if n < 6 else "#ff5a6a"
        o.append(f'<rect x="{390+i//7*8}" y="{132+i%7*11}" width="6" height="9" rx="2" fill="{c}"/>')
    # chuỗi lửa
    o += ['<rect x="14" y="254" width="142" height="51" rx="8" fill="#12112b"/>', flame(42, 280, lit).replace('<g transform="translate(42 280)"', '<g transform="translate(42 280) scale(.78)"'),
          text(70, 292, cur, 28, "#ff2d43" if lit else "#8b8d9c", 'font-weight="bold"'),
          text(92 if cur < 10 else 108, 291, "ngày cháy!" if lit else "chưa cộng", 9, W, 'font-weight="bold"')]
    # commit mới nhất, 2 cột
    o.append(text(24, 329, "🏁 Latest laps", 13, W, 'font-weight="bold"'))
    for i, c in enumerate(data["latest"][:4]):
        x, y, m = (24, 349 + i*19, c["messageHeadline"]) if i < 2 else (214, 341 + (i-2)*27, c["messageHeadline"])
        o.append(f'<circle cx="{x}" cy="{y-4}" r="5" fill="{colors[i]}" stroke="{K}" stroke-width="2"/>')
        o.append(text(x+12, y, m[:22] + ("…" if len(m) > 22 else ""), 10, W))
        o.append(text(x+180, y, ago(c["committedDate"]), 9, "#9b95c9", 'text-anchor="end"'))
    # thống kê
    o.append(text(580, 273, f"best {best}", 9, "#9b95c9", 'text-anchor="end"'))
    for i, (k, v) in enumerate([("★ Stars", data["stars"]), ("⑂ Forks", data["forks"]),
                               ("⇄ Pull requests", data["prs"]), ("✓ Closed issues", data["closed"])]):
        o += [text(450, 310 + i*20, k, 10, W), text(578, 310 + i*20, v, 12, "#ffd23f", 'text-anchor="end" font-weight="bold"')]
    return "".join(o) + "</g></svg>"

if __name__ == "__main__":
    svg = render(demo() if "--demo" in sys.argv else fetch())
    open("profile.svg", "w", encoding="utf-8").write(svg)
