#!/usr/bin/env python3
"""Builds betonyapp.com: src/pages/*.md -> <path>/index.html, plus sitemap.xml and robots.txt.

    python3 build.py            # writes the site into the repo root
    python3 build.py --check    # fails if the built files are not up to date

Each page is a small Markdown file with a header block:

    title: POTS symptom tracker — Betony
    description: ...
    path: pots-symptom-tracker/
    kind: guide            # optional: guide | article (adds Article markup and a date line)
    updated: 2026-11-18    # optional, shown on guides and articles, used in the sitemap
    ---
    # Heading
    Paragraph with **bold** and [links](/privacy/).
    - list item

Only what the pages use is supported: #/## headings, paragraphs, "- " lists,
**bold**, [text](url). Everything else is escaped, never interpreted.
Links are root-relative: the site lives at the domain root.
"""
import datetime
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
PAGES = ROOT / "src" / "pages"
SITE_NAME = "Betony"
SITE_URL = "https://betonyapp.com/"
APP_STORE_URL = "https://apps.apple.com/us/app/betony-symptom-tracker/id6813134795"
# App Store Connect campaign links: Analytics > Acquisition > Campaigns shows installs per `ct`.
# `pt` is the developer account's provider id. A campaign name is at most 30 characters.
CAMPAIGN_PROVIDER = "129329630"


def campaign(meta: dict) -> str:
    """One campaign per page, so App Analytics can tell which page sent the visitor."""
    slug = meta["path"].strip("/").replace("-symptom-tracker", "-tracker") or "home"
    name = "site-" + slug
    if len(name) > 30:
        raise ValueError(f"campaign name over 30 characters: {name}")
    # No mt=8: the App Store redirects to drop it and keeps pt and ct.
    return f"pt={CAMPAIGN_PROVIDER}&ct={name}"

NAV = [("Home", ""), ("Guides", "guides/"), ("About", "about/"), ("Privacy Policy", "privacy/"), ("Support", "support/")]

CONDITIONS = [
    ("POTS", "pots-symptom-tracker/", "what-is-pots/",
     "Dizziness on standing, heart rate lying and standing, salt and fluids."),
    ("Endometriosis", "endometriosis-symptom-tracker/", "what-is-endometriosis/",
     "Pelvic and period pain, bleeding level, endo belly, cycle day."),
    ("Fibromyalgia", "fibromyalgia-symptom-tracker/", "what-is-fibromyalgia/",
     "Widespread pain, fibro fog, morning stiffness, sleep quality."),
    ("Lupus", "lupus-flare-tracker/", "what-is-lupus/",
     "Joint pain, rashes, fatigue, temperature, sun exposure."),
    ("ME/CFS", "me-cfs-symptom-tracker/", "what-is-me-cfs/",
     "PEM crashes, physical, mental and social exertion, morning energy."),
]

# The hero month: wellbeing 1-5 per day (None = not logged), "f" marks a flare day.
# September 2026 starts on a Tuesday. Mirrors the app's Calendar tab.
READING = [
    ("How is POTS diagnosed?", "how-is-pots-diagnosed/"),
    ("How is ME/CFS diagnosed?", "how-is-me-cfs-diagnosed/"),
    ("ME vs CFS: is there a difference?", "me-vs-cfs/"),
    ("What is post-exertional malaise?", "post-exertional-malaise/"),
    ("What is a lupus flare?", "lupus-flare/"),
    ("Is ME/CFS a disability?", "is-me-cfs-a-disability/"),
    ("Fibromyalgia symptoms", "fibromyalgia-symptoms/"),
]


def app_store_button(extra: str = "") -> str:
    return f'<a class="button{extra}" href="{APP_STORE_URL}">Download on the App Store</a>'


def home() -> str:
    rows = "\n".join(
        f'    <li><strong>{name}</strong><span>{what}</span><span class="links">'
        f'<a href="/{guide}">{name} tracker</a>'
        f'<a href="/{article}">What is {name if name.isupper() or "/" in name else name.lower()}?</a></span></li>'
        for name, guide, article, what in CONDITIONS)
    reading = "\n".join(f'      <li><a href="/{path}">{title}</a></li>' for title, path in READING)
    return f"""<section class="wrap hero">
  <div>
    <h1>A symptom tracker for flare days.</h1>
    <p class="lede">Betony is an iPhone app for people with POTS, endometriosis, fibromyalgia, lupus and ME/CFS. A full day takes under 30 seconds to log, with big buttons and no typing.</p>
    <p class="act"><a class="button" href="{APP_STORE_URL}">Download on the App Store</a><span class="small">Free. No account, no sign-up.</span></p>
  </div>
  <figure class="phone">
    <picture><source srcset="/img/1-today-dark.jpg" media="(prefers-color-scheme: dark)"><img src="/img/1-today-light.jpg" width="640" height="1391" alt="Betony's Today screen: overall wellbeing from 1 to 5, a flare day toggle and a list of symptoms with severity"></picture>
  </figure>
</section>

<section class="try" aria-labelledby="q">
  <div class="wrap">
    <div>
      <h2 id="q">How is today?</h2>
      <p class="intro">This is the first thing Betony asks. Try it here. Nothing you tap on this page is saved or sent.</p>
      <div class="scale" role="group" aria-labelledby="q">
        <button type="button" aria-pressed="false" data-v="1" aria-label="1, very low">1</button>
        <button type="button" aria-pressed="false" data-v="2" aria-label="2, low">2</button>
        <button type="button" aria-pressed="false" data-v="3" aria-label="3, okay">3</button>
        <button type="button" aria-pressed="false" data-v="4" aria-label="4, good">4</button>
        <button type="button" aria-pressed="false" data-v="5" aria-label="5, very good">5</button>
      </div>
      <div class="ends" aria-hidden="true"><span>Very low</span><span>Very good</span></div>
      <button type="button" class="flare" aria-pressed="false">Flare day</button>
      <p class="say" id="say" aria-live="polite">Tap a number to see what a logged day looks like.</p>
    </div>
    <aside class="month" aria-label="Example month">
      <h3>December <span id="count">17 of 19 days logged</span></h3>
      <div class="grid" id="grid" aria-hidden="true"></div>
      <p class="small">Two days are empty and stay empty. Betony has no streaks.</p>
    </aside>
  </div>
</section>

<section class="wrap features" aria-labelledby="f-title">
  <h2 id="f-title">Log the day, see the month, take a report to your doctor.</h2>

  <div class="row">
    <figure class="phone"><picture><source srcset="/img/2-calendar-dark.jpg" media="(prefers-color-scheme: dark)"><img loading="lazy" src="/img/2-calendar-light.jpg" width="640" height="1391" alt="Betony's Calendar screen: a month where each logged day is coloured by wellbeing and flare days are outlined"></picture></figure>
    <div>
      <h3>Your month at a glance</h3>
      <p>Each logged day takes the colour of its wellbeing score, and flare days get an outline. Missed a day? Open it and log it later.</p>
      <p class="tag">Free</p>
    </div>
  </div>

  <div class="row flip">
    <figure class="phone"><picture><source srcset="/img/3-trends-90d-dark.jpg" media="(prefers-color-scheme: dark)"><img loading="lazy" src="/img/3-trends-90d-light.jpg" width="640" height="1391" alt="Betony's Trends screen: 90 days of dizziness with each day's real high and low"></picture></figure>
    <div>
      <h3>Real highs and lows, never averaged away</h3>
      <p>Charts show what you logged, day by day. Put a symptom next to sleep quality, cycle day or any other number you track.</p>
      <p class="tag">Extended trends in Pro</p>
    </div>
  </div>

  <div class="row">
    <figure class="phone"><picture><source srcset="/img/4-report-preview-dark.jpg" media="(prefers-color-scheme: dark)"><img loading="lazy" src="/img/4-report-preview-light.jpg" width="640" height="1391" alt="Betony's Report screen: a preview of a printable symptom report with charts per symptom"></picture></figure>
    <div>
      <h3>A report your doctor can read in a minute</h3>
      <p>Months of tracking on a few pages: top symptoms, flares and the medication log. No more rebuilding your history from memory in a 15-minute appointment.</p>
      <p class="tag">Pro</p>
    </div>
  </div>
</section>

<section class="price" aria-labelledby="p-title">
  <div class="wrap">
    <h2 id="p-title">Tracking is free. Pro adds reports.</h2>
    <div class="plans">
      <div>
        <h3>Free</h3>
        <p class="soft">Not a trial.</p>
        <ul><li>Daily logging: symptoms, flare days, medications, notes</li><li>Full history and calendar</li><li>Export to CSV</li></ul>
      </div>
      <div>
        <h3>Betony Pro</h3>
        <p class="soft">Monthly, yearly or a one-time purchase. Prices are shown in the App Store.</p>
        <ul><li>Doctor reports</li><li>Extended trends</li><li>Cancel anytime; your data stays</li></ul>
      </div>
    </div>
  </div>
</section>

<section class="wrap cond" aria-labelledby="c-title">
  <h2 id="c-title">Set up for your condition</h2>
  <p>Pick a condition during setup and Betony fills in the symptoms and numbers people with it tend to track. Change any of it later.</p>
  <ul class="cond-list">
{rows}
  </ul>
  <div class="more">
    <h3>More reading</h3>
    <ul>
{reading}
    </ul>
  </div>
</section>

<section class="wrap faq" aria-labelledby="q-title">
  <h2 id="q-title">Questions</h2>
  <details><summary>Do I need an account?</summary><p>No. There is no sign-up. Everything you log is stored on your iPhone.</p></details>
  <details><summary>What data does Betony collect?</summary><p>None. The App Store privacy label says "Data Not Collected".</p></details>
  <details><summary>What if I miss days?</summary><p>They stay empty. You can open any past day and log it later. There are no streaks.</p></details>
  <details><summary>Do I have to fill in everything?</summary><p>No. Every field can be skipped. A symptom you leave alone counts as not logged, never as zero.</p></details>
  <details><summary>Does Betony give medical advice?</summary><p>No. Betony records what you log. It is not a medical device and does not diagnose or recommend treatment.</p></details>
  <details><summary>Which phones does it run on?</summary><p>iPhone with iOS 17 or later.</p></details>
</section>

<section class="close" aria-labelledby="e-title">
  <div class="wrap">
    <h2 id="e-title">Start with one tap a day.</h2>
    <a class="button" href="{APP_STORE_URL}">Download on the App Store</a>
  </div>
</section>
<script src="/home.js" defer></script>
"""


TOPICS = [("POTS", ("pots",)), ("endometriosis", ("endometriosis",)), ("fibromyalgia", ("fibromyalgia",)),
          ("lupus", ("lupus",)), ("ME/CFS", ("me-cfs", "me-vs-cfs", "post-exertional"))]


def topic(path: str) -> str:
    return next((name for name, keys in TOPICS if any(k in path for k in keys)), "")


def related(meta: dict, pages: list[dict]) -> str:
    """Other pages about the same condition, so no post is a dead end."""
    name = topic(meta["path"])
    others = [m for m in pages if m.get("kind") and m["path"] != meta["path"] and topic(m["path"]) == name]
    if not name or not others:
        return ""
    rows = "\n".join(f'<li><a href="/{m["path"]}">{html.escape(m["heading"])}</a></li>'
                     for m in sorted(others, key=lambda m: (m["kind"] != "article", m["path"])))
    return (f'<nav class="related" aria-labelledby="related-title">\n'
            f'<h2 id="related-title">More on {name}</h2>\n<ul>\n{rows}\n</ul>\n</nav>')


def strip() -> str:
    """One line about the app, placed mid-article. The full block stays at the end."""
    return ('<aside class="strip" aria-label="About Betony">'
            '<p>Betony is a free iPhone symptom tracker. No account, and what you log stays on your phone.</p>'
            f'<a href="{APP_STORE_URL}">Get the app</a></aside>')


def cta(meta: dict) -> str:
    return f"""<aside class="cta" aria-label="Get Betony">
<img src="/img/icon.png" width="64" height="64" alt="">
<div>
<p class="cta-title">Betony: Symptom Tracker</p>
<p>Log a day in under 30 seconds. No account, data stays on your iPhone.</p>
{app_store_button(" button-small")}
</div>
</aside>"""


def inline(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                  lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', escaped)


def body(markdown: str) -> str:
    out, paragraph, items = [], [], []

    def flush():
        if paragraph:
            out.append(f"<p>{inline(' '.join(paragraph))}</p>")
            paragraph.clear()
        if items:
            out.append("<ul>\n" + "\n".join(f"<li>{inline(i)}</li>" for i in items) + "\n</ul>")
            items.clear()

    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
        elif stripped.startswith("## "):
            flush(); out.append(f"<h2>{inline(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            flush(); out.append(f"<h1>{inline(stripped[2:])}</h1>")
        elif stripped.startswith("- "):
            if paragraph:
                flush()
            items.append(stripped[2:])
        else:
            if items:
                flush()
            paragraph.append(stripped)
    flush()
    return "\n".join(out)


def json_ld(data: dict) -> str:
    text = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{text}\n</script>\n'


def structured_data(meta: dict, url: str) -> str:
    if meta["path"] == "":
        return json_ld({
            "@context": "https://schema.org", "@type": "MobileApplication",
            "name": "Betony: Symptom Tracker", "operatingSystem": "iOS",
            "applicationCategory": "HealthApplication", "url": SITE_URL,
            "downloadUrl": APP_STORE_URL, "description": meta["description"],
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        })
    if meta.get("kind") in ("guide", "article"):
        return json_ld({
            "@context": "https://schema.org", "@type": "Article",
            "headline": meta["heading"], "description": meta["description"],
            "mainEntityOfPage": url, "dateModified": meta["updated"],
            "author": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL + "about/"},
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
        })
    return ""


def dateline(meta: dict) -> str:
    if meta.get("kind") not in ("guide", "article"):
        return ""
    day = datetime.date.fromisoformat(meta["updated"])
    return f'<p class="small">By <a href="/about/">{SITE_NAME}</a>. Updated <time datetime="{day.isoformat()}">{day:%B} {day.day}, {day.year}</time></p>\n'


def page(meta: dict, markdown: str, pages: list[dict]) -> str:
    is_404 = meta["path"] == "404"
    is_home = meta["path"] == ""
    kind = meta.get("kind")
    url = SITE_URL + ("" if is_404 else meta["path"])
    if is_home:
        content = home()
    else:
        content = body(markdown)
        # The date line goes right under the page heading.
        content = re.sub(r"(</h1>\n)", lambda m: m.group(1) + dateline(meta), content, count=1)
        if kind:
            # Back to the index above the heading, the app line before the third section.
            content = '<p class="crumb"><a href="/guides/">Guides</a></p>\n' + content
            parts = content.split("<h2>")
            if len(parts) > 4:
                content = "<h2>".join(parts[:3]) + strip() + "\n<h2>" + "<h2>".join(parts[3:])
        content = f'<article class="prose">\n{content}\n</article>'
        if kind:
            content += "\n" + related(meta, pages) + "\n" + cta(meta)
    nav = "\n".join(f'<li><a href="/{p}">{name}</a></li>' for name, p in NAV)
    seo = "" if is_404 else (
        f'<link rel="canonical" href="{url}">\n'
        f'<meta property="og:type" content="{"article" if kind else "website"}">\n'
        f'<meta property="og:site_name" content="{SITE_NAME}">\n'
        f'<meta property="og:title" content="{html.escape(meta["title"])}">\n'
        f'<meta property="og:description" content="{html.escape(meta["description"])}">\n'
        f'<meta property="og:url" content="{url}">\n'
        f'<meta property="og:image" content="{SITE_URL}img/1-today-light.jpg">\n'
        f'<meta name="apple-itunes-app" content="app-id=6813134795, affiliate-data={html.escape(campaign(meta))}">\n'
        + structured_data(meta, url))
    robots = '<meta name="robots" content="noindex">\n' if is_404 else ""
    if is_home:
        # Google Search Console ownership; keep it, or the property stops being verified.
        robots += '<meta name="google-site-verification" content="K2qzudUGoRobqem0MvwjoKvL5TuLfc5GnV8nQp2NCn0">\n'

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#FAF6F0" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#181611" media="(prefers-color-scheme: dark)">
<meta name="description" content="{html.escape(meta['description'])}">
{robots}<title>{html.escape(meta['title'])}</title>
{seo}<link rel="icon" href="/favicon.png" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;600;700&display=swap">
<link rel="stylesheet" href="/styles.css">
</head>
<body class="{'home' if is_home else 'inner' + (' index' if meta['path'] == 'guides/' else '') + (' post' if kind else '')}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
<a class="brand" href="/"><img src="/img/icon.png" width="36" height="36" alt="">Betony</a>
<nav aria-label="Main"><a href="/guides/">Guides</a><a class="button button-small" href="{APP_STORE_URL}">Get the app</a></nav>
</header>
<main id="main">
{content}
</main>
<footer class="site-footer">
<nav aria-label="Site">
<ul>
{nav}
</ul>
</nav>
<p class="small">Betony records what you log. It is not a medical device and does not give medical advice.</p>
</footer>
</body>
</html>
"""


def read_pages() -> list[dict]:
    pages = []
    for source in sorted(PAGES.glob("*.md")):
        header, _, markdown = source.read_text(encoding="utf-8").partition("\n---\n")
        meta = {key.strip(): value.strip() for key, _, value in
                (line.partition(":") for line in header.strip().splitlines())}
        heading = next((l.strip()[2:] for l in markdown.splitlines() if l.strip().startswith("# ")), meta["title"])
        meta["heading"] = heading
        meta["markdown"] = markdown
        pages.append(meta)
    return pages


def sitemap(pages: list[dict]) -> str:
    rows = []
    for meta in sorted(pages, key=lambda m: m["path"]):
        if meta["path"] == "404":
            continue
        lastmod = f"<lastmod>{meta['updated']}</lastmod>" if "updated" in meta else ""
        rows.append(f"<url><loc>{SITE_URL}{meta['path']}</loc>{lastmod}</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(rows) + "\n</urlset>\n")


def build() -> dict[pathlib.Path, str]:
    pages = read_pages()
    files = {}
    for meta in pages:
        target = ROOT / "404.html" if meta["path"] == "404" else ROOT / meta["path"] / "index.html"
        # Every App Store link on the page carries that page's campaign.
        files[target] = page(meta, meta["markdown"], pages).replace(
            f'href="{APP_STORE_URL}"', f'href="{APP_STORE_URL}?{html.escape(campaign(meta))}"')
    files[ROOT / "sitemap.xml"] = sitemap(pages)
    files[ROOT / "robots.txt"] = f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n"
    return files


def main() -> int:
    files = build()
    if "--check" in sys.argv:
        stale = [str(p.relative_to(ROOT)) for p, text in files.items()
                 if not p.exists() or p.read_text(encoding="utf-8") != text]
        print("stale: " + ", ".join(stale) if stale else "up to date")
        return 1 if stale else 0
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
