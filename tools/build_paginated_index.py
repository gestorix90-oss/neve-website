#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_paginated_index.py — genera l'indice blog paginato SEO-friendly.

Pagine:  /blog/            (pagina 1, canonica)
         /blog/page/N/     (pagina N>=2)
File scritti:  blog/index.html, blog/page/N/index.html
Il contenuto delle card viene dai post reali in blog/*.html
(OG/canonical/JSON-LD/adsense copiati dal vecchio blog/blog.html).

Rigenerare dopo ogni nuovo post:  python tools/build_paginated_index.py
"""
import os, re, json, math, sys, datetime, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG = os.path.join(ROOT, "blog")
PER_PAGE = 12
SITE = "https://soldichiari.com"

MONTHS_IT = {m: i for i, m in enumerate(
    ["gennaio","febbraio","marzo","aprile","maggio","giugno","luglio",
     "agosto","settembre","ottobre","novembre","dicembre"], 1)}
MONTHS_AB = {"gen":1,"feb":2,"mar":3,"apr":4,"mag":5,"giu":6,"lug":7,
             "ago":8,"set":9,"ott":10,"nov":11,"dic":12}

def rd(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()

def parse_card(block):
    """Da un blocco card (dopo l'apertura <a ...>) estrae i campi."""
    g = lambda pat, default="": (re.search(pat, block, re.S) or [None, default])[1] if re.search(pat, block, re.S) else default
    href = re.search(r'<a href="([^"]+)"', block)
    img  = re.search(r'<img src="([^"]+)"', block)
    cat  = re.search(r'class="blog-category ([^"]+)">([^<]+)<', block)
    h3   = re.search(r'<h3>([^<]+)</h3>', block)
    p    = re.search(r'</h3>\s*<p>([^<]+)</p>', block)
    meta = re.search(r"⏱️?\s*([^<]*?\d[^<]*?)\s*</span>\s*<span>\s*📅?\s*([^<]+?)\s*</span>", block)
    return dict(
        href=href.group(1) if href else "",
        img=img.group(1) if img else "",
        cat_class=cat.group(1) if cat else "",
        cat_label=cat.group(2) if cat else "💰 Soldi",
        title=h3.group(1) if h3 else "",
        excerpt=p.group(1) if p else "",
        readmin=meta.group(1).strip() if meta else "",
        date_str=meta.group(2).strip() if meta else "",
    )

def card_blocks(shell):
    out = []
    for m in re.finditer(r'<a href="[^"]+" class="blog-card[^"]*">', shell):
        start = m.start()
        end = shell.find("</a>", start)
        out.append(shell[start:end])
    return [parse_card(b) for b in out]

def head_meta(path):
    t = rd(path)
    title = re.search(r"<title>([^<]+?)\s*(?:[—–|-]\s*(?:SoldiChiari|Calcolo reale)[^<]*)?</title>", t)
    desc  = re.search(r'<meta name="description" content="([^"]+)"', t)
    dp    = re.search(r'"datePublished":\s*"([0-9-]{8,10})', t)  # senza " finale: accetta anche i timestamp ISO completi (2026-12-21T09:00:00+01:00)
    body  = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    # se manca la meta description, usa il primo paragrafo vero del corpo
    desc_txt = desc.group(1).strip() if desc else ""
    if not desc_txt:
        for pm in re.finditer(r"<p[^>]*>(.*?)</p>", body, re.S):
            txt = re.sub(r"<[^>]+>", " ", pm.group(1))
            txt = re.sub(r"\s+", " ", txt).strip()
            if len(txt) >= 70 and "cookie" not in txt.lower():
                desc_txt = txt[:180] + ("…" if len(txt) > 180 else "")
                break
    body  = re.sub(r"<[^>]+>", " ", body)
    words = len(body.split())
    return (title.group(1).strip() if title else os.path.splitext(os.path.basename(path))[0],
            desc_txt,
            dp.group(1) if dp else "",
            words)

def parse_date(card, iso, fname):
    for s in (card or {}).get("date_str", ""), :
        if s:
            m = re.search(r"(\d{1,2})\s+(\w{3})\w*\s+(\d{4})", s)
            if m:
                return (int(m.group(3)), MONTHS_AB.get(m.group(2).lower(), 6), int(m.group(1)))
    if iso:
        y, m, d = iso.split("-")
        return (int(y), int(m), int(d))
    m = re.search(r"(\d{1,2})-(" + "|".join(MONTHS_IT) + r")-(\d{4})", fname)
    if m:
        return (int(m.group(3)), MONTHS_IT[m.group(2)], int(m.group(1)))
    m = re.search(r"(\d{4})-(\d{2})", fname)
    if m:
        return (int(m.group(1)), int(m.group(2)), 1)
    return (2025, 12, 31)

FALLBACK_IMG = [  # parola chiave -> immagine tematica esistente
    (("inflazione","istat-inflaz"), "/assets/img/ai/blog-inflazione.webp"),
    (("irpef","fiscal","stipendi","riforma"), "/assets/img/ai/blog-irpef.webp"),
    (("ral","busta","netto","mensilit","14"), "/assets/img/ai/card-busta-paga.webp"),
    (("tassi","bce","mutu"), "/assets/img/ai/blog-tassi.webp"),
    (("debito","uscire"), "/assets/img/ai/blog-debito.webp"),
    (("psicologia","ansia","bias"), "/assets/img/ai/blog-psicologia.webp"),
    (("economia","pil","finanza-ombra","deindustrial"), "/assets/img/ai/blog-economia.webp"),
    (("fisco","accise","manovra","tfr","ecofin","eni","carburant","bandi","scadenz"), "/assets/img/ai/blog-fisco.webp"),
]
FALLBACK_TAG = [
    (("psicologia","ansia","bias","investire","decisioni","mental"), ("tag-psych", "🧠 Metodo")),
    (("debito","uscire","tfr","14-mensil"), ("tag-debt", "💳 Debiti")),
    (("ral","busta","netto","stipendi","irpef","fisco","accise","manovra","scadenz","cuneo"), ("tag-budget", "💼 Stipendio")),
    (("inflazione","istat","pil","economia","eni","carburant","bce","tassi","ecofin","deindustrial"), ("tag-economia", "💰 Economia")),
]

def derive(slug, title, desc, words, date_iso):
    img = "/assets/img/og-image.svg"
    for keys, v in FALLBACK_IMG:
        if any(k in slug for k in keys): img = v; break
    tagc, tagl = ("tag-economia", "💰 Economia")
    for keys, v in FALLBACK_TAG:
        if any(k in slug for k in keys): tagc, tagl = v; break
    read = max(3, math.ceil(words / 220))
    d = f"{date_iso[8:10]} {['Gen','Feb','Mar','Apr','Mag','Giu','Lug','Ago','Set','Ott','Nov','Dic'][int(date_iso[5:7]) - 1]} {date_iso[:4]}" if date_iso else ""
    return dict(href=f"{slug}.html", img=img, cat_class=tagc, cat_label=tagl,
                title=title, excerpt=desc, readmin=f"{read} min", date_str=d)

def to_abs(url, base):
    if url.startswith(("http", "/", "#", "mailto:")): return url
    u = re.sub(r"^(\.\./)+", "", url)
    if base == "blog" and not u.startswith(("assets/", "blog/")):
        return "/blog/" + u
    return "/" + u

def render_card(c):
    img = to_abs(c["img"], "blog")
    if img.startswith("/assets") and not os.path.exists(os.path.join(ROOT, img[1:].replace("/", os.sep))):
        img = "/assets/img/ai/blog-economia.webp"  # immagine dichiarata ma inesistente -> fallback tematico
    return f'''<a href="/blog/{c["href"].split("/")[-1]}" class="blog-card">
                                <div class="blog-image-wrapper">
                                    <img src="{img}" width="1024" height="460" loading="lazy" alt="{c["title"]}" class="blog-hero-svg">
                                    <span class="blog-category {c["cat_class"]}">{c["cat_label"]}</span>
                                </div>
                                <div class="blog-content">
                                    <h3>{c["title"]}</h3>
                                    <p>{c["excerpt"]}</p>
                                    <div class="blog-meta">{('<span>⏱️ ' + c['readmin'] + '</span>') if c['readmin'] else ''}{('<span>📅 ' + c['date_str'] + '</span>') if c['date_str'] else ''}</div>
                                </div>
                            </a>'''

def pagination_nav(n_pages, n):
    def url(k): return "/blog/" if k == 1 else f"/blog/page/{k}/"
    items = []
    if n > 1:
        items.append(f'<a href="{url(n-1)}" rel="prev" aria-label="Pagina precedente">←</a>')
    for k in range(1, n_pages + 1):
        if k == n:
            items.append(f'<span aria-current="page">{k}</span>')
        else:
            items.append(f'<a href="{url(k)}" aria-label="Vai a pagina {k}">{k}</a>')
    if n < n_pages:
        items.append(f'<a href="{url(n+1)}" rel="next" aria-label="Pagina successiva">→</a>')
    return ('<nav class="sc-pagination" aria-label="Paginazione articoli">\n  '
            + "\n  ".join(items) + "\n</nav>")

def breadcrumb_ld(n, total):
    items = [{"name": "Home", "item": SITE + "/"}, {"name": "Blog", "item": SITE + "/blog/"}]
    if n > 1:
        items.append({"name": f"Pagina {n}", "item": SITE + f"/blog/page/{n}/"})
    return json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList",
                       "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": it["name"],
                                            "item": it["item"]} for i, it in enumerate(items)]},
                      ensure_ascii=False)

def main():
    # shell: il vecchio blog/blog.html se esiste (prima esecuzione), altrimenti pagina 1
    shell_path = os.path.join(BLOG, "blog.html")
    shell = rd(shell_path)
    if len(shell) < 2000:
        shell = rd(os.path.join(BLOG, "index.html"))

    # --- dataset: card curate (da tutte le pagine indice) + post senza card ---
    card_sources = [shell]
    for n in os.listdir(os.path.join(BLOG, "page")) if os.path.isdir(os.path.join(BLOG, "page")) else []:
        card_sources.append(rd(os.path.join(BLOG, "page", n, "index.html")))
    cards = {}
    for src in card_sources:
        for c in card_blocks(src):
            if c["href"] and not re.fullmatch(r"[a-z0-9\-]+", c["title"] or "x"):
                cards[c["href"].split("/")[-1]] = c   # ignora titoli-slug di build vecchie
    posts = []
    for fn in sorted(os.listdir(BLOG)):
        if not fn.endswith(".html") or fn in ("blog.html", "index.html"):
            continue
        path = os.path.join(BLOG, fn)
        title, desc, iso, words = head_meta(path)
        if "redirect" in title.lower() or words < 80:   # stub/redirect: fuori dall'indice
            continue
        slug = fn[:-5]
        c = cards.get(fn) or derive(slug, title, desc, words, iso)
        # fallback: meta non parsati dalle card vecchie -> calcola dai dati del post
        if not c.get("readmin"):
            c["readmin"] = f"{max(3, math.ceil(words / 220))} min"
        if not c.get("date_str") and iso:
            y, m, d = iso.split("-")
            c["date_str"] = f"{int(d)} {['Gen','Feb','Mar','Apr','Mag','Giu','Lug','Ago','Set','Ott','Nov','Dic'][int(m)-1]} {y}"
        c["_date"] = parse_date(c, iso, slug)
        posts.append(c)
    posts.sort(key=lambda c: c["_date"], reverse=True)

    n_pages = math.ceil(len(posts) / PER_PAGE)
    print(f"{len(posts)} articoli -> {n_pages} pagine")

    for n in range(1, n_pages + 1):
        chunk = posts[(n - 1) * PER_PAGE: n * PER_PAGE]
        page = shell
        # griglia: sostituisce l'intera regione griglia+paginazione (idempotente)
        g_start = page.find('<div class="blog-grid">')
        g_end = page.find('<div class="newsletter-banner"')
        newest = max(c["_date"] for c in posts)
        info = (f'<p class="sc-pag-info">Pagina {n} di {n_pages} · {len(posts)} articoli · '
                f'aggiornato al {datetime.date(*newest).strftime("%d/%m/%Y")}</p>')
        grid = ('<div class="blog-grid">\n' + "\n".join(render_card(c) for c in chunk)
                + "\n            </div>\n            " + pagination_nav(n_pages, n)
                + "\n            " + info + "\n            ")
        page = page[:g_start] + grid + page[g_end:]
        # head: canonical, titolo, descr, prev/next, og:url
        url = SITE + "/blog/" if n == 1 else SITE + f"/blog/page/{n}/"
        # pulizia links ereditati dalla shell (accumulo tra build)
        page = re.sub(r'\s*<link rel="(?:prev|next)"[^>]*>', "", page)
        page = re.sub(r'\s*<link rel="alternate" hreflang="it"[^>]*>', "", page)
        page = re.sub(r'<link rel="canonical" href="[^"]+"',
                      f'<link rel="canonical" href="{url}"', page)
        page = page.replace('<meta name="viewport"',
                            ('' if 'name="robots"' in page else '<meta name="robots" content="index, follow">\n    ')
                            + f'<link rel="alternate" hreflang="it" href="{url}">\n'
                            + (f'<link rel="prev" href="{SITE}/blog/" >' if n == 2 else (f'<link rel="prev" href="{SITE}/blog/page/{n-1}/">' if n > 1 else ''))
                            + (f'<link rel="next" href="{SITE}/blog/page/{n+1}/">' if n < n_pages else '')
                            + '\n    <meta name="viewport"')
        suffix = "" if n == 1 else f" — pagina {n} di {n_pages}"
        page = page.replace("https://soldichiari.com/blog/blog.html", url)
        page = re.sub(r"<title>[^<]*</title>",
                      f"<title>Blog: stipendio netto, tasse e risparmio{suffix} — SoldiChiari</title>", page)
        if suffix:
            page = re.sub(r'(<meta name="description" content="[^"]*)"[/>]',
                          r'\1%s">' % suffix.replace('"', ''), page, count=1)
        page = re.sub(r'<meta property="og:url" content="[^"]*"',
                      f'<meta property="og:url" content="{url}"', page)
        if "og:url" not in page:
            page = page.replace("</head>", f'  <meta property="og:url" content="{url}">\n</head>')
        # JSON-LD breadcrumb prima di </body>
        page = page.replace("</body>", f'<script type="application/ld+json">{breadcrumb_ld(n, n_pages)}</script>\n</body>')
        # tutti i percorsi relativi -> assoluti (il file vive a profondità variabili)
        page = re.sub(r'(href|src|action|content)="(\.\./)+', r'\1="/', page)
        page = page.replace('href="/blog/blog.html', 'href="/blog/')
        # info/paginazione già inseriti nella regione griglia
        outdir = os.path.join(BLOG, "index.html") if n == 1 else os.path.join(BLOG, "page", str(n), "index.html")
        os.makedirs(os.path.dirname(outdir), exist_ok=True)
        with open(outdir, "w", encoding="utf-8") as f:
            f.write(page)
        print("scritto", os.path.relpath(outdir, ROOT))

    # vecchio indice -> stub di redirect (il 301 sta in _redirects)
    stub = '''<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="refresh" content="0; url=/blog/">
  <link rel="canonical" href="https://soldichiari.com/blog/">
  <title>Archivio articoli (redirect) — SoldiChiari</title>
  <meta name="robots" content="noindex, follow">
</head>
<body>
  <p>Il vecchio archivio è ora <a href="/blog/">/blog/</a> con paginazione.</p>
  <script>window.location.replace('/blog/');</script>
</body>
</html>
'''
    with open(shell_path, "w", encoding="utf-8") as f:
        f.write(stub)
    print("blog/blog.html -> stub (301 in _redirects)")

if __name__ == "__main__":
    sys.exit(main() or 0)
