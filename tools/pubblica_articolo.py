#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pubblica_articolo.py — pubblica un articolo del blog su soldichiari.com con controlli reali.

Uso:  python tools/pubblica_articolo.py blog/<slug>.html [--no-push]

Passi (in ordine, il primo fallimento blocca tutto):
  1. validazione articolo (>=700 parole, title, description, canonical, AdSense, JSON-LD Article)
  2. allowlist AdSense in _scripts/adsense_compliance.py
  3. rigenerazione indice paginato (tools/build_paginated_index.py)
  4. sitemap.xml
  5. gate veri: dedup_check.py, adsense_compliance.py, precheck_audit.py --offline
  6. git add/commit/push su main (deploy GitHub Pages via .github/workflows/static.yml)
  7. verifica live: HTTP 200 + titolo presente (fino a 8 minuti)

Esce 0 SOLO se l'articolo è online. In ogni blocco stampa BLOCCATO: <motivo> e esce 1.
"""
import datetime
import os
import re
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://soldichiari.com"


def run(cmd):
    print("$ " + " ".join(cmd))
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.stdout:
        print(r.stdout[-3000:])
    if r.returncode != 0 and r.stderr:
        print(r.stderr[-2000:])
    return r


def fail(msg):
    print("\nBLOCCATO: " + msg)
    sys.exit(1)


def main():
    if len(sys.argv) < 2:
        fail("uso: python tools/pubblica_articolo.py blog/<slug>.html [--no-push]")
    rel = sys.argv[1].replace("\\", "/")
    if not rel.startswith("blog/") or not rel.endswith(".html"):
        fail("il file deve stare in blog/ e finire in .html")
    path = os.path.join(ROOT, rel.replace("/", os.sep))
    if not os.path.exists(path):
        fail("file non trovato: " + rel)
    no_push = "--no-push" in sys.argv

    html = open(path, encoding="utf-8").read()
    slug = os.path.splitext(os.path.basename(rel))[0]
    url = SITE + "/" + rel

    # 1. validazione articolo
    body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    words = len(re.sub(r"<[^>]+>", " ", body).split())
    title_m = re.search(r"<title>([^<]+)", html)
    if words < 700:
        fail("articolo troppo corto: %d parole (minimo 700)" % words)
    if not title_m:
        fail("manca <title>")
    if '<meta name="description"' not in html:
        fail("manca meta description")
    if '<link rel="canonical" href="%s">' % url not in html:
        fail("canonical non coerente con " + url)
    if "googlesyndication" not in html:
        fail("manca snippet AdSense (pagina editoriale: va in allowlist CON annunci)")
    if '"@type":"Article"' not in html and '"@type": "Article"' not in html:
        fail("manca JSON-LD Article")
    if '"datePublished"' not in html:
        fail("manca datePublished nel JSON-LD")
    print("validazione ok: %d parole" % words)

    # 2. allowlist AdSense
    comp = os.path.join(ROOT, "_scripts", "adsense_compliance.py")
    src = open(comp, encoding="utf-8").read()
    if '"%s"' % rel not in src:
        src = src.replace("ADSENSE_ALLOWED = {\n",
                          "ADSENSE_ALLOWED = {\n    \"%s\",\n" % rel, 1)
        open(comp, "w", encoding="utf-8").write(src)
        print("allowlist AdSense: aggiunta " + rel)

    # 3. indice paginato
    r = run([sys.executable, "tools/build_paginated_index.py"])
    if r.returncode != 0:
        fail("build_paginated_index fallito")

    # 4. sitemap
    smap_path = os.path.join(ROOT, "sitemap.xml")
    smap = open(smap_path, encoding="utf-8").read()
    if url not in smap:
        today = datetime.date.today().isoformat()
        smap = smap.replace(
            "</urlset>",
            '  <url><loc>%s</loc><lastmod>%s</lastmod><priority>0.7</priority></url>\n</urlset>' % (url, today))
        open(smap_path, "w", encoding="utf-8").write(smap)
        print("sitemap: aggiunta " + url)

    # 5. gate veri
    gates = [
        [sys.executable, "_scripts/dedup_check.py"],
        [sys.executable, "_scripts/adsense_compliance.py"],
        [sys.executable, "tools/precheck_audit.py", ".", SITE, "--offline"],
    ]
    for gate in gates:
        r = run(gate)
        if r.returncode != 0:
            fail("gate fallito: %s (exit %d)" % (" ".join(gate), r.returncode))

    # 6. commit + push
    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    if not status:
        fail("nessuna modifica da pubblicare")
    subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True)
    title = title_m.group(1).strip() if title_m else slug
    subprocess.run(["git", "commit", "-m",
                    "articolo: %s (%s)" % (title, datetime.date.today().isoformat())],
                   cwd=ROOT, check=True)
    if no_push:
        print("COMMIT.LOCAL (--no-push): non pubblicato, gate superati")
        sys.exit(0)
    r = run(["git", "push", "origin", "main"])
    if r.returncode != 0:
        fail("git push fallito")

    # 7. verifica live (Pages: push -> Actions -> deploy, di solito 1-3 minuti)
    print("attendo il deploy Pages di %s ..." % url)
    deadline = time.time() + 480
    ok = False
    while time.time() < deadline:
        time.sleep(20)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "soldichiari-publish-check"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                page = resp.read().decode("utf-8", "replace")
                if resp.status == 200 and title[:40] in page:
                    ok = True
                    break
        except Exception as e:
            print("  non ancora live: %s" % e)
    if not ok:
        fail("push eseguito ma %s non risulta live dopo 8 minuti: verificare a mano prima di considerarlo pubblicato" % url)

    print("\nPUBBLICATO: %s" % url)
    print("Titolo: %s" % title)
    sys.exit(0)


if __name__ == "__main__":
    main()