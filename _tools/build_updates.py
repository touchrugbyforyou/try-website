#!/usr/bin/env python3
"""Build TRY's site pages: the Updates posts plus the pages in _pages/.

Pages live in _pages/<slug>.html: a short header (title, slug,
description, and optionally "nodialog: yes") followed by the page body.
Each is written to <slug>/index.html with the shared header, menu and footer.

Posts live in _updates/YYYY-MM-DD-slug.md with a short header:

    ---
    title: Post title
    slug: url-slug
    date: 2026-11-28
    description: One sentence for search results and link previews.
    ---

Run from the repo root:  python3 _tools/build_updates.py
It writes updates/index.html, updates/<slug>/index.html, feed.xml and
sitemap.xml, and refreshes the "Latest updates" block on the homepage.
"""
import datetime
import glob
import html
import os
import re

import markdown

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://touchrugbyforyou.org"
GIVEBUTTER = "https://givebutter.com/touch-rugby-for-you"

# Donation pop-up and Givebutter library, copied from index.html so every page opens the same form.
GB_SCRIPT = '  <script async src="https://widgets.givebutter.com/latest.umd.cjs?acct=2XNsycmCePTp1ATm&amp;p=other"></script>\n'
DONATE_DIALOG = '  <dialog id="donate-dialog" class="donate-dialog" aria-labelledby="donate-title">\n    <button type="button" class="game-close" data-close-donate aria-label="Close">&times;</button>\n    <h2 id="donate-title">Support TRY</h2>\n    <p class="donate-intro">Every gift goes into the scholarship fund. TRY is a 501(c)(3), <span style="white-space:nowrap">EIN 43-2815674</span>.</p>\n    <div class="donate-form"><givebutter-widget id="j2Oxr8"></givebutter-widget></div>\n    <p class="donate-other"><strong>Prefer to give by check or bank transfer (ACH)?</strong><br>Email <a href="mailto:contact@touchrugbyforyou.org?subject=Donating%20by%20check%20or%20ACH" data-goatcounter-click="donate-check-ach" data-goatcounter-title="Asked about check/ACH donation">contact@touchrugbyforyou.org</a> and we\'ll send you the details.</p>\n    <p class="donate-alt">Form not loading? <a href="https://givebutter.com/touch-rugby-for-you" rel="noopener" data-goatcounter-click="donate-dialog-link" data-goatcounter-title="Donate dialog fallback link">Donate on Givebutter</a>.</p>\n  </dialog>\n  <script>\n    // Donate buttons open the donation pop-up; without dialog support they go to the Givebutter page.\n    (function () {\n      var dlg = document.getElementById(\'donate-dialog\');\n      if (!dlg || typeof dlg.showModal !== \'function\') return;\n      document.addEventListener(\'click\', function (e) {\n        var link = e.target.closest && e.target.closest(\'[data-gb-donate]\');\n        if (link) { e.preventDefault(); dlg.showModal(); }\n      });\n      dlg.querySelector(\'[data-close-donate]\').addEventListener(\'click\', function () { dlg.close(); });\n      dlg.addEventListener(\'click\', function (e) { if (e.target === dlg) dlg.close(); });\n    })();\n  </script>\n'


NAV = [("About", "/about/"), ("Scholarships", "/scholarships/"), ("Get involved", "/get-involved/"),
       ("Updates", "/updates/"), ("FAQ", "/faq/")]


def nav_html(current=None, indent="        "):
    items = []
    for label, href in NAV:
        cur = ' aria-current="page"' if current == href else ""
        items.append(f'{indent}  <li><a href="{href}"{cur}>{label}</a></li>')
    items.append(f'{indent}  <li><a class="nav-donate" href="/donate/" data-gb-donate data-goatcounter-click="donate-nav" '
                 f'data-goatcounter-title="Clicked Donate (nav)">Donate</a></li>')
    return f"{indent}<ul>\n" + "\n".join(items) + f"\n{indent}</ul>"


def read_pages():
    pages = []
    for path in sorted(glob.glob(os.path.join(ROOT, "_pages", "*.html"))):
        text = open(path, encoding="utf-8").read()
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        if not m:
            raise SystemExit(f"{path}: missing --- header")
        meta = {}
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        for key in ("title", "slug", "description"):
            if key not in meta:
                raise SystemExit(f"{path}: header needs '{key}'")
        meta["body"] = m.group(2).rstrip("\n")
        pages.append(meta)
    return pages


def faq_jsonld(body):
    """FAQPage structured data built from the page's <details> questions."""
    import json
    def clean(t):
        t = re.sub(r"</li>\s*<li>", "; ", t)
        t = re.sub(r"<[^>]+>", " ", t)
        return re.sub(r"\s+", " ", html.unescape(t)).replace(" :", ":").replace(" ;", ";").replace(" .", ".").strip()
    qs = re.findall(r"<summary>(.*?)</summary>(.*?)</details>", body, re.S)
    data = {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": clean(q),
                            "acceptedAnswer": {"@type": "Answer", "text": clean(a)}} for q, a in qs]}
    return '  <script type="application/ld+json">\n' + json.dumps(data, indent=2, ensure_ascii=False) + "\n  </script>\n"


def read_posts():
    posts = []
    for path in sorted(glob.glob(os.path.join(ROOT, "_updates", "*.md"))):
        text = open(path, encoding="utf-8").read()
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        if not m:
            raise SystemExit(f"{path}: missing --- header")
        meta = {}
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        for key in ("title", "slug", "date", "description"):
            if key not in meta:
                raise SystemExit(f"{path}: header needs '{key}'")
        meta["date_obj"] = datetime.date.fromisoformat(meta["date"])
        meta["body"] = markdown.markdown(m.group(2), extensions=["extra"])
        posts.append(meta)
    posts.sort(key=lambda p: p["date_obj"], reverse=True)
    return posts


def nice_date(d):
    return d.strftime("%B %-d, %Y")


def css_version():
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    m = re.search(r'styles\.css\?v=([\w]+)', idx)
    return m.group(1) if m else "1"


def page(title, description, canonical, body, og_type="website", current=None, dialog=True, head_extra=""):
    t, d = html.escape(title), html.escape(description)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <!-- Google tag (Google Ads conversion tracking) -->
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-TVF2M5G8"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    // Conversions: Donate button clicks and contact or volunteer email clicks
    document.addEventListener('click', function (e) {{
      var a = e.target.closest && e.target.closest('a, button');
      if (!a) return;
      var href = a.getAttribute('href') || '';
      if (a.hasAttribute('data-gb-donate') || /givebutter\.com\/touch-rugby-for-you/.test(href)) {{
        gtag('event', 'conversion', {{'send_to': 'AW-18661990162/RgBcCKmPiNcdEJK-3cJF'}});
      }} else if (href.indexOf('mailto:contact@touchrugbyforyou.org') === 0) {{
        gtag('event', 'conversion', {{'send_to': 'AW-18661990162/GKicCKyPiNcdEJK-3cJF'}});
      }}
    }}, true);
  </script>
  <title>{t}</title>
  <meta name="description" content="{d}">
  <link rel="canonical" href="{canonical}">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <meta name="theme-color" content="#123F2A">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="Touch Rugby for You">
  <meta property="og:title" content="{t}">
  <meta property="og:description" content="{d}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{SITE}/og-image.png">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="alternate" type="application/rss+xml" title="TRY updates" href="/feed.xml">
  <link rel="preload" href="/fonts/bricolage-grotesque.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="/fonts/figtree.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="/styles.css?v={css_version()}">
{GB_SCRIPT}{head_extra}</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="/" aria-label="Touch Rugby for You, home">
        <img src="/favicon.svg" alt="" width="32" height="32">
        <span>Touch Rugby for You</span>
      </a>
      <nav aria-label="Main">
{nav_html(current)}
      </nav>
    </div>
  </header>
  <main id="main">
{body}
  </main>
  <footer class="site-footer">
    <div class="wrap">
      <p>Touch Rugby for You is a nonprofit public benefit corporation and a 501(c)(3) tax-exempt organization. EIN (Charity ID): 43-2815674.</p>
      <p>566 Lombard St. #3, San Francisco, CA 94133</p>
      <p><a class="footer-link" href="https://www.instagram.com/touchrugbyforyou/" rel="noopener">@touchrugbyforyou</a> &middot; <a class="footer-link" href="https://www.linkedin.com/company/touch-rugby-for-you/" rel="noopener">LinkedIn</a> &middot; <a class="footer-link" href="/feed.xml">RSS</a></p>
      <p><a class="footer-link" href="/what-is-touch-rugby/">What is touch rugby?</a></p>
      <p class="seal-footer"><a class="candid-seal" href="https://app.candid.org/profile/16791278/touch-rugby-for-you-43-2815674/?pkId=898a40c8-8865-44ac-a9d6-4d2c66f50550" target="_blank" rel="noopener" data-goatcounter-click="candid-footer-updates" data-goatcounter-title="Clicked Candid seal (candid-footer-updates)"><img src="https://widgets.guidestar.org/prod/v1/pdp/transparency-seal/16791278/svg" alt="Candid 2026 Bronze Seal of Transparency for Touch Rugby for You" loading="lazy"></a></p>
      <p>&copy; {datetime.date.today().year} Touch Rugby for You</p>
    </div>
  </footer>
{DONATE_DIALOG if dialog else ""}  <script data-goatcounter="https://touchrugbyforyou.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body>
</html>
"""


def with_popup(content):
    """Mark every link to /donate/ so it opens the donation pop-up (the page itself is the fallback)."""
    return re.sub(r'<a ((?:(?!data-gb-donate)[^>])*?)href="/donate/"(?![^>]*data-gb-donate)',
                  r'<a \1href="/donate/" data-gb-donate', content)


def write(rel, content):
    if rel.endswith(".html"):
        content = with_popup(content)
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def build():
    posts = read_posts()

    for p in posts:
        url = f"{SITE}/updates/{p['slug']}/"
        body = f"""    <article class="band post">
      <div class="wrap post-wrap">
        <p class="post-meta"><a href="/updates/">Updates</a> &middot; <time datetime="{p['date']}">{nice_date(p['date_obj'])}</time></p>
        <h1>{html.escape(p['title'])}</h1>
        <div class="post-body">
{p['body']}
        </div>
        <p class="post-cta"><a class="btn btn-primary" href="/donate/" data-goatcounter-click="donate-post-{p['slug']}" data-goatcounter-title="Clicked Donate (post: {html.escape(p['slug'])})">Donate to TRY</a></p>
      </div>
    </article>"""
        write(f"updates/{p['slug']}/index.html",
              page(f"{p['title']} | Touch Rugby for You", p["description"], url, body, "article", current="/updates/"))

    items = "\n".join(
        f"""          <li>
            <time datetime="{p['date']}">{nice_date(p['date_obj'])}</time>
            <h2><a href="/updates/{p['slug']}/">{html.escape(p['title'])}</a></h2>
            <p>{html.escape(p['description'])}</p>
          </li>""" for p in posts)
    body = f"""    <section class="band post">
      <div class="wrap post-wrap">
        <h1>Updates</h1>
        <p class="lede-dark">News from Touch Rugby for You: scholarships, fundraising, and what we're working on.</p>
        <ul class="post-list">
{items}
        </ul>
      </div>
    </section>"""
    write("updates/index.html",
          page("Updates | Touch Rugby for You",
               "News from Touch Rugby for You: scholarships, fundraising, and what we're working on.",
               f"{SITE}/updates/", body, current="/updates/"))

    pages = read_pages()
    for pg in pages:
        href = f"/{pg['slug']}/"
        extra = faq_jsonld(pg["body"]) if pg["slug"] == "faq" else ""
        write(f"{pg['slug']}/index.html",
              page(f"{pg['title']} | Touch Rugby for You", pg["description"], f"{SITE}{href}", pg["body"],
                   current=href, dialog=pg.get("nodialog") != "yes", head_extra=extra))

    # RSS feed
    def rfc822(d):
        return datetime.datetime(d.year, d.month, d.day, 12).strftime("%a, %d %b %Y %H:%M:%S +0000")
    feed_items = "\n".join(
        f"""    <item>
      <title>{html.escape(p['title'])}</title>
      <link>{SITE}/updates/{p['slug']}/</link>
      <guid>{SITE}/updates/{p['slug']}/</guid>
      <pubDate>{rfc822(p['date_obj'])}</pubDate>
      <description>{html.escape(p['description'])}</description>
    </item>""" for p in posts)
    write("feed.xml", f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Touch Rugby for You: Updates</title>
    <link>{SITE}/updates/</link>
    <description>News from Touch Rugby for You.</description>
{feed_items}
  </channel>
</rss>
""")

    # Sitemap
    today = datetime.date.today().isoformat()
    newest = posts[0]["date"] if posts else today
    urls = [(f"{SITE}/", today)]
    urls += [(f"{SITE}/{pg['slug']}/", today) for pg in pages]
    urls += [(f"{SITE}/updates/", newest)]
    urls += [(f"{SITE}/updates/{p['slug']}/", p["date"]) for p in posts]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n" for u, d in urls)
          + "</urlset>\n")

    # Homepage "Latest updates" block (between the markers)
    idx_path = os.path.join(ROOT, "index.html")
    idx = open(idx_path, encoding="utf-8").read()
    cards = "\n".join(
        f"""            <li>
              <time datetime="{p['date']}">{nice_date(p['date_obj'])}</time>
              <h3><a href="/updates/{p['slug']}/">{html.escape(p['title'])}</a></h3>
              <p>{html.escape(p['description'])}</p>
            </li>""" for p in posts[:3])
    block = f"""<!-- updates:start -->
    <section class="band" id="updates">
      <div class="wrap two-col">
        <h2>Latest updates</h2>
        <div>
          <ul class="post-list">
{cards}
          </ul>
          <p><a href="/updates/">All updates</a></p>
        </div>
      </div>
    </section>
    <!-- updates:end -->"""
    new_idx, n = re.subn(r"<!-- updates:start -->.*?<!-- updates:end -->", block, idx, flags=re.S)
    if n != 1:
        raise SystemExit("index.html needs one <!-- updates:start --> ... <!-- updates:end --> block")
    new_idx, n = re.subn(r"<!-- nav:start -->.*?<!-- nav:end -->",
                         lambda m: "<!-- nav:start -->\n" + nav_html() + "\n        <!-- nav:end -->", new_idx, flags=re.S)
    if n != 1:
        raise SystemExit("index.html needs one <!-- nav:start --> ... <!-- nav:end --> block")
    new_idx = with_popup(new_idx)
    with open(idx_path, "w", encoding="utf-8") as f:
        f.write(new_idx)

    print(f"Built {len(pages)} page(s) and {len(posts)} post(s).")


if __name__ == "__main__":
    build()
