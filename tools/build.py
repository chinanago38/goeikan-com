#!/usr/bin/env python3
"""護衛艦.com のページを tools/content/*.html から生成する。
ファイル名 <dir>__<slug>.html → /<dir>/<slug>/、<dir>__index.html → /<dir>/、<name>.html → /<name>/、index.html → /
1行目 title、2行目 description、3行目以降 本文（h1・p.updated・h2 …・section.sources）。"""
import glob, html, os, re, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = "https://xn--ef1ay5jhyc.com"
CSS_VER = "20261129a"
# GA4（このサイトの登録・2026-12-14 台帳237）
GA = """<script async src="https://www.googletagmanager.com/gtag/js?id=G-1DVBFKPTV2"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-1DVBFKPTV2');</script>"""
AD = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-1061443138303693" crossorigin="anonymous"></script>'
NAV = [("一般公開", "/koukai/"), ("護衛艦", "/kan/"), ("海戦", "/kaisen/"), ("戦艦", "/senkan/"), ("空母", "/kubo/"), ("潜水艦", "/sensuikan/"), ("人物", "/jinbutsu/")]
SECTION_NAME = {"kaisen": ("海戦", "/kaisen/"), "senkan": ("戦艦", "/senkan/"), "kubo": ("空母", "/kubo/"), "sensuikan": ("潜水艦", "/sensuikan/"), "jinbutsu": ("人物", "/jinbutsu/"),
                "kan": ("護衛艦", "/kan/"), "koukai": ("一般公開", "/koukai/"), "minato": ("港", "/minato/")}

def esc(s): return html.escape(s, quote=True)
def strip(s): return re.sub(r"<[^>]+>", "", s).strip()

def url_of(fname):
    b = os.path.basename(fname)[:-5]
    if b == "index": return "/"
    if "__" in b:
        d, s = b.split("__", 1)
        return f"/{d}/" if s == "index" else f"/{d}/{s}/"
    return f"/{b}/"

def wrap_tables(s):
    return re.sub(r"(?<!<div class=\"table-wrap\">)(<table\b.*?</table>)", r'<div class="table-wrap">\1</div>', s, flags=re.S)

def blockify(body):
    tail = ""
    k = body.find('<section class="sources">')
    if k >= 0:
        tail = body[k:].replace('<section class="sources">', '<section class="sources block">', 1)
        body = body[:k]
    out = []
    for p in re.split(r"(?=<h2[ >])", body):
        if not p.strip(): continue
        if p.lstrip().startswith("<h2"): out.append(f'<section class="block">{p.rstrip()}</section>\n')
        elif strip(p): out.append(f'<div class="block lead-block">{p.strip()}</div>\n')
    return "".join(out) + tail

def load_photos():
    photos = {}
    f = os.path.join(ROOT, "tools", "photos", "commons.tsv")
    if not os.path.exists(f): return photos
    for line in open(f, encoding="utf-8").read().splitlines()[1:]:
        c = line.split("\t")
        if len(c) < 7 or not re.match(r"https://(upload|thumb)\.wikimedia\.org/", c[1]): continue
        c[1] = c[1].split("?")[0]
        a = re.sub(r"^No machine-readable author provided\.\s*(.+?) assumed.*$", r"\1", c[3])
        a = re.sub(r"\s*\(talk\).*$", "", a).strip()
        if re.search(r"unknown author", a, re.I): a = ""
        if not a or a == "不明":
            if "public domain" not in c[4].lower() and "cc0" not in c[4].lower(): continue
            a = "作者不明"
        c[3] = a
        photos[c[0].strip()] = c
    return photos

PHOTOS = None
# 自分の写真がないページは、関係の深いページの写真を「参考」と明記して使う
FALLBACK = {"/kan/kumano/": ("/kan/mogami/", "（参考）同型艦もがみ"), "/kan/mikuma/": ("/kan/mogami/", "（参考）同型艦もがみ"),
            "/kan/noshiro/": ("/kan/mogami/", "（参考）同型艦もがみ"), "/kaisen/": ("/kaisen/nihonkai/", ""),
            "/jinbutsu/": ("/jinbutsu/togo/", ""), "/minato/": ("/minato/yokosuka/", ""), "/namae/": ("/kan/kaga/", "（参考）護衛艦かが"),
            "/mirareru/": ("/koukai/", "")}
def photo_for(url):
    global PHOTOS
    if PHOTOS is None: PHOTOS = load_photos()
    if url in PHOTOS: return PHOTOS[url]
    if url in FALLBACK and FALLBACK[url][0] in PHOTOS:
        r = list(PHOTOS[FALLBACK[url][0]])
        if FALLBACK[url][1]: r[6] = FALLBACK[url][1]
        return r
    return None

def photo_html(url):
    global PHOTOS
    if PHOTOS is None: PHOTOS = load_photos()
    if url not in PHOTOS: return ""
    _, src, page, author, lic, lic_url, alt = PHOTOS[url][:7]
    lic_html = f'<a href="{esc(lic_url)}" rel="noopener license" target="_blank">{esc(lic)}</a>' if lic_url.startswith("http") else esc(lic)
    return (f'<figure class="photo"><img src="{esc(src)}" alt="{esc(alt)}" loading="lazy" decoding="async">'
            f'<figcaption>{esc(alt)}　写真：{esc(author)} / {lic_html}（<a href="{esc(page)}" rel="noopener" target="_blank">Wikimedia Commons</a>）</figcaption></figure>\n')

def read_body(name):
    f = os.path.join(ROOT, "tools", "content", name)
    return open(f, encoding="utf-8").read().split("\n", 2)[2] if os.path.exists(f) else ""

def table_rows(body, n=0):
    t = re.findall(r"<table.*?</table>", body, re.S)
    rows = []
    for tb in t[n:n + 1] if n >= 0 else t:
        for tr in re.findall(r"<tr>(.*?)</tr>", tb, re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if tds: rows.append(tds)
    return rows

def href_of(cell):
    m = re.search(r'href="(/[^"]+)"', cell)
    return m.group(1) if m else None

def fig_kaisen(url):
    body = read_body("kaisen__index.html")
    items = []
    for tb in range(2):
        for r in table_rows(body, tb):
            y = re.search(r"(1[89]\d\d)", strip(r[0]))
            if y: items.append((y.group(1), strip(r[1]), href_of(r[1])))
    if not items: return ""
    lis = "".join(f'<li class="{"me" if h == url else ""}"><span class="y">{y}</span>'
                  + (f'<a href="{h}">{esc(n)}</a>' if h and h != url else f'<span>{esc(n)}</span>') + "</li>" for y, n, h in items)
    return f'<figure class="figure"><ol class="tl">{lis}</ol><figcaption>近代日本の主な海戦の年表（色のついた行がこのページの海戦）</figcaption></figure>\n'

def fig_senkan(url, src="senkan__index.html", col=5, label="戦艦12隻", link="戦艦一覧"):
    if not os.path.exists(os.path.join(ROOT, "tools", "content", src)): return ""
    rows = table_rows(read_body(src), 0)
    by = {}
    for r in rows:
        if len(r) <= col: continue
        y = re.search(r"(19\d\d)", strip(r[col]))
        nc = next((c for c in r if "href" in c), r[1])
        if y: by.setdefault(y.group(1), []).append((strip(nc), href_of(nc)))
    if not by: return ""
    cols = ""
    for y in sorted(by):
        ships = "".join((f'<span class="ship me">{esc(n)}</span>' if h == url else
                         f'<a class="ship" href="{h}">{esc(n)}</a>' if h and os.path.exists(os.path.join(ROOT, h.strip("/"), "index.html")) else
                         f'<span class="ship">{esc(n)}</span>') for n, h in by[y])
        cols += f'<div class="yr"><b>{y}年</b>{ships}</div>'
    return f'<figure class="figure"><div class="fate">{cols}</div><figcaption>旧日本海軍の{label}の最期の年（色のついたものがこのページの艦）。資料：当サイトの{link}</figcaption></figure>\n'

def fig_jinbutsu(url):
    rows = table_rows(read_body("jinbutsu__index.html"), 0)
    lo, hi = 1840, 1950
    bars = ""
    for r in rows:
        ys = re.findall(r"(1[89]\d\d)年", strip(r[1]))
        if len(ys) < 2: continue
        a, b = int(ys[0]), int(ys[-1]); h = href_of(r[0])
        left = (a - lo) / (hi - lo) * 100; w = (b - a) / (hi - lo) * 100
        bars += (f'<div class="life{" me" if h == url else ""}"><span class="name">{esc(strip(r[0]))}</span>'
                 f'<span class="track"><span class="span" style="left:{left:.1f}%;width:{w:.1f}%">{a}–{b}</span></span></div>')
    marks = "".join(f'<span class="m" style="left:{(y - lo) / (hi - lo) * 100:.1f}%">{y}</span>' for y in (1850, 1900, 1950))
    ev = "".join(f'<span class="ev" style="left:{(y - lo) / (hi - lo) * 100:.1f}%;top:{tp}px">▲{t}</span>' for y, t, tp in ((1894, "日清戦争", 20), (1904, "日露戦争", 34), (1941, "太平洋戦争", 20)))
    return f'<figure class="figure"><div class="lives">{bars}<div class="axis">{marks}{ev}</div></div><figcaption>海軍の人物の生きた時代（色のついた行がこのページの人物）</figcaption></figure>\n'

def hero_chips(body):
    t = re.search(r"<table.*?</table>", body, re.S)
    if not t: return ""
    chips = []
    for th, td in re.findall(r"<th>([^<]*)</th>\s*<td[^>]*>(.*?)</td>", t.group(0), re.S):
        if th in ("日時", "場所", "竣工", "造船所", "建造所", "生年月日", "没年月日", "出身", "結果", "所在地", "母港", "艦番号", "就役"):
            v = strip(td)
            v = re.sub(r"（.*?）", "", v)
            if 1 < len(v) <= 26 and "未確認" not in v and v != "—":
                chips.append(f'<span class="chip">{esc(th)} <b>{esc(v)}</b></span>')
        if len(chips) >= 3: break
    return f'<div class="chips">{"".join(chips)}</div>' if chips else ""

def related_cards(url):
    seg = url.strip("/").split("/")
    if not seg[0] or seg[0] not in SECTION_NAME: return ""
    d = seg[0]
    cards = []
    for f in sorted(glob.glob(os.path.join(ROOT, "tools", "content", f"{d}__*.html"))):
        u = url_of(f)
        if u == url: continue
        if '<section class="sources">' not in open(f, encoding="utf-8").read(): continue
        b = open(f, encoding="utf-8").read().split("\n", 2)
        m = re.search(r"<h1>(.*?)</h1>", b[2], re.S)
        dm = re.search(r'content="([^"]*)"', b[1]); dtext = html.unescape(dm.group(1)) if dm else strip(b[1])
        cards.append(f'<a class="card" href="{u}"><strong>{esc(strip(m.group(1)) if m else u)}</strong><small>{esc(dtext[:60])}…</small></a>')
    if not cards: return ""
    return f'<h2>{SECTION_NAME[d][0]}のほかのページ</h2><div class="cards">{"".join(cards[:9])}</div>\n'

def figure_for(url):
    if url.startswith("/kaisen/"): return fig_kaisen(url)
    if url.startswith("/senkan/"): return fig_senkan(url)
    if url == "/sensuikan/" or (url.startswith("/sensuikan/") and re.match(r"/sensuikan/i\d+/", url)): return fig_senkan(url, "sensuikan__index.html", 3, "潜水艦（主な艦）", "潜水艦のページ")
    if url.startswith("/kubo/"): return fig_senkan(url, "kubo__index.html", 3, "空母", "空母一覧")
    if url.startswith("/jinbutsu/"): return fig_jinbutsu(url)
    return ""

GALLERY = None
def gallery_for(url, hero_src):
    global GALLERY
    if GALLERY is None:
        GALLERY = {}
        p = os.path.join(ROOT, "tools", "photos", "gallery.tsv")
        if os.path.exists(p):
            for l in open(p, encoding="utf-8").read().splitlines()[1:]:
                r = l.split("\t")
                if len(r) >= 7 and r[5]: GALLERY.setdefault(r[0], []).append(r)
    items = [r for r in GALLERY.get(url, []) if r[2] != hero_src]
    if len(items) < 2: return ""
    figs = "".join(
        f'<figure><a href="{esc(r[3])}" target="_blank" rel="noopener"><img src="{esc(r[2])}" alt="{esc((r[1] + "見た" if r[1] else "") + "艦の写真")}" loading="lazy" decoding="async"></a>'
        f'<figcaption>{"<b>" + esc(r[1]) + "</b> " if r[1] else ""}{esc(r[4][:60])} / '
        f'{"<a href=" + chr(34) + esc(r[6]) + chr(34) + " target=_blank rel=" + chr(34) + "noopener license" + chr(34) + ">" + esc(r[5]) + "</a>" if r[6] else esc(r[5])}</figcaption></figure>'
        for r in items[:6])
    return (f'<section class="block"><h2>写真ギャラリー</h2><div class="gallery">{figs}</div>'
            f'<p class="note">写真はWikimedia Commonsの自由ライセンス画像です。クリックすると撮影者・ライセンスの詳細ページが開きます。角度の表記は画像の説明文から判定したもので、表記のない写真もあります。</p></section>\n')

def insert_after_first_section(main, fig):
    if not fig: return main
    i = main.find("</section>")
    title = "年表で見る" if "tl" in fig else ("図で見る" if "fate" in fig else "生きた時代を図で見る")
    fig = f'<section class="block"><h2>{title}</h2>{fig}</section>\n'
    return main[:i + 10] + "\n" + fig + main[i + 10:] if i >= 0 else main + fig

SHIPS = {"いずも":"izumo","かが":"kaga","ひゅうが":"hyuga","いせ":"ise","まや":"maya","はぐろ":"haguro","あたご":"atago","あしがら":"ashigara",
 "こんごう":"kongo","きりしま":"kirishima","みょうこう":"myoko","ちょうかい":"chokai","あさひ":"asahi","しらぬい":"shiranui","あきづき":"akizuki",
 "てるづき":"teruzuki","すずつき":"suzutsuki","ふゆづき":"fuyuzuki","たかなみ":"takanami","おおなみ":"onami","まきなみ":"makinami","さざなみ":"sazanami",
 "すずなみ":"suzunami","むらさめ":"murasame","はるさめ":"harusame","ゆうだち":"yudachi","きりさめ":"kirisame","いなづま":"inazuma","さみだれ":"samidare",
 "いかづち":"ikazuchi","あけぼの":"akebono","ありあけ":"ariake","あまぎり":"amagiri","ゆうぎり":"yugiri","うみぎり":"umigiri","さわぎり":"sawagiri",
 "せとぎり":"setogiri","はまぎり":"hamagiri","もがみ":"mogami","くまの":"kumano","のしろ":"noshiro","みくま":"mikuma","やはぎ":"yahagi","あがの":"agano",
 "によど":"niyodo","ゆうべつ":"yubetsu","なとり":"natori","ながら":"nagara","あぶくま":"abukuma","とね":"tone","じんつう":"jintsu","せんだい":"sendai",
 "おおよど":"oyodo","ちくま":"chikuma"}

def link_ships(url, body):
    if url != "/kan/": return body
    def rep(m):
        n = m.group(1); sl = SHIPS.get(n)
        if sl and complete(f"kan__{sl}.html"):
            return f'<td><a href="/kan/{sl}/">{n}</a></td>'
        return m.group(0)
    return re.sub(r"<td>([ぁ-ん]+)</td>", rep, body)

def top_hero(body):
    global PHOTOS
    if PHOTOS is None: PHOTOS = load_photos()
    ph = PHOTOS.get("/kan/izumo/")
    bg = f' style="background-image:linear-gradient(180deg,rgba(6,22,44,.55),rgba(6,22,44,.85)),url({esc(ph[1])})"' if ph else ""
    credit = (f'<p class="credit">写真：護衛艦「いずも」 {esc(ph[3])} / <a href="{esc(ph[5])}" rel="noopener license" target="_blank">{esc(ph[4])}</a>'
              f'（<a href="{esc(ph[2])}" rel="noopener" target="_blank">Wikimedia Commons</a>）</p>') if ph else ""
    n_kan = len(glob.glob(os.path.join(ROOT, "tools", "content", "kan__*.html"))) - 1
    stats = [("54隻", "現役の護衛艦", "/kan/"), ("4", "地方総監部と大湊", "/minato/"), (str(len(glob.glob(os.path.join(ROOT, "tools", "content", "kaisen__*.html"))) - 1), "海戦の解説", "/kaisen/"), ("12隻", "旧海軍の戦艦", "/senkan/")]
    st = "".join(f'<a class="stat" href="{u}"><b>{v}</b><small>{t}</small></a>' for v, t, u in stats)
    return (f'<section class="tophero"{bg}><div class="inner"><p class="kicker">海上自衛隊の護衛艦と、日本の海の歴史</p>'
            f'<h1>護衛艦の一般公開と<br>海の歴史ガイド</h1><figure class="cn3d-hero" style="margin:12px 0 16px"><img src="/assets/cn3d-hero-20261205-1280.webp" srcset="/assets/cn3d-hero-20261205-640.webp 640w, /assets/cn3d-hero-20261205-1280.webp 1280w" sizes="(max-width:760px) 100vw, 760px" width="1280" height="720" alt="港の岸壁に停泊する灰色の護衛艦の前に並ぶ3Dのちんあなご2匹（AIで生成したイメージ）" fetchpriority="high" style="display:block;width:100%;height:auto;border-radius:14px"><figcaption style="font-size:12px;opacity:.75;margin-top:4px">イメージ（AIで生成）</figcaption></figure><p class="lead">全国の艦艇公開の予定、現役の護衛艦の1隻ずつのガイド、日本海海戦から坊ノ岬沖まで。公的な資料だけで作るガイドです。</p>'
            f'<div class="stats">{st}</div><div class="cta"><a class="btn" href="/koukai/">一般公開カレンダー</a><a class="btn ghost" href="/kan/">護衛艦一覧</a></div></div>{credit}</section>\n')

def ul_to_cards(main):
    def rep(m):
        items = re.findall(r'<li><a href="([^"]+)">(.*?)</a>(?:：|・)?(.*?)</li>', m.group(0), re.S)
        if not items or len(items) < 3: return m.group(0)
        return '<div class="cards">' + "".join(f'<a class="card" href="{u}"><strong>{strip(t)}</strong><small>{strip(d)}</small></a>' for u, t, d in items) + "</div>"
    return re.sub(r"<ul>(?:\s*<li><a href=.*?</li>)+\s*</ul>", rep, main, flags=re.S)

def complete(name):
    f = os.path.join(ROOT, "tools", "content", name)
    return os.path.exists(f) and '<section class="sources">' in open(f, encoding="utf-8").read()

def unlink_missing(body):
    def rep(m):
        d, sl = m.group(1), m.group(2)
        return m.group(0) if complete(f"{d}__{sl}.html") else m.group(3)
    return re.sub(r'<a href="/(kan|kaisen|senkan|kubo|sensuikan|jinbutsu|minato)/([a-z0-9]+)/"[^>]*>(.*?)</a>', rep, body)

def render(url, title, desc, body):
    body = unlink_missing(link_ships(url, body))
    m = re.search(r"<h1>(.*?)</h1>\s*(<p class=\"updated\">.*?</p>)?", body, re.S)
    hero = ""
    if m:
        body = body[:m.start()] + body[m.end():]
        global PHOTOS
        if PHOTOS is None: PHOTOS = load_photos()
        ph = photo_for(url)
        if ph:
            credit = (f'<p class="credit">写真：{esc(ph[6])} {esc(ph[3])} / <a href="{esc(ph[5])}" rel="noopener license" target="_blank">{esc(ph[4])}</a>'
                      f'（<a href="{esc(ph[2])}" rel="noopener" target="_blank">Wikimedia Commons</a>）</p>')
            hero = (f'<div class="page-hero photo-hero" style="background-image:linear-gradient(180deg,rgba(6,22,44,.35),rgba(6,22,44,.88)),url({esc(ph[1])})">'
                    f'<h1>{m.group(1)}</h1>{m.group(2) or ""}{hero_chips(body)}{credit}</div>\n')
        else:
            hero = f'<div class="page-hero"><h1>{m.group(1)}</h1>{m.group(2) or ""}{hero_chips(body)}</div>\n'
    k = body.find('<section class="sources">')
    rel = related_cards(url)
    body = (body[:k] + rel + body[k:]) if k >= 0 else body + rel
    gal = gallery_for(url, PHOTOS.get(url, [None, None])[1] if PHOTOS else None)
    crumbs = [("護衛艦.com", "/")]
    seg = url.strip("/").split("/")
    if url != "/":
        if len(seg) == 2 and seg[0] in SECTION_NAME: crumbs.append(SECTION_NAME[seg[0]])
        crumbs.append((strip(m.group(1)) if m else title, None))
    crumb = " › ".join(f'<a href="{u}">{esc(t)}</a>' if u else esc(t) for t, u in crumbs)
    if url == "/":
        hero = top_hero(body)
    body = ul_to_cards(body)
    main = (f'  <div class="crumb">{crumb}</div>\n' if url != "/" else "") + hero + insert_after_first_section(blockify(wrap_tables(body)), figure_for(url))
    if gal:
        j = main.find('<section class="sources block">')
        main = main[:j] + gal + main[j:] if j >= 0 else main + gal
    nav = "".join(f'<a href="{u}">{t}</a>' for t, u in NAV if os.path.exists(os.path.join(ROOT, u.strip("/"), "index.html")) or u == "/koukai/")
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{DOMAIN}{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{'website' if url == '/' else 'article'}">
<meta property="og:url" content="{DOMAIN}{url}">
<link rel="stylesheet" href="/assets/style.css?v={CSS_VER}">
{AD}
{GA}
</head>
<body>
<header class="site"><div class="wrap">
  <a class="logo" href="/">護衛艦<span>.com</span></a>
  <nav class="global">{nav}</nav>
</div></header>

<main><div class="wrap">
{main}</div></main>

<footer class="site"><div class="wrap foot"><div class="ft">
  <p>護衛艦.com は、護衛艦の一般公開や海の歴史をまとめた情報サイトです。防衛省・海上自衛隊とは関係のない、ちんあなご編集部のサイトです。</p>
  <p>{" ・ ".join(f'<a href="{u}">{t}</a>' for t, u in [("トップ", "/")] + NAV)}</p>
  <p><a href="/operator/">運営者情報</a> ・ <a href="/editorial-policy/">編集方針</a> ・ <a href="/contact/">お問い合わせ</a> ・ <a href="/privacy/">プライバシーポリシー</a> ・ <a href="/disclaimer/">免責事項</a></p>
  <p>© 2026 護衛艦.com</p>
</div><a class="mark-top" href="/" aria-label="トップへ" style="display:block;flex:none;margin:0;padding:0;border:0;background:none;line-height:0"><img class="mark" src="/assets/chinanago-mark.webp" width="80" height="80" alt="ちんあなご編集部のマーク" loading="lazy" decoding="async"></a></div></footer>
</body>
</html>
"""

def main():
    urls = []
    for f in sorted(glob.glob(os.path.join(ROOT, "tools", "content", "*.html"))):
        lines = open(f, encoding="utf-8").read().split("\n", 2)
        if len(lines) < 3 or '<section class="sources">' not in lines[2] or not lines[2].rstrip().endswith("</section>"): continue
        url = url_of(f)
        out = os.path.join(ROOT, url.strip("/"), "index.html") if url != "/" else os.path.join(ROOT, "index.html")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        title = strip(lines[0])
        dm = re.search(r'content="([^"]*)"', lines[1])
        desc = html.unescape(dm.group(1)) if dm else strip(lines[1])
        open(out, "w", encoding="utf-8").write(render(url, html.unescape(title), desc, lines[2]))
        urls.append(url)
    today = datetime.date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"  <url><loc>{DOMAIN}{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    open(os.path.join(ROOT, "sitemap.xml"), "w").write("\n".join(sm) + "\n")
    open(os.path.join(ROOT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}/sitemap.xml\n")
    print("pages", len(urls))

if __name__ == "__main__":
    main()

if __name__ == "__main__":
    # 2026-12-23 見えるパンくず（class="pkz"）と構造化データ（id="pkz-ld"）を、作り直したページに git の HEAD の版から写す（消さない）。node が無い時は飛ばす
    import os as _os, subprocess as _sp, shutil as _sh
    if _sh.which("node"): _sp.run(["node", "-e", "require('./tools/pkz-keep.js').fromGit(process.cwd(), '.')"], cwd=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), check=False)
