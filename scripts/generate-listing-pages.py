#!/usr/bin/env python3
"""
Generate clean-URL pages for every (visible) listing.

For each property it writes  properties/<id>/index.html   (for-sale listings)
and for each rental           rentals/<id>/index.html       (vacation rentals)

Each generated page is a copy of property-detail.html with:
  - <base href="/"> so all the template's root-relative paths still resolve
  - real baked <head> SEO (title, description, canonical, OG/Twitter, JSON-LD)
    so crawlers and social scrapers get correct data without running JS
  - window.__LISTING__ injected so the existing renderer knows which listing
    to load (the page body is still filled live from data/listings.json)

The baked <head> copies title, location, type, price / priceFormatted /
nightlyRateFormatted, status / detailStatus, description, bedrooms,
images[0..9] and videos from data/listings.json. Re-run this after ANY edit
to one of those fields, and after adding or removing a listing:
    python3 scripts/generate-listing-pages.py
When a listing was added or removed, also update sitemap.xml (this script
prints the <url> block for you). scripts/site-test/checks.py fails when a
generated page no longer matches what this script would write.
"""
import json, os, re, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = open(os.path.join(ROOT, "property-detail.html"), encoding="utf-8").read()
DATA = json.load(open(os.path.join(ROOT, "data", "listings.json"), encoding="utf-8"))
SITE = "https://sabanrealty.com"


def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def sub_attr(s, pattern, value):
    """Replace the content/href value inside a tag, escaping the value."""
    return re.sub(pattern, lambda m: m.group(1) + html.escape(value, quote=True) + m.group(2), s, count=1)


def page_path(p, kind):
    """Clean URL path ('properties/<id>/' or 'rentals/<id>/') for a listing."""
    return f"{'rentals' if kind == 'rental' else 'properties'}/{p['id']}/"


def render_page(p, kind):
    """Return the generated page HTML for one listing. kind = 'sale' | 'rental'"""
    is_rental = kind == "rental"
    clean = page_path(p, kind)
    url = f"{SITE}/{clean}"
    title = f"{p['title']} | Saban Realty"
    price = p.get("nightlyRateFormatted") if is_rental else p.get("priceFormatted")
    desc = f"{p['title']} - {p.get('location','Saba')}. {price}. View details, photos, and inquire about this {p.get('type','property')} on Saba Island."
    img = (p.get("images") or [f"{SITE}/images/website-photos/saba-island-drone.jpg"])[0]

    h = TEMPLATE

    # 0. The bare engine template carries a noindex (it shouldn't be indexed itself) —
    #    generated listing pages MUST be indexable, so strip it here.
    noindex = ('  <!-- Bare engine template: not for indexing. '
               'generate-listing-pages.py strips this on generated pages. -->\n'
               '  <meta name="robots" content="noindex">\n')
    assert noindex in h, "noindex block not found in template — check property-detail.html head"
    h = h.replace(noindex, "", 1)

    # 1. <base> + window.__LISTING__ right after the viewport meta
    viewport_meta = '<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">'
    inject = (
        viewport_meta + '\n'
        '  <base href="/">\n'
        f'  <script>window.__LISTING__ = {{"id":"{p["id"]}","type":"{kind}"}};</script>'
    )
    assert viewport_meta in h, "viewport meta anchor not found in template — check property-detail.html head"
    h = h.replace(viewport_meta, inject, 1)

    # 2. baked head SEO
    h = re.sub(r"<title>.*?</title>", lambda m: f"<title>{html.escape(title)}</title>", h, count=1)
    h = sub_attr(h, r'(<meta name="description" content=")[^"]*(">)', desc)
    h = sub_attr(h, r'(<meta property="og:title" content=")[^"]*(">)', title)
    h = sub_attr(h, r'(<meta property="og:description" content=")[^"]*(">)', desc)
    h = sub_attr(h, r'(<meta property="og:image" content=")[^"]*(">)', img)
    h = sub_attr(h, r'(<meta property="og:url" content=")[^"]*(">)', url)
    h = sub_attr(h, r'(<meta property="og:type" content=")[^"]*(">)', "article")
    h = sub_attr(h, r'(<meta name="twitter:title" content=")[^"]*(">)', title)
    h = sub_attr(h, r'(<meta name="twitter:description" content=")[^"]*(">)', desc)
    h = sub_attr(h, r'(<meta name="twitter:image" content=")[^"]*(">)', img)
    h = sub_attr(h, r'(<link rel="canonical" href=")[^"]*(">)', url)

    # 3. baked RealEstateListing / LodgingBusiness JSON-LD (no-JS fallback)
    ld = {
        "@context": "https://schema.org",
        "@type": "LodgingBusiness" if is_rental else "RealEstateListing",
        "name": p["title"],
        "description": strip_html(p.get("description")),
        "url": url,
        "image": p.get("images", [])[:10],
        "address": {"@type": "PostalAddress", "addressLocality": p.get("location", "Saba"),
                    "addressRegion": "Saba", "addressCountry": "BQ"},
    }
    if not is_rental and p.get("price", 0) > 0:
        avail = ("https://schema.org/SoldOut" if p.get("status") == "sold"
                 else "https://schema.org/LimitedAvailability" if p.get("detailStatus") == "under-contract"
                 else "https://schema.org/InStock")
        ld["offers"] = {"@type": "Offer", "price": p["price"], "priceCurrency": "USD",
                        "url": url, "availability": avail}
    if p.get("bedrooms", 0) > 0:
        ld["numberOfRooms"] = p["bedrooms"]
    blocks = '  <script type="application/ld+json">\n  ' + json.dumps(ld, ensure_ascii=False) + "\n  </script>\n"

    # VideoObject schema for property tours (eligible for video rich results).
    # uploadDate comes from each video's real YouTube publish date (in listings.json).
    for v in (p.get("videos") or []):
        vid = v.get("id")
        if not vid:
            continue
        vo = {
            "@context": "https://schema.org",
            "@type": "VideoObject",
            "name": f"{p['title']} — {v.get('label', 'Property Tour')}",
            "description": f"Video tour of {p['title']} in {p.get('location', 'Saba')}, Caribbean Netherlands, from Saban Realty.",
            "thumbnailUrl": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "embedUrl": f"https://www.youtube.com/embed/{vid}",
            "contentUrl": f"https://www.youtube.com/watch?v={vid}",
        }
        if v.get("uploadDate"):
            vo["uploadDate"] = v["uploadDate"]
        blocks += '  <script type="application/ld+json">\n  ' + json.dumps(vo, ensure_ascii=False) + "\n  </script>\n"

    h = h.replace("</head>", blocks + "</head>", 1)

    # 4. skip-link must not be hijacked by <base>
    h = h.replace('<a href="#main-content" class="skip-to-content">',
                  f'<a href="/{clean}#main-content" class="skip-to-content">', 1)

    return h


def visible_pages():
    """(listing, kind) for every listing that gets a generated page."""
    return ([(p, "sale") for p in DATA["properties"] if not p.get("hidden")] +
            [(p, "rental") for p in DATA["rentals"] if not p.get("hidden")])


def build_page(p, kind):
    """Write the generated page for one listing; return its clean path."""
    clean = page_path(p, kind)
    out_dir = os.path.join(ROOT, *clean.rstrip("/").split("/"))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_page(p, kind))
    return clean


def main():
    pages = []
    for p, kind in visible_pages():
        prio = 0.7 if kind == "rental" else (0.8 if p.get("status") != "sold" else 0.5)
        pages.append((build_page(p, kind), prio))

    print(f"Generated {len(pages)} listing pages.\n")
    print("Sitemap <url> entries (replace the old property-detail.html?id= block):\n")
    for clean, prio in pages:
        print(f"  <url>\n    <loc>{SITE}/{clean}</loc>\n    <lastmod>2026-06-10</lastmod>\n"
              f"    <changefreq>monthly</changefreq>\n    <priority>{prio}</priority>\n  </url>")


if __name__ == "__main__":
    main()
