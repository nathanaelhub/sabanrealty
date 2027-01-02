#!/usr/bin/env python3
"""
Static checks for the Saban Realty site. No browser needed.
Run from repo root:  python3 scripts/site-test/checks.py
Exit code 0 = all pass. Prints PASS/FAIL per check.

Checks: listings.json parse, generated listing pages match listings.json
(regenerated in memory), sitemap XML + filesystem consistency, JSON-LD validity on every page, noindex isolation (engine yes / generated
pages no / redirect stubs yes), CSS brace balance + min sync heuristic,
wording the owner has ruled out (English and Dutch), footer links and year the same on every page,
internal broken-link sweep (spins its own local server, honors <base href>).
"""
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.dom.minidom

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
FAILURES = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}: {name}" + (f" — {detail}" if detail and not ok else ""))
    if not ok:
        FAILURES.append(f"{name}: {detail}")


def real_pages():
    """Hand-authored + generated pages that should be valid, indexable HTML."""
    pages = ["index.html", "404.html", "property-detail.html"]
    pages += sorted(glob.glob("*/index.html"))          # buy/ rent/ sell/ about/ contact/ st-eustatius/ blog/
    pages += sorted(glob.glob("blog/*/index.html"))
    pages += sorted(glob.glob("properties/*/index.html"))
    pages += sorted(glob.glob("rentals/*/index.html"))
    return pages


# ---------- 1. listings.json ----------
try:
    data = json.load(open("data/listings.json"))
    check("listings.json parses", True)
    ids = [p["id"] for p in data["properties"]] + [p["id"] for p in data["rentals"]]
    check("listing ids unique", len(ids) == len(set(ids)))
except Exception as e:
    check("listings.json parses", False, str(e))
    data = {"properties": [], "rentals": []}

# ---------- 1b. generated listing pages are current ----------
# The generator bakes listings.json fields (title, price, status, description,
# images, videos, ...) into each page's <head>. Rebuild every page in memory
# with the generator's own code and compare with the file on disk.
try:
    spec = importlib.util.spec_from_file_location("generate_listing_pages",
                                                  os.path.join("scripts", "generate-listing-pages.py"))
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    stale = []
    pairs = gen.visible_pages()
    for p, kind in pairs:
        f = gen.page_path(p, kind) + "index.html"
        if not os.path.isfile(f):
            stale.append(f"{p['id']}: {f} missing")
            continue
        want = gen.render_page(p, kind)
        have = open(f, encoding="utf-8").read()
        if have != want:
            w, h = want.splitlines(), have.splitlines()
            i = next((i for i, (a, b) in enumerate(zip(w, h)) if a != b), min(len(w), len(h)))
            wl, hl = (w[i] if i < len(w) else ""), (h[i] if i < len(h) else "")
            c = next((c for c, (a, b) in enumerate(zip(wl, hl)) if a != b), min(len(wl), len(hl)))
            lo = max(0, c - 40)
            stale.append(f"{p['id']} ({f} line {i + 1}: page has '...{hl[lo:c + 40]}...', "
                         f"listings.json gives '...{wl[lo:c + 40]}...')")
    check(f"generated listing pages match listings.json ({len(pairs)} pages)", not stale,
          "re-run python3 scripts/generate-listing-pages.py; stale: " + "; ".join(stale[:3]))
except Exception as e:
    check("generated listing pages match listings.json", False, f"could not regenerate: {e}")

# ---------- 2. sitemap ----------
try:
    xml.dom.minidom.parse("sitemap.xml")
    check("sitemap.xml valid XML", True)
except Exception as e:
    check("sitemap.xml valid XML", False, str(e))
sm = open("sitemap.xml").read()
sm_urls = re.findall(r"<loc>https://sabanrealty\.com(/[^<]*)</loc>", sm)
missing_files = []
for u in sm_urls:
    path = u.lstrip("/")
    f = (path + "index.html") if (u.endswith("/") or u == "/") else path
    if u == "/":
        f = "index.html"
    if not os.path.isfile(f):
        missing_files.append(u)
check("every sitemap URL has a file", not missing_files, str(missing_files))

visible = [p for p in data["properties"] if not p.get("hidden")]
missing_sm = [p["id"] for p in visible if f"/properties/{p['id']}/" not in sm_urls]
missing_sm += [p["id"] for p in data["rentals"] if not p.get("hidden") and f"/rentals/{p['id']}/" not in sm_urls]
check("every visible listing is in sitemap", not missing_sm, str(missing_sm))

# ---------- 3. JSON-LD everywhere ----------
bad_ld = []
n_ld = 0
for f in real_pages():
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', open(f, encoding="utf-8").read(), re.S):
        n_ld += 1
        try:
            json.loads(m.group(1))
        except Exception as e:
            bad_ld.append(f"{f}: {e}")
check(f"JSON-LD parses ({n_ld} blocks)", not bad_ld, "; ".join(bad_ld[:3]))

# ---------- 4. noindex isolation ----------
check("engine property-detail.html has noindex",
      'content="noindex"' in open("property-detail.html").read())
def _is_redirect_stub(f):
    return 'http-equiv="refresh"' in open(f, encoding="utf-8").read()
listing_pages = glob.glob("properties/*/index.html") + glob.glob("rentals/*/index.html")
leaked = [f for f in listing_pages
          if not _is_redirect_stub(f) and 'content="noindex"' in open(f).read()]
check("generated listing pages have NO noindex", not leaked, str(leaked))
stubs = [f for f in glob.glob("*.html") if f not in ("index.html", "404.html", "property-detail.html")]
stubs += glob.glob("blog/*.html")
stubs += [f for f in listing_pages if _is_redirect_stub(f)]  # renamed-listing redirect stubs (e.g. properties/view-villa/)
stubs = [s for s in stubs if s != "blog/index.html"]
unstubbed = [s for s in stubs if 'content="noindex"' not in open(s).read()]
check("redirect stubs are noindex", not unstubbed, str(unstubbed))
check("admin page is noindex and not in sitemap",
      'content="noindex"' in open("admin/index.html").read() and "/admin/" not in sm_urls)

# ---------- 5. CSS ----------
css = open("css/styles.css").read()
check("styles.css braces balanced", css.count("{") == css.count("}"))
mincss = open("css/styles.min.css").read()
sample = re.findall(r"(?m)^\.([a-zA-Z][\w-]+)\s*[,{]", css)
missing_min = [c for c in set(sample) if c not in mincss]
check("styles.min.css in sync (all top-level classes present)", not missing_min, str(sorted(missing_min)[:8]))

# ---------- 5b. wording the owner has ruled out, in every language the site publishes ----------
# "volcano" / "vulkaan" is not used about Saba; St. Eustatius' Quill may be called one.
# The village is Zion's Hill, not Hell's Gate.
def _ruled_out(text, statia_page=False):
    hits = []
    for s in re.split(r'[.!?<>"]', text):
        if re.search(r"volcan|vulka", s, re.I) and not statia_page and not re.search(r"quill|statia|eustatius", s, re.I):
            hits.append(s.strip()[:90])
        if re.search(r"hell(['’]|&rsquo;|&#39;|&#x27;)?s[\s-]+gate", s, re.I):
            hits.append(s.strip()[:90])
    return hits


word_files = real_pages() + ["data/listings.json", "js/main.min.js"]
worded = [f"{f}: {h}" for f in word_files
          for h in _ruled_out(open(f, encoding="utf-8").read(), "eustatius" in f and "saba" not in f)]
samples = ["op het vulkaaneiland Saba", "a volcanic island", "in Hell&rsquo;s Gate", "Hells Gate"]
check("wording check catches its own samples", all(_ruled_out(s) for s in samples) and not _ruled_out("The Quill volcano"))
check(f"no ruled-out wording ({len(word_files)} files)", not worded, "; ".join(worded[:5]))

# ---------- 5c. every footer carries the same links and year ----------
FOOTER_LINKS = {"/buy/", "/rent/", "/sell/", "/about/", "/st-eustatius/", "/blog/", "/contact/",
                "/wonen-op-saba/", "/privacy/", "/terms/"}
footer_bad, footer_years, n_foot = [], set(), 0
for f in subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "*.html"], text=True).split("\n"):
    fm = f and os.path.exists(f) and re.search(r"<footer.*?</footer>", open(f, encoding="utf-8").read(), re.S)
    if not fm:
        continue
    n_foot += 1
    missing = FOOTER_LINKS - set(re.findall(r'href="(/[^"]*)"', fm.group(0)))
    if f == "wonen-op-saba/index.html":
        missing.discard("/wonen-op-saba/")   # the Dutch page does not link to itself
    if missing:
        footer_bad.append(f"{f} lacks {sorted(missing)}")
    footer_years.update(re.findall(r"&copy; (\d{4})", fm.group(0)))
check(f"every footer has the same links ({n_foot} pages)", n_foot > 40 and not footer_bad, "; ".join(footer_bad[:3]))
check("every footer shows the same copyright year", len(footer_years) == 1, str(sorted(footer_years)))

# ---------- 6. broken internal links (local server) ----------
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8899"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
try:
    base = "http://localhost:8899/"
    sweep = ["", "buy/", "rent/", "sell/", "about/", "contact/", "st-eustatius/", "blog/"]
    sweep += [u.lstrip("/") for u in sm_urls if "/blog/" in u][:2]
    sweep += [u.lstrip("/") for u in sm_urls if "/properties/" in u][:3]
    sweep += [u.lstrip("/") for u in sm_urls if "/rentals/" in u][:1]

    def status(u):
        try:
            return urllib.request.urlopen(u, timeout=5).status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception as e:
            return str(e)[:40]

    seen, broken = set(), []
    for pg in sweep:
        html = urllib.request.urlopen(base + pg, timeout=5).read().decode("utf-8", "ignore")
        bm = re.search(r'<base href="([^"]+)"', html)
        pbase = urllib.parse.urljoin(base + pg, bm.group(1)) if bm else base + pg
        for m in re.findall(r'(?:href|src)="([^"]+)"', html):
            if m.startswith(("http", "mailto:", "tel:", "#", "data:", "javascript:")) or "${" in m or not m.strip():
                continue
            full = urllib.parse.urljoin(pbase, m)
            if not full.startswith(base) or full in seen:
                continue
            seen.add(full)
            st = status(full)
            if st != 200:
                broken.append(f"[{st}] {m} (on {pg or 'home'})")
    check(f"no broken internal links ({len(seen)} checked)", not broken, "; ".join(broken[:5]))
finally:
    srv.terminate()

# ---------- result ----------
print()
if FAILURES:
    print(f"RESULT: {len(FAILURES)} FAILURE(S)")
    sys.exit(1)
print("RESULT: ALL STATIC CHECKS PASS")
