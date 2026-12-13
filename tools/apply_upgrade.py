#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_upgrade.py — applica il tema premium + self-hosting font a TUTTE le pagine.

Cosa fa per ogni file .html del repo:
  1. rimuove i <link> Google Fonts (css + preconnect)  -> Inter/Fraunces ora
     self-hosted in assets/css/theme.css (più veloce, niente leakage GDPR)
  2. inserisce assets/css/theme.css DOPO l'ultimo stylesheet (vince il cascade)
  3. inserisce assets/js/motion.js prima di </body> (defer, enhancement)
  4. riscrive ogni riferimento a /blog/blog.html -> /blog/

Idempotente: ri-eseguibile, non duplica i tag.
Uso:  python tools/apply_upgrade.py
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "_archivio", "node_modules", ".netlify"}

def rel_prefix(path):
    """'../' ripetuti a seconda della profondità dalla radice."""
    depth = len(os.path.relpath(path, ROOT).replace("\\", "/").split("/")) - 1
    return "" if depth == 0 else "../" * depth

def process(path):
    src = open(path, encoding="utf-8").read()
    if "<head" not in src.lower():
        return False
    out = src
    pre = rel_prefix(path)

    # 1. via Google Fonts
    out = re.sub(r'\s*<link[^>]+fonts\.googleapis\.com[^>]*>\n?', "\n", out)
    out = re.sub(r'\s*<link[^>]+preconnect[^>]*fonts\.(googleapis|gstatic)\.com[^>]*>\n?', "\n", out)
    out = re.sub(r'\s*<link[^>]+dns-prefetch[^>]*fonts\.(googleapis|gstatic)\.com[^>]*>\n?', "\n", out)

    # 2. theme.css dopo l'ultimo stylesheet (se presente) o prima di </head>
    if "assets/css/theme.css" not in out:
        tag = f'    <link rel="stylesheet" href="{pre}assets/css/theme.css">\n'
        last = None
        for m in re.finditer(r'<link[^>]+rel="stylesheet"[^>]*>', out):
            last = m
        if last:
            end = out.find("\n", last.end())
            end = last.end() if end == -1 else end
            out = out[:end] + "\n" + tag.rstrip("\n") + out[end:]
        else:
            out = out.replace("</head>", tag + "</head>", 1)

    # 3. motion.js prima di </body> (dopo gli altri script)
    if "assets/js/motion.js" not in out and "</body>" in out:
        out = out.replace("</body>", f'  <script defer src="{pre}assets/js/motion.js"></script>\n</body>', 1)

    # 4. riferimenti al vecchio indice -> nuovo (assoluto dove c'era ../, relativo radice ok)
    def fix_blog(m):
        attr, v = m.group(1), m.group(2)
        if "blog/blog.html" in v:
            v = v.replace("blog/blog.html", "blog/")
            v = re.sub(r"(?:\.\./)+(?=blog/)", "/", v)
        return f'{attr}="{v}"'
    out = re.sub(r'(href|content)="([^"]+)"', fix_blog, out)

    if out != src:
        open(path, "w", encoding="utf-8").write(out)
        return True
    return False

def main():
    changed = 0
    total = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.endswith(".html"):
                total += 1
                if process(os.path.join(dirpath, fn)):
                    changed += 1
    print(f"processate {total} pagine, modificate {changed}")

if __name__ == "__main__":
    main()
