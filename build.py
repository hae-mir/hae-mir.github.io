"""정해찬 홈페이지 빌드 스크립트.

content/posts/<카테고리>/*.md 글과 content/pages/*.html 본문을 읽어 _site/ 에 정적 사이트를 만든다.
GitHub Actions가 push마다 이 스크립트를 실행해 GitHub Pages에 배포한다.

실행: python build.py
"""
import html
import json
import math
import re
import shutil
from pathlib import Path
from urllib.parse import quote

import markdown
import yaml

ROOT = Path(__file__).parent
OUT = ROOT / "_site"
PER_PAGE = 10  # 카테고리별 한 페이지에 보일 글 수

SITE_TITLE = "HAECHAN JEONG"
# 메뉴 순서. posts_title이 있으면 그 카테고리 글 목록을 페이지에 붙인다.
CATEGORIES = [
    {"key": "about", "label": "소개", "file": "index.html", "page": "about", "posts_title": None},
    {"key": "running", "label": "러닝", "file": "running.html", "page": "running", "posts_title": "정리한 글"},
    {"key": "invest", "label": "투자일기", "file": "invest.html", "page": "invest", "posts_title": "인사이트"},
    {"key": "study", "label": "연구·공부", "file": "study.html", "page": None, "posts_title": "연구·공부",
     "intro": "논문, 공부한 것, 실험하며 배운 것을 정리하는 곳."},
    {"key": "life", "label": "일상", "file": "life.html", "page": None, "posts_title": "일상",
     "intro": "러닝과 투자 밖의 이야기."},
]
CAT = {c["key"]: c for c in CATEGORIES}
DATA_PAGES = {"running": "running", "invest": "invest"}  # body data-page 값

# 사이트 아이콘: 검정 바탕에 흰 H, 오른쪽 아래 주황 점
FAVICON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
               '<rect width="100" height="100" rx="18" fill="#0d0c0b"/>'
               '<text x="42" y="74" font-size="68" text-anchor="middle" fill="#f3eee7" '
               'font-family="Montserrat,Arial,sans-serif" font-weight="800">H</text>'
               '<circle cx="80" cy="69" r="8" fill="#f37021"/></svg>')
FAVICON = f'<link rel="icon" href="data:image/svg+xml,{quote(FAVICON_SVG)}">'


def esc(s):
    return html.escape(str(s or ""), quote=True)


def dot(d):
    return str(d)[:10].replace("-", ".")


# ---------- 글 읽기 ----------
def git_updated(f):
    """파일이 마지막으로 커밋된 날짜(한국 시간). git 기록이 없으면 None."""
    import subprocess, datetime as _dt
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cI", "--", str(f)], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        if not out:
            return None
        kst = _dt.timezone(_dt.timedelta(hours=9))
        return _dt.datetime.fromisoformat(out).astimezone(kst).date().isoformat()
    except Exception:
        return None


def load_posts():
    posts = []
    for f in sorted((ROOT / "content" / "posts").glob("*/*.md")):
        cat = f.parent.name
        if cat not in CAT:
            print(f"경고: 알 수 없는 카테고리 폴더 {cat} — 건너뜀")
            continue
        text = f.read_text(encoding="utf-8")
        meta, body = {}, text
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
        if m:
            meta = yaml.safe_load(m.group(1)) or {}
            body = m.group(2)
        if meta.get("draft"):
            continue
        dm = re.match(r"(\d{4}-\d{2}-\d{2})-(.+)", f.stem)
        date = str(meta.get("date") or (dm.group(1) if dm else ""))[:10]
        slug = f"{cat}-{f.stem}"
        md = markdown.Markdown(extensions=["extra", "sane_lists", "attr_list"])
        body_html = md.convert(body)
        lock = meta.get("lock")
        if lock:
            body_html = (f'<div class="locked" data-salt="{lock["salt"]}" data-iv="{lock["iv"]}" data-iter="{lock.get("iter", 310000)}" '
                         f'data-ct="{lock["data"]}"><p class="lk-ico">LOCKED</p><p>비밀번호를 아는 사람만 읽을 수 있는 글입니다.</p>'
                         '<form class="lk-form"><input type="password" autocomplete="current-password" placeholder="비밀번호" aria-label="비밀번호">'
                         '<button type="submit">열기</button></form><p class="lk-err" hidden>비밀번호가 맞지 않습니다.</p></div>')
            meta.setdefault("summary", "비밀번호가 필요한 글입니다.")
            if meta.get("hide_title"):
                meta["title"] = "잠긴 글"
        summary = meta.get("summary")
        if not summary:
            first = re.search(r"<p>(.*?)</p>", body_html, re.S)
            plain = re.sub(r"<[^>]+>", "", first.group(1) if first else body_html)
            plain = re.sub(r"\s+", " ", plain).strip()
            summary = plain[:110] + ("…" if len(plain) > 110 else "")
        posts.append({
            "cat": cat, "slug": slug, "date": date, "title": meta.get("title") or f.stem,
            "tags": meta.get("tags") or [], "cover": meta.get("cover"), "summary": summary,
            "note": meta.get("note"), "html": body_html, "pin": bool(meta.get("pin")),
            "feel": meta.get("feel"), "auto": bool(meta.get("auto")), "lock": bool(lock),
            "updated": str(meta.get("updated") or git_updated(f) or "")[:10],
        })
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts


def pinned_first(posts):
    return [p for p in posts if p["pin"]] + [p for p in posts if not p["pin"]]


def fix_paths(h, root):
    """글 안의 상대 경로(images/...)를 페이지 깊이에 맞게 고치고, 이미지만 있는 문단은 갤러리로 만든다."""
    h = re.sub(r'(src|href)="(?!https?:|/|#|mailto:|data:)([^"]+)"', lambda m: f'{m.group(1)}="{root}{m.group(2)}"', h)

    def gallery(m):
        n = len(re.findall(r"<img", m.group(1)))
        if n < 2:
            return m.group(0)
        imgs = re.sub(r'<img[^>]*src="([^"]+)"[^>]*>', lambda g: f'<a href="{g.group(1)}">{g.group(0)}</a>', m.group(1))
        return f'<p class="gallery g{min(n, 3)}">{imgs}</p>'
    h = re.sub(r"<p>((?:\s*<img[^>]*>\s*)+)</p>", gallery, h)
    h = h.replace("<img ", '<img loading="lazy" ')
    return h


# ---------- 러닝 기록 보관함 (연도 → 주 → 하루) ----------
import datetime as _dtm
DAILY_RUN = re.compile(r"\d{4}-\d{2}-\d{2}-run\d*$")
WEEKDAY = "월화수목금토일"


def is_daily_run(p):
    """하루 러닝 기록 글(YYYY-MM-DD-run.md)인지. 대회 정리 같은 글은 아니다."""
    return p["cat"] == "running" and bool(DAILY_RUN.match(p["slug"][len("running-"):]))


def _secs(t):
    parts = [int(x) for x in str(t).split(":")]
    s = 0
    for x in parts:
        s = s * 60 + x
    return s


def _hms(s):
    s = int(round(s))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _pace(s, km):
    if not km:
        return ""
    v = round(s / km)
    return f"{v // 60}'{v % 60:02d}\""


def run_facts(p):
    """글 맨 위 runfacts 칸에서 거리·시간을 읽는다."""
    km = re.search(r"<span>거리</span><b>([\d.]+)\s*km</b>", p["html"])
    tm = re.search(r"<span>시간</span><b>([\d:]+)</b>", p["html"])
    return (float(km.group(1)) if km else None), (_secs(tm.group(1)) if tm else None)


def week_id(d):
    y, w, _ = d.isocalendar()
    return f"w{y}-{w:02d}"


def run_entries(posts):
    """하루 기록 글 + data/running.json의 log를 합친다. 글이 있는 날은 글을 쓰고, 글이 없는 날은 기록만 남긴다."""
    entries = {}
    for p in posts:
        if not is_daily_run(p):
            continue
        km, s = run_facts(p)
        entries.setdefault(p["date"], []).append({"date": p["date"], "km": km, "s": s, "post": p})
    try:
        log = json.loads((ROOT / "data" / "running.json").read_text(encoding="utf-8")).get("log", [])
    except Exception:
        log = []
    for r in log:
        if r.get("date") in entries and entries[r["date"]][0].get("post"):
            for e in entries[r["date"]]:
                e["km"] = e["km"] or r.get("km")
                e["s"] = e["s"] or r.get("s")
            continue
        if (r.get("km") or 0) < 1:
            continue
        entries.setdefault(r["date"], []).append({"date": r["date"], "km": r.get("km"), "s": r.get("s"), "post": None})
    return sorted((e for es in entries.values() for e in es), key=lambda e: e["date"], reverse=True)


def run_archive(posts, root, years_meta=None):
    entries = run_entries(posts)
    if not entries:
        return '<div class="empty">아직 기록이 없습니다.</div>'
    years_meta = {y["year"]: y for y in (years_meta or [])}
    years, out = {}, []
    for e in entries:
        d = _dtm.date.fromisoformat(e["date"])
        iy, iw, _ = d.isocalendar()
        years.setdefault(iy, {}).setdefault(iw, []).append((d, e))
    first = True
    for y in sorted(years, reverse=True):
        weeks = years[y]
        n = sum(len(v) for v in weeks.values())
        km = sum((e["km"] or 0) for v in weeks.values() for _, e in v)
        ym = years_meta.get(y)
        ytot = (f'{ym["runs"]}회 · {ym["km"]:,.1f}km' if ym else f"{n}회 · {km:,.1f}km")
        out.append(f'<div class="yr" id="y{y}"><b>{y}</b><span>{ytot}</span></div>')
        for w in sorted(weeks, reverse=True):
            runs = sorted(weeks[w], key=lambda x: x[0], reverse=True)
            mon = _dtm.date.fromisocalendar(y, w, 1)
            sun = mon + _dtm.timedelta(days=6)
            rng = f"{mon.month}월 {mon.day}일 ~ " + (f"{sun.day}일" if sun.month == mon.month else f"{sun.month}월 {sun.day}일")
            wkm = sum((e["km"] or 0) for _, e in runs)
            ws = sum((e["s"] or 0) for _, e in runs)
            rows = []
            for d, e in runs:
                p = e["post"]
                day = f'<time datetime="{d.isoformat()}">{d.month}.{d.day:02d} <i>{WEEKDAY[d.weekday()]}</i></time>'
                bits = [x for x in [_pace(e["s"], e["km"]) if e["s"] else "", _hms(e["s"]) if e["s"] else ""] if x]
                if p:
                    bits += [esc(t) for t in p["tags"] if not re.match(r"^[\d.]+\s*km$", str(t))]
                    title = f'<a href="{root}posts/{p["slug"]}.html">{esc(p["title"])}</a>'
                    feel = f'<q>{esc(str(p["feel"]).split(chr(10))[0])}</q>' if p.get("feel") else ""
                    cls = ""
                else:
                    title, feel, cls = "<span>일지 없음</span>", "", ' class="plain"'
                rows.append(f'<li{cls}>{day}<div class="t">{title}<small>{" · ".join(bits)}</small>{feel}</div>'
                            f'<b class="km">{(e["km"] or 0):.2f}<u>km</u></b></li>')
            op = " open" if first else ""
            first = False
            out.append(f'<details class="wkf" id="w{y}-{w:02d}"{op}><summary><span class="wn">W{w:02d}</span>'
                       f'<span class="rng">{rng}</span><span class="tot"><b>{wkm:.1f}</b>km · {len(runs)}회'
                       f'<em> · {_hms(ws)}</em></span></summary><ul class="days">{"".join(rows)}</ul></details>')
    return "".join(out)


# ---------- 레이아웃 ----------
import hashlib as _h
ASSET_V = _h.md5(open("assets/style.css","rb").read() + open("assets/site.js","rb").read()).hexdigest()[:8]


def layout(title, body, active, root="", data_page="", desc=""):
    nav = "".join(
        f'<li><a href="{root}{c["file"]}"{" aria-current=\"page\"" if c["key"] == active else ""}>{c["label"]}</a></li>'
        for c in CATEGORIES)
    dp = f' data-page="{data_page}"' if data_page else ""
    dp += ' class="theme-base"'
    script = f'<script src="{root}assets/site.js?v={ASSET_V}"></script>' if data_page else ""
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc or '달리고, 읽고, 기록합니다. 러닝 기록과 투자일기, 연구와 일상.')}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="HAECHAN JEONG">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc or '달리고, 읽고, 기록합니다. 러닝 기록과 투자일기, 연구와 일상.')}">
<meta property="og:image" content="https://hae-mir.github.io/assets/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
{FAVICON}
<link rel="stylesheet" href="{root}assets/style.css?v={ASSET_V}">
<meta name="theme-color" content="#0e0d0c">
</head>
<body{dp}>
<script>document.documentElement.classList.add("js")</script>
<nav class="nav"><div class="wrap">
  <a class="brand" href="{root}index.html">{SITE_TITLE}</a>
  <ul>{nav}</ul>
</div></nav>
<main class="wrap">
{body}
</main>
<footer><div class="wrap">© {SITE_TITLE}</div></footer>
{script}
<script>{{
  const els = document.querySelectorAll(".reveal, main > section, .hero, .hero-xl, .band");
  els.forEach((el) => el.classList.add("reveal"));
  if (!("IntersectionObserver" in window)) {{ els.forEach((el) => el.classList.add("in")); }}
  else {{
    const io = new IntersectionObserver((es) => es.forEach((e) => {{ if (e.isIntersecting) {{ e.target.classList.add("in"); io.unobserve(e.target); }} }}), {{ threshold: 0.12 }});
    els.forEach((el) => io.observe(el));
  }}
}}</script>
</body>
</html>
"""


UNLOCK_JS = """<script>
(() => {
  const box = document.querySelector(".locked"); if (!box) return;
  const b = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const form = box.querySelector("form"), err = box.querySelector(".lk-err");
  form.addEventListener("submit", async (e) => {
    e.preventDefault(); err.hidden = true;
    const btn = form.querySelector("button"); btn.disabled = true; btn.textContent = "여는 중";
    try {
      const pw = new TextEncoder().encode(form.querySelector("input").value);
      const base = await crypto.subtle.importKey("raw", pw, "PBKDF2", false, ["deriveKey"]);
      const key = await crypto.subtle.deriveKey({ name: "PBKDF2", salt: b(box.dataset.salt), iterations: +box.dataset.iter, hash: "SHA-256" },
        base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
      const out = await crypto.subtle.decrypt({ name: "AES-GCM", iv: b(box.dataset.iv) }, key, b(box.dataset.ct));
      box.outerHTML = new TextDecoder().decode(out);
    } catch (_) { err.hidden = false; btn.disabled = false; btn.textContent = "열기"; }
  });
})();
</script>"""


def title_html(t):
    """제목이 두 줄이면 첫 줄은 큰 제목, 둘째 줄은 작은 부제로 쓴다."""
    if "\n" not in t:
        return esc(t)
    main, sub = t.split("\n", 1)
    return f'{esc(main)}<span class="subtitle">{esc(sub)}</span>'


def post_card(p, root):
    tags = "".join(f'<span class="tag">{esc(t)}</span>' for t in p["tags"])
    if p.get("pin"):
        tags = '<span class="tag pin">고정</span>' + tags
    if p.get("lock"):
        tags = '<span class="tag lock">잠금</span>' + tags
    cover = (f'<img class="thumb" src="{root}{esc(p["cover"])}" alt="" loading="lazy">' if p.get("cover") else "")
    return (f'<article class="post{" has-thumb" if cover else ""}">{cover}<div>'
            f'<div class="date">{dot(p["date"])} · {CAT[p["cat"]]["label"]} {tags}</div>'
            f'<h3><a href="{root}posts/{p["slug"]}.html">{esc(p["title"])}</a></h3>'
            f'<p>{esc(p["summary"])}</p></div></article>')


def pager(cat, page, pages, root):
    if pages <= 1:
        return ""
    def url(n):
        return f'{root}{cat["file"]}' if n == 1 else f'{root}{cat["key"]}-page-{n}.html'
    items = []
    if page > 1:
        items.append(f'<a href="{url(page - 1)}">이전</a>')
    for n in range(1, pages + 1):
        items.append(f'<span aria-current="page">{n}</span>' if n == page else f'<a href="{url(n)}">{n}</a>')
    if page < pages:
        items.append(f'<a href="{url(page + 1)}">다음</a>')
    return f'<nav class="pager">{"".join(items)}</nav>'


def posts_section(cat, posts, page, root):
    total = len(posts)
    pages = max(1, math.ceil(total / PER_PAGE))
    chunk = posts[(page - 1) * PER_PAGE: page * PER_PAGE]
    en = {"running": "Notes", "invest": "Notes", "study": "Notes", "life": "Days"}.get(cat["key"], "")
    head = f'<h2 data-en="{en}">{esc(cat["posts_title"])}</h2>'
    if not total:
        lst = '<div class="empty">아직 쓴 글이 없습니다.</div>'
    else:
        lst = "".join(post_card(p, root) for p in chunk)
    count = f'<p class="sub">글 {total}편{f" · {page}/{pages}쪽" if pages > 1 else ""}</p>' if total else ""
    return f'<section id="posts">{head}{count}{lst}{pager(cat, page, pages, root)}</section>'


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for d in ["assets", "data"]:
        shutil.copytree(ROOT / d, OUT / d)
    if (ROOT / "content" / "images").exists():
        shutil.copytree(ROOT / "content" / "images", OUT / "images")
    (OUT / ".nojekyll").write_text("")

    posts = load_posts()
    # 러닝 하루 기록은 보관함(연도 → 주)에만 두고, 글 목록에는 따로 쓴 글만 남긴다.
    by_cat = {c["key"]: pinned_first([p for p in posts if p["cat"] == c["key"] and not is_daily_run(p)]) for c in CATEGORIES}

    for c in CATEGORIES:
        cposts = by_cat[c["key"]]
        pages = max(1, math.ceil(len(cposts) / PER_PAGE))
        for page in range(1, pages + 1):
            if page == 1 and c["page"]:
                body = (ROOT / "content" / "pages" / f'{c["page"]}.html').read_text(encoding="utf-8")
            else:
                intro = c.get("intro") or ""
                en = {"study": "Study", "life": "Days"}.get(c["key"], c["label"])
                body = f'<header class="hero"><h1>{esc(en)}</h1><p>{esc(c["label"])} · {esc(intro)}</p></header><!--POSTS-->'
            if c["key"] == "about":
                daily = [p for p in posts if is_daily_run(p)]
                feed = [p for p in posts if not is_daily_run(p) or (daily and p is daily[0])]
                recent = "".join(post_card(p, "") for p in feed[:5]) or '<div class="empty">아직 글이 없습니다.</div>'
                sec_recent = f'<section class="reveal"><h2 data-en="Latest">최근 글</h2>{recent}</section>'
                body = body.replace("<!--RECENT-->", sec_recent) if "<!--RECENT-->" in body else body + sec_recent
            if c["key"] == "running" and page == 1:
                try:
                    ymeta = json.loads((ROOT / "data" / "running.json").read_text(encoding="utf-8")).get("years")
                except Exception:
                    ymeta = None
                arch = (f'<section id="log" class="archive"><h2 data-en="Journal">러닝 일지</h2>'
                        f'<p class="sub">하루 기록은 주마다 묶어 둡니다. 주를 누르면 그 주에 달린 날이 펼쳐집니다.</p>'
                        f'{run_archive(posts, "", ymeta)}</section>'
                        '<script>{const h=location.hash.slice(1),el=h&&document.getElementById(h);'
                        'if(el&&el.tagName==="DETAILS"){el.open=true;}}</script>')
                body = body.replace("<!--ARCHIVE-->", arch) if "<!--ARCHIVE-->" in body else body + arch
            if c["posts_title"]:
                sec = posts_section(c, cposts, page, "")
                body = body.replace("<!--POSTS-->", sec) if "<!--POSTS-->" in body else body + sec
            fname = c["file"] if page == 1 else f'{c["key"]}-page-{page}.html'
            # 탭 이름: 첫 화면은 이름만, 나머지는 페이지 이름을 앞에
            if c["key"] == "about" and page == 1:
                title = SITE_TITLE
            else:
                title = f'{c["label"]}' + (f" {page}쪽" if page > 1 else "") + f" · {SITE_TITLE}"
            data_page = DATA_PAGES.get(c["key"], "") if page == 1 else ""
            (OUT / fname).write_text(layout(title, body, c["key"], "", data_page), encoding="utf-8")

    # 연말 리캡: content/pages/recap-<연도>.html → recap-<연도>.html
    for f in sorted((ROOT / "content" / "pages").glob("recap-*.html")):
        y = f.stem.split("-")[1]
        (OUT / f.name).write_text(layout(f"{y} RECAP · {SITE_TITLE}", f.read_text(encoding="utf-8"), "running",
                                         desc=f"{y}년 러닝 리캡. 달린 거리, 경로, 대회 코스."), encoding="utf-8")

    (OUT / "posts").mkdir()
    for i, p in enumerate(posts):
        root = "../"
        c = CAT[p["cat"]]
        same = [q for q in posts if q["cat"] == p["cat"]]
        idx = same.index(p)
        newer = same[idx - 1] if idx > 0 else None
        older = same[idx + 1] if idx + 1 < len(same) else None
        nav = '<nav class="postnav">'
        nav += f'<a href="{older["slug"]}.html">← {esc(older["title"])}</a>' if older else "<span></span>"
        nav += f'<a href="{newer["slug"]}.html">{esc(newer["title"])} →</a>' if newer else "<span></span>"
        nav += "</nav>"
        tags = "".join(f'<span class="tag">{esc(t)}</span>' for t in p["tags"])
        note = f'<p class="note-box">{esc(p["note"])}</p>' if p.get("note") else ""
        feel = ""
        if p.get("feel"):
            paras = "".join(f"<p>{esc(x.strip())}</p>" for x in str(p["feel"]).split("\n\n") if x.strip())
            feel = f'<section class="feel"><h2>느낌</h2>{paras}</section>'
        auto = '<p class="note">기록과 분석은 COROS 데이터로 자동 작성했습니다.</p>' if p.get("auto") else ""
        disclaimer = ('<p class="disclaimer">개인 기록이며 투자 권유가 아닙니다. 투자 판단과 책임은 본인에게 있습니다.</p>'
                      if p["cat"] == "invest" else "")
        back = f'{root}{c["file"]}#posts'
        if is_daily_run(p):
            d = _dtm.date.fromisoformat(p["date"])
            back = f'{root}{c["file"]}#{week_id(d)}'
        body = (f'<article class="article"><header class="hero">'
                f'<p class="meta"><a href="{back}">{c["label"]}</a> · 작성 {dot(p["date"])}'
                + (f' · 수정 {dot(p["updated"])}' if p.get("updated") and p["updated"] > p["date"] else "")
                + f' {tags}</p>'
                f'<h1>{title_html(p["title"])}</h1></header>{note}'
                f'<div class="prose">{p["html"] if p.get("lock") else fix_paths(p["html"], root)}</div>{feel}{auto}{disclaimer}{nav}</article>'
                + (UNLOCK_JS if p.get("lock") else ""))
        (OUT / "posts" / f'{p["slug"]}.html').write_text(
            layout(f'{p["title"].replace(chr(10), " ")} · {SITE_TITLE}', body, p["cat"], root, desc=p["summary"]), encoding="utf-8")

    print(f"완료: 글 {len(posts)}편 → {OUT}")


if __name__ == "__main__":
    build()
