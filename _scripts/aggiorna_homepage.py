#!/usr/bin/env python3
"""Rigenera i numeri veri dell'homepage di soldichiari.com a ogni build.

- conteggi dal sitemap.xml (articoli = blog/*.html, strumenti = tools/*.html,
  pagine = tutte le loc) — niente numeri inventati;
- data "Aggiornato il ..." = datePublished piu' recente tra blog/*.html;
- blocco "Ultime pubblicazioni" = 5 articoli piu' recenti (titolo, data,
  descrizione, immagine og dal file reale).

Richiamato da .github/workflows prima del rsync e, in locale, prima del commit.
"""
import re, glob, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESI = ['gen','feb','mar','apr','mag','giu','lug','ago','set','ott','nov','dic']

def img_dims(root, rel):
    """Dimensioni reali da PNG (IHDR) o WebP (VP8/VP8X), altrimenti default 1200x540."""
    try:
        b = open(os.path.join(root, rel.lstrip('/').replace('/', os.sep)), 'rb').read(40)
        if b[:8] == b'\x89PNG\r\n\x1a\n':
            import struct
            w, h = struct.unpack('>II', b[16:24]); return w, h
        if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
            if b[12:16] == b'VP8X':
                import struct
                return 1 + struct.unpack('<I', b'\x00' + b[24:27])[0], 1 + struct.unpack('<I', b'\x00' + b[27:30])[0]
            if b[12:16] == b'VP8 ':
                w, h = b[26] | (b[27] & 0x3f) << 8, b[28] | (b[29] & 0x3f) << 8
                return w, h
            if b[12:16] == b'VP8L':
                import struct
                bits = struct.unpack('<I', b[21:25])[0]
                return (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
    except Exception:
        pass
    return 1200, 540

def fmt_it(d):
    return "%d %s %d" % (d.day, MESI[d.month - 1], d.year)

def main():
    sm = open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8').read()
    locs = re.findall(r'<loc>https://soldichiari\.com/?([^<]*)</loc>', sm)
    n_art = sum(1 for l in locs if l.startswith('blog/') and l.endswith('.html'))
    n_tool = sum(1 for l in locs if l.startswith('tools/') and l.endswith('.html'))
    n_pag = len(locs)

    posts = []
    for p in glob.glob(os.path.join(ROOT, 'blog', '*.html')):
        t = open(p, encoding='utf-8', errors='ignore').read()
        m = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})', t)
        if not m:
            continue
        ti = re.search(r'<title>([^<]*?)\s*(?:—|-)\s*SoldiChiari</title>|<title>([^<]+)</title>', t)
        de = re.search(r'name="description" content="([^"]+)"', t)
        og = re.search(r'property="og:image" content="(?:https://soldichiari\.com)?(/[^"]+)"', t)
        title = (ti.group(1) or ti.group(2)).strip() if ti else os.path.basename(p)
        posts.append((m.group(1), os.path.basename(p), title,
                      de.group(1) if de else '', og.group(1) if og else '/assets/img/og-default.png'))
    posts.sort(reverse=True)
    updated = fmt_it(datetime.date.fromisoformat(posts[0][0])) if posts else 'oggi'

    idx = os.path.join(ROOT, 'index.html')
    h = open(idx, encoding='utf-8').read()

    h = re.sub(r'Aggiornato il [^<]*', 'Aggiornato il ' + updated, h)
    h = re.sub(r'\d+ strumenti gratuiti e \d+ articoli', '%d strumenti gratuiti e %d articoli' % (n_tool, n_art), h)
    h = re.sub(r'Vedi i \d+ strumenti gratuiti', 'Vedi i %d strumenti gratuiti' % n_tool, h)
    h = re.sub(r'(\w+) strumenti interattivi', lambda mm: '%d strumenti interattivi' % n_tool, h)

    # contatori: 3 card vere (strumenti, articoli, pagine), via la 100%
    card = lambda delay, target, label, svg: (
        '<div class="impact-card fade-up" data-aos-delay="%s" data-target="%d">\n'
        '                    <div class="impact-icon">%s</div>\n'
        '                    <div class="impact-number"><span class="counter" data-target="%d">%d</span></div>\n'
        '                    <div class="impact-label">%s</div>\n'
        '                </div>' % (delay, target, svg, target, target, label))
    svg1 = '<svg viewBox="0 0 100 100" width="44" height="44" fill="none" stroke="#bcd8f2" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M50 12 L63 38 L92 38 L68 54 L76 82 L50 66 L24 82 L32 54 L8 38 L37 38Z"/></svg>'
    svg2 = '<svg viewBox="0 0 100 100" width="44" height="44" fill="none" stroke="#3b82f6" stroke-width="2" stroke-linecap="round"><circle cx="50" cy="50" r="32"/><path d="M35 50h30M50 35v30" stroke-width="1.5"/></svg>'
    svg3 = '<svg viewBox="0 0 100 100" width="44" height="44" fill="none" stroke="#10b981" stroke-width="2" stroke-linecap="round"><rect x="18" y="12" width="64" height="56" rx="5"/><path d="M18 28h64" stroke-width="1.5"/><rect x="26" y="38" width="48" height="6" rx="3" fill="none" opacity="0.4"/></svg>'
    new_cards = '\n                '.join([
        card('0', n_tool, 'Strumenti Gratuiti', svg1),
        card('100', n_art, 'Articoli Pubblicati', svg2),
        card('200', n_pag, 'Pagine del Sito', svg3)])
    m = re.search(r'(<div class="impact-grid">\n)(.*?)(\n            </div>\n\s*<p class="section-note")', h, re.S)
    if m:
        h = h[:m.end(1)] + '                ' + new_cards + h[m.start(3):]
    note = ('<p class="section-note" style="max-width:760px;margin:var(--space-lg) auto 0;'
            'color:var(--text-muted);line-height:1.7;">I numeri qui sopra sono generati a ogni build da sitemap.xml e '
            'dagli articoli pubblicati: %d strumenti interattivi gratuiti, %d articoli con fonti istituzionali e %d pagine. '
            'Nessun abbonamento e nessun corso in vendita: se in futuro ci sar&#220; qualcosa da comprare, sar&#220; '
            'dichiarato in chiaro nella pagina del prodotto.</p>' % (n_tool, n_art, n_pag))
    h = re.sub(r'<p class="section-note"[^>]*>I numeri qui sopra.*?</p>', note, h, flags=re.S)

    # ultime pubblicazioni: 5 piu' recenti, markup identico alle card esistenti
    def card5(p):
        d, fn, title, desc, img = p
        dd = fmt_it(datetime.date.fromisoformat(d))
        w, h = img_dims(ROOT, img)
        return ('                            <article class="blog-card" data-aos="fade-up">\n'
                '                                <div class="blog-image-wrapper">\n'
                '                                    <img src="%s" alt="%s" class="blog-hero-svg" width="%d" height="%d" loading="lazy" decoding="async">\n'
                '                                </div>\n'
                '                                <div class="blog-content">\n'
                '                                    <span class="blog-date">%s</span>\n'
                '                                    <h3><a href="blog/%s">%s</a></h3>\n'
                '                                    <p>%s</p>\n'
                '                                </div>\n'
                '                            </article>') % (img.lstrip('/'), title.replace('"', '&quot;'), w, h, dd.capitalize(), fn, title, desc)
    grid = '\n' + '\n'.join(card5(p) for p in posts[:5])
    m = re.search(r'(<div class="blog-grid">)(.*?)(\n\s*</div>\s*\n\s*<div class="text-center")', h, re.S)
    if m:
        h = h[:m.start(2)] + grid + h[m.end(2):]

    open(idx, 'w', encoding='utf-8', newline='').write(h)
    print('homepage: %d strumenti / %d articoli / %d pagine / aggiornato %s / ultime 5 da %s a %s'
          % (n_tool, n_art, n_pag, updated, posts[0][0], posts[4][0]))

main()
