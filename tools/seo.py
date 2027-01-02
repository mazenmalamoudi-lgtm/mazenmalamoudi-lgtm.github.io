#!/usr/bin/env python3
"""Leewan SEO pass. Idempotent: safe to run after every site regeneration.

Adds canonical/Open Graph/Twitter/JSON-LD tags, better meta descriptions,
one <h1> per page, image dimensions, related-design links, sitemap.xml
(with image entries) and robots.txt.

Usage: python3 tools/seo.py   (run from the repo root)
"""
import datetime, html, json, os, re, glob

SITE = "https://leewanhomedecor.com"
NAME = "ليوان"
FULL_NAME = "ليوان | ديكور وتنسيق منزلي"
IMG_W, IMG_H = 700, 1050
TODAY = datetime.date.today().isoformat()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

STATIC_DESC = {
    "about.html": "تعرّف على ليوان: مشروع سعودي يجمع أفكار ديكور كاملة لكل غرف البيت، بقطع حقيقية متوفرة في أمازون السعودية.",
    "contact.html": "تواصل مع فريق ليوان لأي استفسار عن تصاميم الديكور أو القطع المقترحة.",
    "privacy.html": "سياسة الخصوصية لموقع ليوان: كيف نتعامل مع بياناتك وروابط شركاء أمازون.",
    "design-my-room.html": "ارفع صورة غرفتك ونرسل لك تصميماً مقترحاً بقطع حقيقية من أمازون السعودية، مع رابط كل قطعة.",
}
HOME_DESC = ("أفكار ديكور كاملة لكل غرف البيت: مجالس، صالات، غرف نوم، مطابخ، حمامات وغرف أطفال. "
             "شوف التصميم واطلب كل قطعة فيه من أمازون السعودية.")

SEO_START, SEO_END = "<!--seo-->", "<!--/seo-->"
REL_START, REL_END = "<!--related-->", "<!--/related-->"


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def is_redirect(s):
    return 'http-equiv="refresh"' in s


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def page_title(s):
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    return text(m.group(1)) if m else NAME


def clip(s, n=158):
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0].rstrip("،,.:؛-–")
    return cut + "…"


def url_for(path):
    return SITE + "/" if path == "index.html" else f"{SITE}/{path}"


# ---------- collect design + category data ----------
designs = {}  # slug path -> {title, img, items}
for p in sorted(glob.glob("r/*.html")):
    s = read(p)
    if is_redirect(s):
        continue
    m = re.search(r"<h[12]>(.*?)</h[12]>", s[s.find("<main>"):], re.S)
    title = text(m.group(1)) if m else page_title(s).split("|")[0].strip()
    img = re.search(r'<div class="hero"><div>(?:<picture data-webp><source [^>]*>)?<img[^>]*src="\.\./(img/[^"]+)"', s)
    items = [re.sub(r"^\d+\s*", "", text(h)) for h in re.findall(r"<h3>(.*?)</h3>", s, re.S)]
    designs[p] = {"title": title, "img": img.group(1) if img else None, "items": items}

categories = {}  # c/x.html -> {name, members:[r/..]}
for p in sorted(glob.glob("c/*.html")):
    s = read(p)
    m = re.search(r"<main><h[12]>(.*?)</h[12]>", s, re.S)
    name = text(m.group(1)) if m else page_title(s).split("|")[0].strip()
    members = ["r/" + x for x in re.findall(r'href="\.\./r/([^"]+)"', s)]
    categories[p] = {"name": name, "members": [x for x in members if x in designs]}

design_cat = {}
for c, d in categories.items():
    for r in d["members"]:
        design_cat.setdefault(r, c)


# ---------- head tags ----------
def head_block(path, title, desc, image, kind, jsonld):
    u = url_for(path)
    img_url = f"{SITE}/{image}" if image else None
    tags = [
        f'<link rel="canonical" href="{u}">',
        f'<meta property="og:site_name" content="{FULL_NAME}">',
        '<meta property="og:locale" content="ar_SA">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:title" content="{html.escape(title)}">',
        f'<meta property="og:description" content="{html.escape(desc)}">',
        f'<meta property="og:url" content="{u}">',
        '<meta name="robots" content="index,follow,max-image-preview:large">',
        '<meta name="theme-color" content="#3b2a1a">',
    ]
    if img_url:
        tags += [
            f'<meta property="og:image" content="{img_url}">',
            f'<meta property="og:image:width" content="{IMG_W}">',
            f'<meta property="og:image:height" content="{IMG_H}">',
            '<meta name="twitter:card" content="summary_large_image">',
            f'<meta name="twitter:image" content="{img_url}">',
        ]
    else:
        tags.append('<meta name="twitter:card" content="summary">')
    tags += [
        f'<meta name="twitter:title" content="{html.escape(title)}">',
        f'<meta name="twitter:description" content="{html.escape(desc)}">',
    ]
    for obj in jsonld:
        tags.append('<script type="application/ld+json">' +
                    json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "</script>")
    return SEO_START + "".join(tags) + SEO_END


def breadcrumbs(chain):
    return {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": url_for(p)}
            for i, (n, p) in enumerate(chain)
        ],
    }


def set_head(s, block, desc):
    s = re.sub(re.escape(SEO_START) + ".*?" + re.escape(SEO_END), "", s, flags=re.S)
    # drop any stray canonical left by the generator so there is exactly one
    s = re.sub(r'<link rel="canonical"[^>]*>', "", s)
    if re.search(r'<meta name="description"[^>]*>', s):
        s = re.sub(r'<meta name="description"[^>]*>',
                   f'<meta name="description" content="{html.escape(desc)}">', s, count=1)
    else:
        s = s.replace("</title>", f'</title><meta name="description" content="{html.escape(desc)}">', 1)
    return s.replace("</head>", block + "</head>", 1)


def demote_logo(s):
    """Site name in header becomes a styled div so each page has one real <h1>."""
    s = s.replace("<h1>ليوان | ديكور وتنسيق منزلي</h1>",
                  '<div class="logo">ليوان | ديكور وتنسيق منزلي</div>')
    if ".logo{" not in s:
        s = s.replace("</style>",
                      "header .logo{margin:0;font-size:26px;font-weight:700}"
                      "main h1{font-size:1.5em;margin:.83em 0}</style>", 1)
    return s


def promote_main_heading(s):
    i = s.find("<main>")
    if i < 0 or re.search(r"<h1>", s[i:]):
        return s
    tail = re.sub(r"<h2>(.*?)</h2>", r"<h1>\1</h1>", s[i:], count=1, flags=re.S)
    return s[:i] + tail


def size_images(s, lazy_from=0):
    """Add width/height (stops layout shift); keep the first images eager for LCP."""
    n = [0]

    def fix(m):
        tag = m.group(0)
        if "/img/" not in tag and 'src="img/' not in tag:
            return tag
        k = n[0]; n[0] += 1
        if "width=" not in tag:
            tag = tag.replace("<img ", f'<img width="{IMG_W}" height="{IMG_H}" ', 1)
        if k < lazy_from:
            tag = tag.replace(' loading="lazy"', "")
            if "fetchpriority" not in tag and k == 0:
                tag = tag.replace("<img ", '<img fetchpriority="high" ', 1)
        elif "loading=" not in tag:
            tag = tag.replace("<img ", '<img loading="lazy" ', 1)
        return tag

    s = re.sub(r"<img [^>]*>", fix, s)
    if "img{max-width:100%;height:auto}" not in s:
        s = s.replace("<style>", "<style>img{max-width:100%;height:auto}", 1)
    return s


def related_block(path):
    c = design_cat.get(path)
    if not c:
        return ""
    others = [r for r in categories[c]["members"] if r != path]
    if not others:
        return ""
    # rotate so each page links to different neighbours
    k = categories[c]["members"].index(path)
    picks = (others[k:] + others[:k])[:4]
    cards = "".join(
        f'<a class="card" href="../{r}"><img loading="lazy" width="{IMG_W}" height="{IMG_H}" '
        f'src="../{designs[r]["img"]}" alt="{html.escape(designs[r]["title"])}">'
        f'<div>{html.escape(designs[r]["title"])}</div></a>'
        for r in picks if designs[r]["img"])
    name = categories[c]["name"]
    return (f'{REL_START}<section class="related"><h2>تصاميم مشابهة</h2>'
            f'<div class="grid">{cards}</div>'
            f'<p><a href="../{c}">كل أفكار {html.escape(name)} ←</a></p></section>{REL_END}')


def set_related(s, block):
    s = re.sub(re.escape(REL_START) + ".*?" + re.escape(REL_END), "", s, flags=re.S)
    if block:
        s = s.replace("</main>", block + "</main>", 1)
        s = s.replace(".related{margin-top:28px}.related h2{font-size:20px}", "")
        if ".related .grid{" not in s:
            s = s.replace("</style>", ".related{margin-top:28px}.related h2{font-size:20px}"
                          ".related .grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}"
                          "@media(min-width:720px){.related .grid{grid-template-columns:repeat(4,minmax(0,1fr))}}"
                          ".related .card div{font-size:13px}</style>", 1)
    return s


# ---------- per-page processing ----------
pages = []  # (path, image list) for sitemap

for path in ["index.html", *sorted(STATIC_DESC)]:
    if not os.path.exists(path):
        continue
    s = read(path)
    title = page_title(s)
    if path == "index.html":
        desc = HOME_DESC
        jsonld = [
            {"@context": "https://schema.org", "@type": "WebSite", "name": FULL_NAME,
             "alternateName": "Leewan Home Decor", "url": SITE + "/", "inLanguage": "ar"},
            {"@context": "https://schema.org", "@type": "Organization", "name": "Leewan Home Decor",
             "url": SITE + "/",
             "sameAs": ["https://www.tiktok.com/@leewan.home.decor",
                        "https://www.pinterest.com/leewanhomedecor/"]},
        ]
        first = re.search(r'src="(img/[^"]+)"', s)
        image = first.group(1) if first else None
        s = set_head(s, head_block(path, title, desc, image, "website", jsonld), desc)
        s = size_images(s, lazy_from=2)
        imgs = re.findall(r'src="(img/[^"]+)"', s)
    else:
        desc = STATIC_DESC[path]
        s = set_head(s, head_block(path, title, desc, None, "website",
                                   [breadcrumbs([(NAME, "index.html"), (title.split("|")[0].strip(), path)])]), desc)
        s = demote_logo(s)
        s = promote_main_heading(s)
        imgs = []
    write(path, s)
    pages.append((path, imgs))

CUSTOM_CAT = {
    "c/ramadan.html": ("زينة رمضان للبيت ٢٠٢٧: أفكار لكل ركن وقطع جاهزة من أمازون | ليوان",
                       "زينة رمضان وديكور رمضان للبيت: خطة ركن بركن (المدخل، المجلس، السفرة، ركن الصلاة، الحوش) وقائمة مشتريات، بقطع حقيقية من أمازون السعودية."),
    "c/dining.html": ("ديكور غرفة الطعام من أمازون السعودية: أفكار ومقاسات | ليوان",
                      "أفكار ديكور غرفة طعام وسفرة كاملة بقطعها من أمازون السعودية، مع دليل مقاسات الطاولة لـ٤ و٦ و٨ أشخاص والكراسي والإضاءة والسجادة."),
    "c/majlis.html": ("ديكور مجالس وصالات مودرن: أفكار كاملة من أمازون | ليوان",
                      "أفكار ديكور مجالس وصالونات وصالات استقبال مودرن ونجدية وعربية، كل فكرة بقطعها الحقيقية وروابطها من أمازون السعودية."),
    "c/outdoor.html": ("جلسات خارجية وجلسات شتوية للحوش والسطح والبلكونة من أمازون | ليوان",
                       "أفكار جلسات خارجية وجلسات شتوية للحوش والسطح والبلكونة: مواقد نار، سجاد خارجي، وسائد أرضية وإضاءة دافية، كل جلسة بروابط قطعها من أمازون السعودية مع نصائح السلامة."),
    "c/office.html": ("تصاميم مكاتب منزلية من أمازون: أفكار ومقاسات للعمل والدراسة | ليوان",
                      "تصاميم مكاتب منزلية كاملة بقطعها من أمازون السعودية: مكتب عمل من البيت، ركن مكتب صغير للشقق، وركن دراسة للأولاد، مع دليل مقاسات المكتب والكرسي والإضاءة."),
    "c/ramadan-majlis.html": ("جلسة رمضانية ومجلس رمضان: أفكار كاملة من أمازون | ليوان",
                              "أفكار جلسة رمضانية ومجلس رمضان: جلسات أرضية للسهرة، مجالس للعزايم وجلسة حوش، كل فكرة بقطعها وروابطها من أمازون السعودية."),
    "c/ramadan-sofra.html": ("سفرة رمضان: أفكار سفرة الفطور وطاولة العزايم من أمازون | ليوان",
                             "أفكار سفرة رمضان وسفرة فطور أرضية وطاولة عزايم كاملة بقطعها من أمازون السعودية، مع نصائح المقاسات والمفرش والإضاءة."),
    "c/ramadan-lanterns.html": ("فوانيس رمضان للبيت: كبيرة ومغربية وLED من أمازون | ليوان",
                                "فوانيس رمضان للبيت: دليل الأنواع والأحجام (فوانيس كبيرة، مغربية، ذهبية، شمسية وLED) ولمبات زينة رمضان، كل تصميم بقطعه وروابطه من أمازون السعودية."),
    "c/ramadan-prayer-corner.html": ("ركن الصلاة في البيت: أفكار ركن صلاة لرمضان من أمازون | ليوان",
                                     "أفكار ركن صلاة وقراءة قرآن في البيت لرمضان: سجادة صلاة، حامل مصحف، لوحات خط عربي وإضاءة هادئة، بقطعها من أمازون السعودية."),
    "c/qahwa-corner.html": ("ركن قهوة منزلي من أمازون: أفكار جاهزة بقطعها | ليوان",
                            "كيف تسوي ركن قهوة في البيت: عربية أو مختصة، وش تحتاج من دلة وترامس وفناجين ورف أو عربة وإضاءة، مع أفكار جاهزة بقطعها من أمازون السعودية."),
}

for path, c in categories.items():
    s = read(path)
    title = page_title(s)
    titles = [designs[r]["title"].replace(" كامل من أمازون", "").replace(" كاملة من أمازون", "")
              for r in c["members"][:3]]
    n = len(c["members"])
    word = "أفكار" if 3 <= n <= 10 else "فكرة"
    desc = clip(f"{n} {word} {c['name']} كاملة بقطع حقيقية من أمازون السعودية، منها: "
                + "، ".join(titles) + ".")
    title = f"أفكار ديكور {c['name']} كاملة | {NAME}"
    if path in CUSTOM_CAT:  # hand-written guide pages keep their own title/description
        title, desc = CUSTOM_CAT[path]
    s = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", s, count=1, flags=re.S)
    image = designs[c["members"][0]]["img"] if c["members"] else None
    jsonld = [
        breadcrumbs([(NAME, "index.html"), (c["name"], path)]),
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": title,
         "url": url_for(path), "inLanguage": "ar",
         "mainEntity": {"@type": "ItemList", "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "url": url_for(r), "name": designs[r]["title"]}
             for i, r in enumerate(c["members"])]}},
    ]
    s = set_head(s, head_block(path, title, desc, image, "website", jsonld), desc)
    s = demote_logo(s)
    s = promote_main_heading(s)
    s = size_images(s, lazy_from=2)
    write(path, s)
    pages.append((path, [designs[r]["img"] for r in c["members"] if designs[r]["img"]]))

for path, d in designs.items():
    s = read(path)
    title = page_title(s)
    base = d["title"]
    short = re.sub(r"\s+كامل[ة]? من أمازون$", "", base)
    items = "، ".join(d["items"][:3])
    desc = clip(f"{short}: {len(d['items'])} قطع منسّقة منها {items}. "
                "شوف التصميم واطلب كل قطعة من أمازون السعودية.", 160) if d["items"] else base
    c = design_cat.get(path)
    chain = [(NAME, "index.html")] + ([(categories[c]["name"], c)] if c else []) + [(base, path)]
    jsonld = [breadcrumbs(chain)]
    if d["img"]:
        jsonld.append({"@context": "https://schema.org", "@type": "ImageObject",
                       "contentUrl": f"{SITE}/{d['img']}", "name": base, "description": desc,
                       "width": IMG_W, "height": IMG_H, "inLanguage": "ar"})
    s = set_head(s, head_block(path, title, desc, d["img"], "article", jsonld), desc)
    s = demote_logo(s)
    s = promote_main_heading(s)
    s = size_images(s, lazy_from=1)
    s = set_related(s, related_block(path))
    write(path, s)
    pages.append((path, [d["img"]] if d["img"] else []))

# ---------- sitemap + robots ----------
prio = {"index.html": "1.0"}
out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
       'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
for path, imgs in pages:
    p = prio.get(path, "0.8" if path.startswith("c/") else "0.7" if path.startswith("r/") else "0.3")
    out.append(f"<url><loc>{url_for(path)}</loc><lastmod>{TODAY}</lastmod><priority>{p}</priority>")
    for im in dict.fromkeys(imgs):
        out.append(f"<image:image><image:loc>{SITE}/{im}</image:loc></image:image>")
    out.append("</url>")
out.append("</urlset>")
write("sitemap.xml", "\n".join(out) + "\n")
write("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /p/\n\nSitemap: {SITE}/sitemap.xml\n")


# ---------- TikTok Pixel ----------
TTQ_ID = "DBTG9AJC77U7CBT641P0"
TTQ_START, TTQ_END = "<!--ttq-->", "<!--/ttq-->"
TTQ_BASE = (
    "<script>!function (w, d, t) {w.TiktokAnalyticsObject=t;var ttq=w[t]=w[t]||[];"
    "ttq.methods=[\"page\",\"track\",\"identify\",\"instances\",\"debug\",\"on\",\"off\",\"once\",\"ready\",\"alias\","
    "\"group\",\"enableCookie\",\"disableCookie\",\"holdConsent\",\"revokeConsent\",\"grantConsent\"],"
    "ttq.setAndDefer=function(t,e){t[e]=function(){t.push([e].concat(Array.prototype.slice.call(arguments,0)))}};"
    "for(var i=0;i<ttq.methods.length;i++)ttq.setAndDefer(ttq,ttq.methods[i]);"
    "ttq.instance=function(t){for(var e=ttq._i[t]||[],n=0;n<ttq.methods.length;n++)ttq.setAndDefer(e,ttq.methods[n]);return e},"
    "ttq.load=function(e,n){var r=\"https://analytics.tiktok.com/i18n/pixel/events.js\",o=n&&n.partner;"
    "ttq._i=ttq._i||{},ttq._i[e]=[],ttq._i[e]._u=r,ttq._t=ttq._t||{},ttq._t[e]=+new Date,ttq._o=ttq._o||{},ttq._o[e]=n||{};"
    "n=document.createElement(\"script\");n.type=\"text/javascript\",n.async=!0,n.src=r+\"?sdkid=\"+e+\"&lib=\"+t;"
    "e=document.getElementsByTagName(\"script\")[0];e.parentNode.insertBefore(n,e)};"
    f"ttq.load('{TTQ_ID}');ttq.page();}}(window, document, 'ttq');</script>"
)
# ViewContent on design pages; ClickButton on every Amazon link (the action we want TikTok to optimise for).
TTQ_EVENTS = (
    "<script>(function(){try{"
    # Source-tag swap that also works in in-app browsers (TikTok) where sessionStorage throws:
    # read ?src= from the URL first, fall back to sessionStorage, and carry src on internal links.
    "var T={'tiktok':'leewantiktok-21'};"
    "try{[].forEach.call(document.scripts,function(x){var m=x.textContent.match(/var T=(\\{[^}]*\\})/);"
    "if(m){var o=JSON.parse(m[1]);for(var k in o)T[k]=o[k];}});}catch(e){}"
    "var src=null;try{src=new URLSearchParams(location.search).get('src');}catch(e){}"
    "try{if(src)sessionStorage.setItem('src',src);else src=sessionStorage.getItem('src');}catch(e){}"
    "if(src&&T[src]){document.querySelectorAll('a[href*=\"amazon.sa\"]').forEach(function(a){"
    "a.href=a.href.replace(/(tag|AssociateTag)=[\\w-]+/,'$1='+T[src]);});"
    "document.querySelectorAll('a[href]').forEach(function(a){var h=a.getAttribute('href');"
    "if(!h||/^(https?:|mailto:|#)/.test(h)||h.indexOf('src=')>-1)return;"
    "var i=h.indexOf('#');var base=i<0?h:h.slice(0,i),frag=i<0?'':h.slice(i);"
    "a.setAttribute('href',base+(base.indexOf('?')<0?'?':'&')+'src='+encodeURIComponent(src)+frag);});}"
    "var h=document.querySelector('main h1');var name=h?h.textContent.trim():document.title;"
    "if(document.querySelector('.hero'))ttq.track('ViewContent',{content_type:'product_group',content_name:name});"
    # ClickButton: send the event, then open Amazon 350 ms later so the pixel request isn't cut off.
    "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href*=\"amazon.sa\"]');"
    "if(!a)return;var box=a.closest('.p');var t=box&&box.querySelector('h3');"
    "try{ttq.track('ClickButton',{content_type:'product',content_name:(t?t.textContent.replace(/^\\d+\\s*/,'').trim():"
    "(a.classList.contains('all')?'Add all: ':'')+name),description:name});}catch(err){}"
    "if(e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||a.target==='_blank')return;"
    "e.preventDefault();var u=a.href;setTimeout(function(){location.href=u;},350);},true);"
    "}catch(err){}})()</script>"
)


def set_pixel(s):
    s = re.sub(re.escape(TTQ_START) + ".*?" + re.escape(TTQ_END), "", s, flags=re.S)
    s = s.replace("</head>", TTQ_START + TTQ_BASE + TTQ_END + "</head>", 1)
    return s.replace("</body>", TTQ_START + TTQ_EVENTS + TTQ_END + "</body>", 1)


# Sticky "add all to cart" bar on design pages (mobile): the hero image is taller than a phone
# screen, so TikTok visitors never saw the button. Same href as the in-page button, so the
# tag swap and the ClickButton pixel event apply to it too.
CTA_START, CTA_END = "<!--cta-->", "<!--/cta-->"
CTA_CSS = ("<style>.sticky-cta{display:none}@media(max-width:720px){.sticky-cta{display:block;position:fixed;left:0;right:0;bottom:0;"
           "z-index:50;padding:10px 12px calc(10px + env(safe-area-inset-bottom));background:rgba(250,246,240,.97);"
           "box-shadow:0 -2px 12px rgba(0,0,0,.15)}.sticky-cta a{display:block;text-align:center;margin:0;padding:14px;"
           "font-size:17px;font-weight:bold}body{padding-bottom:84px}}</style>")


# ---------- Google Analytics 4 ----------
GA_ID = "G-7B416E9HXK"
GA_START, GA_END = "<!--ga4-->", "<!--/ga4-->"
GA_BASE = (
    f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>'
    "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
    f"gtag('js',new Date());gtag('config','{GA_ID}');"
    # Amazon clicks as a GA4 event (sent by beacon, so it survives the page change).
    "document.addEventListener('click',function(e){try{var a=e.target.closest&&e.target.closest('a[href*=\"amazon.sa\"]');"
    "if(!a)return;var b=a.closest('.p'),t=b&&b.querySelector('h3'),h=document.querySelector('main h1');"
    "gtag('event','amazon_click',{link_type:a.classList.contains('all')?'add_all':'product',"
    "item_name:t?t.textContent.replace(/^\\d+\\s*/,'').trim():'',page_name:h?h.textContent.trim():document.title,"
    "transport_type:'beacon'});}catch(err){}},true);</script>"
)


def set_ga(s):
    s = re.sub(re.escape(GA_START) + ".*?" + re.escape(GA_END), "", s, flags=re.S)
    return s.replace("</head>", GA_START + GA_BASE + GA_END + "</head>", 1)


# Mobile landing layout for design pages: TikTok visitors landed on a header, 10 nav pills and a
# full-height image, so the title, "add all" button and products sat below the first screen.
LP_START, LP_END = "<!--lp-->", "<!--/lp-->"
LP_CSS = ("<style>@media(max-width:720px){nav{display:none}header{padding:8px 12px}"
          "header p{display:none}header .logo{font-size:18px}"
          ".hero{gap:8px}.hero img{height:46vh;aspect-ratio:2/3;width:auto;max-width:100%;object-fit:contain;display:block;margin:0 auto}"
          ".hero .note{text-align:center}main h1{font-size:1.2em;margin:.3em 0}.hero .btn.all{display:block;text-align:center}"
          ".p{padding:10px 12px;margin-bottom:8px}.p .btn{margin-top:6px;padding:8px 14px}}</style>")


def set_lp(s):
    s = re.sub(re.escape(LP_START) + ".*?" + re.escape(LP_END), "", s, flags=re.S)
    if 'class="hero"' not in s:
        return s
    return s.replace("</head>", LP_START + LP_CSS + LP_END + "</head>", 1)


def set_cta(s):
    s = re.sub(re.escape(CTA_START) + ".*?" + re.escape(CTA_END), "", s, flags=re.S)
    if 'class="hero"' not in s or "</main>" not in s:
        return s
    m = re.search(r'<a class="btn all"[^>]*href="([^"]+)"[^>]*>([^<]*)</a>', s)
    if not m:
        return s
    bar = (CTA_START + CTA_CSS + '<div class="sticky-cta"><a class="btn all" rel="sponsored nofollow" href="'
           + m.group(1) + '">🛒 ' + m.group(2) + "</a></div>" + CTA_END)
    return s.replace("</main>", "</main>" + bar, 1)


# Cart-window hint under the in-page "add all to cart" button (Amazon counts items
# added to the cart within 24 h of the click if bought before the cart expires).
CH_START, CH_END = "<!--ch-->", "<!--/ch-->"
CH_HTML = ('<p class="cart-hint" style="font-size:.85em;color:#6b5a48;margin:6px 0 0">'
           '💡 أضف القطع لسلتك الآن واطلبها على راحتك قبل رمضان، تبقى محفوظة في سلة أمازون.</p>')


def set_carthint(s):
    s = re.sub(re.escape(CH_START) + ".*?" + re.escape(CH_END), "", s, flags=re.S)
    if 'class="hero"' not in s:
        return s
    m = re.search(r'<a class="btn all"[^>]*>[^<]*</a>', s)
    if not m or m.start() > s.find("</main>"):
        return s
    return s[:m.end()] + CH_START + CH_HTML + CH_END + s[m.end():]


# "Design my room" pill at the end of the category nav on every page.
DMR_START, DMR_END = "<!--dmr-->", "<!--/dmr-->"
RAMS_START, RAMS_END = "<!--rams-->", "<!--/rams-->"


def set_dmr(s):
    s = re.sub(re.escape(DMR_START) + ".*?" + re.escape(DMR_END), "", s, flags=re.S)
    m = re.search(r'<nav>.*?href="((?:\.\./)*)c/laundry\.html".*?</nav>', s, re.S)
    if not m:
        return s
    # Seasonal Ramadan pill (remove after Eid al-Fitr 1448 / Mar 2027).
    ram = ('<a href="' + m.group(1) + 'c/ramadan.html" '
           'style="background:#f3e3bf;border-color:#d6aa60;font-weight:700">🌙 ديكور رمضان</a>')
    pill = (DMR_START + ram + '<a href="' + m.group(1) + 'design-my-room.html?src=nav" '
            'style="background:#4a2e17;color:#fff;border-color:#4a2e17;font-weight:700">'
            '✨ صمّم غرفتك مجاناً</a>' + DMR_END)
    end = m.end() - len("</nav>")
    s = s[:end] + pill + s[end:]
    # Mobile-only Ramadan strip under the nav (nav is hidden <=720px). Remove after Eid 1448.
    s = re.sub(re.escape(RAMS_START) + ".*?" + re.escape(RAMS_END), "", s, flags=re.S)
    if "nav{display:none" in s:  # only where the mobile nav is hidden (design pages)
        strip = (RAMS_START + '<style>.ramstrip{display:none}@media(max-width:720px){.ramstrip{display:block;'
                 'text-align:center;background:#f3e3bf;color:#3b2a1a;font-weight:700;font-size:14px;padding:7px;text-decoration:none}}</style>'
                 '<a class="ramstrip" href="' + m.group(1) + 'c/ramadan.html">🌙 أفكار ديكور رمضان ٢٠٢٧ ←</a>' + RAMS_END)
        i = s.find("</nav>", end) + len("</nav>")
        s = s[:i] + strip + s[i:]
    return s


PRIV_OLD = "ولا نستخدم ملفات تعريف ارتباط (كوكيز) خاصة بنا أو أدوات تتبع إعلانية."
PRIV_NEW = "ولا نستخدم ملفات تعريف ارتباط (كوكيز) خاصة بنا، ونستخدم أداة قياس إعلانية واحدة هي TikTok Pixel (موضّحة أدناه)."
PRIV_NEW2 = ("ولا نستخدم ملفات تعريف ارتباط (كوكيز) خاصة بنا، ونستخدم أداتَي قياس هما TikTok Pixel "
             "و Google Analytics (موضّحتان أدناه).")
PRIV_GA = ('<p><b>Google Analytics:</b> نستخدم خدمة Google Analytics لمعرفة عدد الزوار والصفحات الأكثر زيارة ومن أين يأتي الزوار، '
           'حتى نحسّن المحتوى. تجمع الخدمة بيانات تقنية مثل نوع الجهاز والمتصفح والموقع التقريبي والصفحات التي تزورها، '
           'وتضع Google ملفات تعريف ارتباط في متصفحك، وتخضع هذه البيانات لسياسة خصوصية Google. '
           'يمكنك منعها بحظر ملفات تعريف الارتباط الخارجية من إعدادات متصفحك أو باستخدام إضافة إيقاف Google Analytics.</p>')
PRIV_PIXEL = ('<p><b>TikTok Pixel:</b> نستخدم أداة القياس من تيك توك لمعرفة عدد من يصل إلى الموقع من إعلاناتنا على تيك توك '
              'ومن يضغط على روابط المنتجات، حتى نحسّن الإعلانات. تجمع الأداة بيانات تقنية مثل عنوان IP ونوع الجهاز والصفحات التي تزورها، '
              'وقد تضع تيك توك ملفات تعريف ارتباط في متصفحك، وتخضع هذه البيانات لسياسة خصوصية تيك توك. '
              'يمكنك منعها بحظر ملفات تعريف الارتباط الخارجية من إعدادات متصفحك أو باستخدام مانع الإعلانات.</p>')


PIC_RE = re.compile(r'<picture data-webp>.*?(<img [^>]*>)</picture>', re.S)


def set_webp(s):
    """Serve WebP (full + 360px card size) with the jpg as fallback. Only when both webp files exist,
    otherwise a missing <source> would break the image. Re-runnable: unwraps our own <picture> first."""
    s = PIC_RE.sub(lambda m: m.group(1), s)

    def wrap(m):
        tag = m.group(0)
        mm = re.search(r'src="([^"]*?)(img/room-[\w-]+-n)\.jpg"', tag)
        if not mm:
            return tag
        pre, name = mm.group(1), mm.group(2)
        if not (os.path.exists(name + ".webp") and os.path.exists(name + "-360.webp")):
            return tag
        hero = "fetchpriority" in tag
        sizes = "(max-width:720px) 31vh, 520px" if hero else "(max-width:720px) 48vw, 260px"
        src = (f'<source type="image/webp" srcset="{pre}{name}-360.webp 360w, {pre}{name}.webp 700w" '
               f'sizes="{sizes}">')
        return f"<picture data-webp>{src}{tag}</picture>"

    return re.sub(r"<img [^>]*>", wrap, s)


for p in glob.glob("**/*.html", recursive=True):
    if os.path.basename(p).startswith("google"):
        continue
    s = read(p)
    if is_redirect(s):
        continue
    s2 = set_webp(set_dmr(set_lp(set_ga(set_carthint(set_cta(set_pixel(s)))))))
    if p == "privacy.html":
        s2 = s2.replace(PRIV_OLD, PRIV_NEW).replace(PRIV_NEW, PRIV_NEW2)
        if "Google Analytics:</b>" not in s2:
            s2 = s2.replace("<p><b>الأطفال:</b>", PRIV_GA + "<p><b>الأطفال:</b>", 1)
        if "TikTok Pixel:</b>" not in s2:
            s2 = s2.replace("<p><b>الأطفال:</b>", PRIV_PIXEL + "<p><b>الأطفال:</b>", 1)
    if s2 != s:
        write(p, s2)

print(f"SEO pass done: {len(pages)} pages, {len(designs)} designs, {len(categories)} categories")
