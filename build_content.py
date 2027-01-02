#!/usr/bin/env python3
"""Build "Recent work" project pages, blog posts and the app pages from content/ files.

Runs on its own (no media drive needed) and is also called at the end of
build_live.py so a full rebuild keeps these pages.

Sources
  content/work/<slug>.json   one finished job (written by the WAKE Portfolio builder)
  content/blog/<slug>.md     one article (written by the WAKE Blog writer)
  assets/work/<slug>/...     photos for a job (already resized, committed)
  content/app.json           the App Store link, empty until the app is released
  src/app-*.html             the app page and the "not out yet" page
  src/door-page.html         where the door hanger's QR code lands

Outputs
  work/index.html, work/<slug>/index.html
  blog/index.html, blog/<slug>/index.html
  app/index.html, app/download/index.html
  dockside/index.html
  a "Recent work" strip in each matching city page and in the gallery page
  sitemap.xml entries for every page above

Usage: python3 build_content.py [--check]
  --check  validate content files and print what would be built, write nothing
"""
from __future__ import annotations

import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE_URL = "https://propwashmarine.com"
SHELL = ROOT / "gallery" / "index.html"
WORK_SRC = ROOT / "content" / "work"
BLOG_SRC = ROOT / "content" / "blog"
APP_SRC = ROOT / "content" / "app.json"
CITY_NAMES = {
    "boca-raton": "Boca Raton", "delray-beach": "Delray Beach", "deerfield-beach": "Deerfield Beach",
    "pompano-beach": "Pompano Beach", "lighthouse-point": "Lighthouse Point",
    "fort-lauderdale": "Fort Lauderdale", "palm-beach": "Palm Beach", "jupiter": "Jupiter", "stuart": "Stuart",
}
MARK_START = "<!--pw-recentwork-start-->"
MARK_END = "<!--pw-recentwork-end-->"
WORK_REQUIRED = ("title", "boat", "city_slug", "date", "summary", "body", "images")
BLOG_REQUIRED = ("title", "description", "date")

EXTRA_CSS = """
#pw-redesign-v3 .pw-article{max-width:780px;padding-top:64px;padding-bottom:72px}
#pw-redesign-v3 .pw-article p,#pw-redesign-v3 .pw-article li{font-size:16px;line-height:1.8;color:#D5E0EB;margin:0 0 18px}
#pw-redesign-v3 .pw-workphotos{padding-top:0}
#pw-redesign-v3 .pw-article h2{font-size:clamp(30px,4cqw,44px);margin:44px 0 14px}
#pw-redesign-v3 .pw-article h3{font:500 22px/1.2 Oswald,Arial,sans-serif;text-transform:uppercase;margin:30px 0 10px}
#pw-redesign-v3 .pw-article a{color:#70B8FF;border-bottom:1px solid #70B8FF66}
#pw-redesign-v3 .pw-article ul{padding-left:20px}
#pw-redesign-v3 .pw-meta{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:#A9B8C9;margin-top:18px}
#pw-redesign-v3 .pw-chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}
#pw-redesign-v3 .pw-chip{border:1px solid #34465C;padding:6px 10px;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#C7D4E2}
#pw-redesign-v3 .pw-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:34px}
#pw-redesign-v3 .pw-card{display:block;background:#0D2035;border:1px solid #21374F;border-radius:4px;overflow:hidden}
#pw-redesign-v3 .pw-card img{width:100%;height:230px;object-fit:cover;display:block}
#pw-redesign-v3 .pw-card div{padding:16px}
#pw-redesign-v3 .pw-card strong{display:block;font:500 19px/1.2 Oswald,Arial,sans-serif;text-transform:uppercase;color:#F4F8FC}
#pw-redesign-v3 .pw-card span{display:block;font-size:12px;color:#A9B8C9;margin-top:6px}
#pw-redesign-v3 .pw-recentwork{background:#0A1A2F;border-top:1px solid #34465C}
@container(max-width:800px){#pw-redesign-v3 .pw-cards{grid-template-columns:repeat(2,1fr)}}
@container(max-width:520px){#pw-redesign-v3 .pw-cards{grid-template-columns:1fr}}
"""


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def md_inline(text: str) -> str:
    text = esc(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", text)

    def link(m: re.Match) -> str:
        label, url = m.group(1), html.unescape(m.group(2))
        if not (url.startswith("/") or url.startswith("https://") or url.startswith("tel:") or url.startswith("mailto:")):
            return label
        return f'<a href="{esc(url)}">{label}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)


def markdown(text: str) -> str:
    """Small Markdown subset: ## / ### headings, paragraphs, - lists, bold, italic, links."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + md_inline(" ".join(para)) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{md_inline(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("### "):
            flush(); out.append(f"<h3>{md_inline(line[4:])}</h3>")
        elif line.startswith("## "):
            flush(); out.append(f"<h2>{md_inline(line[3:])}</h2>")
        elif line.startswith("# "):
            flush()  # the page h1 comes from front matter
        elif line.startswith(("- ", "* ")):
            if para:
                out.append("<p>" + md_inline(" ".join(para)) + "</p>"); para.clear()
            items.append(line[2:])
        else:
            if items:
                flush()
            para.append(line)
    flush()
    return "\n".join(out)


def front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    _, head, body = text.split("---", 2)
    meta = {}
    for line in head.strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta, body


def nice_date(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return d.strftime("%B %-d, %Y")


def load_work() -> list[dict]:
    jobs = []
    for path in sorted(WORK_SRC.glob("*.json")) if WORK_SRC.exists() else []:
        job = json.loads(path.read_text())
        job["slug"] = path.stem
        missing = [k for k in WORK_REQUIRED if not job.get(k)]
        if missing:
            raise SystemExit(f"{path}: missing {', '.join(missing)}")
        if job["city_slug"] not in CITY_NAMES:
            raise SystemExit(f"{path}: unknown city_slug {job['city_slug']}")
        for img in job["images"]:
            if not (ROOT / img["src"]).exists():
                raise SystemExit(f"{path}: image not found {img['src']}")
            if not img.get("alt"):
                raise SystemExit(f"{path}: image {img['src']} needs alt text")
        jobs.append(job)
    return sorted(jobs, key=lambda j: j["date"], reverse=True)


def load_blog() -> list[dict]:
    posts = []
    for path in sorted(BLOG_SRC.glob("*.md")) if BLOG_SRC.exists() else []:
        meta, body = front_matter(path.read_text())
        meta["slug"] = path.stem
        missing = [k for k in BLOG_REQUIRED if not meta.get(k)]
        if missing:
            raise SystemExit(f"{path}: missing front matter {', '.join(missing)}")
        if meta.get("draft", "").lower() == "true":
            continue
        meta["html"] = markdown(body)
        posts.append(meta)
    return sorted(posts, key=lambda p: p["date"], reverse=True)


def shell_page(depth: int, *, title: str, description: str, canonical: str, image: str,
               og_type: str, schemas: list[dict], main: str) -> str:
    page = SHELL.read_text()
    prefix = "../" * depth
    page = page.replace('"../assets/', f'"{prefix}assets/')
    page = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", page, count=1, flags=re.S)
    page = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(description)}">', page, count=1)
    page = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{esc(canonical)}">', page, count=1)
    page = re.sub(r'<meta property="og:type" content="[^"]*">', f'<meta property="og:type" content="{og_type}">', page, count=1)
    page = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{esc(title)}">', page, count=1)
    page = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{esc(description)}">', page, count=1)
    page = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{esc(canonical)}">', page, count=1)
    page = re.sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{esc(image)}">', page, count=1)
    page = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", page, flags=re.S)
    ld = "".join(f'<script type="application/ld+json">{json.dumps(s, separators=(",", ":"))}</script>\n' for s in schemas)
    page = page.replace("</head>", ld + "</head>", 1)
    if EXTRA_CSS.strip()[:40] not in page:
        page = page.replace("</style>", EXTRA_CSS + "</style>", 1)
    page = re.sub(r"<main>.*?</main>", "<main>" + main + "</main>", page, count=1, flags=re.S)
    page = page.replace(MARK_START, "").replace(MARK_END, "")
    return page


def breadcrumb(*crumbs: tuple[str, str]) -> dict:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": name, "item": url} for i, (name, url) in enumerate(crumbs)]}


def hero(img_src: str, img_alt: str, crumbs_html: str, kicker: str, h1: str, intro: str, meta_html: str = "") -> str:
    return (f'<section class="pw-cityhero"><img src="{esc(img_src)}" alt="{esc(img_alt)}">'
            f'<div class="pw-cityherobody pw-wrap"><nav class="pw-breadcrumbs" aria-label="Breadcrumb">{crumbs_html}</nav>'
            f'<div class="pw-kicker pw-eyebrow">{esc(kicker)}</div><h1>{esc(h1)}</h1>'
            f'<div class="pw-cityintro"><p>{esc(intro)}</p></div>{meta_html}</div></section>')


CTA = ('<section class="pw-gallerycta pw-wrap"><div><div class="pw-kicker pw-eyebrow pw-muted">Your boat next</div>'
       '<h2>Let&rsquo;s make yours the next one.</h2><p>Tell us the boat and where it sits. We&rsquo;ll recommend the right work and put a price in writing.</p>'
       '<a class="pw-cta" href="/#pw-quote">Request a quote <span class="pw-arrow" aria-hidden="true"></span></a></div>'
       '<div class="pw-citycontact"><span class="pw-eyebrow">Meet us dockside</span><a href="tel:+15612918554">(561) 291-8554</a>'
       '<a href="mailto:info@propwashmarine.com">info@propwashmarine.com</a><a href="https://instagram.com/propwashmarine" target="_blank" rel="noopener">@propwashmarine</a></div></section>')


def work_card(job: dict, prefix: str) -> str:
    img = job["images"][0]
    return (f'<a class="pw-card" href="/work/{job["slug"]}/"><img src="{prefix}{esc(img["src"])}" alt="{esc(img["alt"])}" loading="lazy">'
            f'<div><strong>{esc(job["title"])}</strong><span>{esc(CITY_NAMES[job["city_slug"]])} &middot; {esc(nice_date(job["date"]))}</span></div></a>')


def render_work(job: dict) -> str:
    city = CITY_NAMES[job["city_slug"]]
    url = f"{BASE_URL}/work/{job['slug']}/"
    first = job["images"][0]
    chips = "".join(f'<span class="pw-chip">{esc(s)}</span>' for s in job.get("services", []))
    meta = f'<div class="pw-meta"><span>{esc(job["boat"])}</span><span>{esc(city)}, FL</span><span>{esc(nice_date(job["date"]))}</span></div><div class="pw-chips">{chips}</div>'
    crumbs = f'<a href="/">Home</a><span>/</span><a href="/work/">Recent work</a><span>/</span><span>{esc(job["boat"])}</span>'
    body = "".join(f"<p>{md_inline(p)}</p>" for p in job["body"])
    body += (f'<p>We work across {esc(city)} and the rest of South Florida. '
             f'See <a href="/boat-detailing-{job["city_slug"]}/">boat detailing in {esc(city)}</a> or our <a href="/services/">services</a>.</p>')
    if job.get("instagram_url", "").startswith("https://www.instagram.com/"):
        body += f'<p><a href="{esc(job["instagram_url"])}" target="_blank" rel="noopener">Watch it on Instagram</a></p>'
    figures = "".join(f'<figure class="pw-galleryitem"><img src="../../{esc(i["src"])}" alt="{esc(i["alt"])}" loading="lazy"></figure>' for i in job["images"][1:])
    gallery = f'<section class="pw-gallerysection pw-section pw-wrap pw-workphotos"><div class="pw-gallerygrid">{figures}</div></section>' if figures else ""
    main = (hero("../../" + first["src"], first["alt"], crumbs, f"Recent work / {city}", job["title"], job["summary"], meta)
            + f'<section class="pw-wrap pw-article">{body}</section>' + gallery + CTA)
    schemas = [
        {"@context": "https://schema.org", "@type": "Article", "headline": job["title"], "description": job["summary"],
         "datePublished": job["date"][:10], "image": [f"{BASE_URL}/{i['src']}" for i in job["images"]],
         "author": {"@type": "Organization", "name": "Propwash Marine Detailing"},
         "publisher": {"@type": "Organization", "name": "Propwash Marine Detailing", "url": BASE_URL},
         "about": {"@type": "Service", "serviceType": ", ".join(job.get("services", [])) or "Boat detailing",
                   "areaServed": f"{city}, FL", "provider": {"@type": "LocalBusiness", "name": "Propwash Marine Detailing", "telephone": "+1-561-291-8554"}},
         "mainEntityOfPage": url},
        breadcrumb(("Home", f"{BASE_URL}/"), ("Recent work", f"{BASE_URL}/work/"), (job["boat"], url)),
    ]
    desc = job.get("meta_description") or job["summary"]
    return shell_page(2, title=f"{job['title']} | Propwash Marine Detailing", description=desc[:158],
                      canonical=url, image=f"{BASE_URL}/{first['src']}", og_type="article", schemas=schemas, main=main)


def render_work_index(jobs: list[dict]) -> str:
    url = f"{BASE_URL}/work/"
    first = jobs[0]["images"][0]
    cards = "".join(work_card(j, "../") for j in jobs)
    main = (hero("../" + first["src"], first["alt"], '<a href="/">Home</a><span>/</span><span>Recent work</span>',
                 "Recent work / South Florida", "Recent work.",
                 "Real jobs from the dock: the boat, where it sits, and what we did.")
            + f'<section class="pw-gallerysection pw-section pw-wrap"><div class="pw-cards">{cards}</div></section>' + CTA)
    return shell_page(1, title="Recent Boat Detailing Work in South Florida | Propwash Marine Detailing",
                      description="Recent boat detailing jobs across South Florida, from Stuart to Fort Lauderdale: the boat, the location and the work we did.",
                      canonical=url, image=f"{BASE_URL}/{first['src']}", og_type="website",
                      schemas=[breadcrumb(("Home", f"{BASE_URL}/"), ("Recent work", url))], main=main)


def render_post(post: dict, fallback_image: str) -> str:
    url = f"{BASE_URL}/blog/{post['slug']}/"
    image = post.get("hero") or fallback_image
    crumbs = f'<a href="/">Home</a><span>/</span><a href="/blog/">Blog</a><span>/</span><span>{esc(post["title"])}</span>'
    meta = f'<div class="pw-meta"><span>{esc(nice_date(post["date"]))}</span><span>By Jack Furness</span></div>'
    main = (hero("../../" + image, post.get("hero_alt", post["title"]), crumbs, "From the dock", post["title"], post["description"], meta)
            + f'<article class="pw-wrap pw-article">{post["html"]}</article>' + CTA)
    schemas = [
        {"@context": "https://schema.org", "@type": "BlogPosting", "headline": post["title"], "description": post["description"],
         "datePublished": post["date"][:10], "image": f"{BASE_URL}/{image}",
         "author": {"@type": "Person", "name": "Jack Furness"},
         "publisher": {"@type": "Organization", "name": "Propwash Marine Detailing", "url": BASE_URL},
         "mainEntityOfPage": url},
        breadcrumb(("Home", f"{BASE_URL}/"), ("Blog", f"{BASE_URL}/blog/"), (post["title"], url)),
    ]
    return shell_page(2, title=f"{post['title']} | Propwash Marine Detailing", description=post["description"][:158],
                      canonical=url, image=f"{BASE_URL}/{image}", og_type="article", schemas=schemas, main=main)


def render_blog_index(posts: list[dict], fallback_image: str) -> str:
    url = f"{BASE_URL}/blog/"
    cards = "".join(
        f'<a class="pw-card" href="/blog/{p["slug"]}/"><img src="../{esc(p.get("hero") or fallback_image)}" alt="{esc(p.get("hero_alt", p["title"]))}" loading="lazy">'
        f'<div><strong>{esc(p["title"])}</strong><span>{esc(nice_date(p["date"]))}</span></div></a>' for p in posts)
    main = (hero("../" + fallback_image, "Detailed boat at the dock in South Florida", '<a href="/">Home</a><span>/</span><span>Blog</span>',
                 "From the dock", "Boat care, from the dock.", "Straight answers on keeping a boat right in South Florida salt and sun.")
            + f'<section class="pw-gallerysection pw-section pw-wrap"><div class="pw-cards">{cards}</div></section>' + CTA)
    return shell_page(1, title="Boat Care Blog | Propwash Marine Detailing", description="Boat care tips and answers from a South Florida mobile detailing crew.",
                      canonical=url, image=f"{BASE_URL}/{fallback_image}", og_type="website",
                      schemas=[breadcrumb(("Home", f"{BASE_URL}/"), ("Blog", url))], main=main)


def app_store_url() -> str:
    url = json.loads(APP_SRC.read_text())["app_store_url"].strip()
    if url and not url.startswith("https://apps.apple.com/"):
        raise SystemExit(f"{APP_SRC.name}: app_store_url must start with https://apps.apple.com/")
    return url


def app_template(name: str, released: bool) -> str:
    """Read a template and keep only the parts for this stage: {{#before}}...{{/before}} or {{#released}}...{{/released}}."""
    text = (ROOT / "src" / f"app-{name}.html").read_text()
    keep, drop = ("released", "before") if released else ("before", "released")
    text = re.sub(r"\{\{#%s\}\}.*?\{\{/%s\}\}\n?" % (drop, drop), "", text, flags=re.S)
    return re.sub(r"\{\{[#/]%s\}\}\n?" % keep, "", text)


def with_head(page: str, extra: str) -> str:
    return page.replace("</head>", extra + "</head>", 1)


def render_app(store_url: str) -> str:
    url = f"{BASE_URL}/app/"
    main = app_template("page", bool(store_url)).replace("{{DOWNLOAD_URL}}", esc(store_url or "/app/download/"))
    page = shell_page(1, title="The Propwash App for iPhone and iPad | Propwash Marine Detailing",
                      description="See your boat's visits, photos and service history, check wind, seas and tides, and message our crew. The Propwash app for iPhone and iPad.",
                      canonical=url, image=f"{BASE_URL}/assets/app/app-banner.jpg", og_type="website",
                      schemas=[breadcrumb(("Home", f"{BASE_URL}/"), ("The Propwash app", url))], main=main)
    return with_head(page, f"<style>{(ROOT / 'src' / 'app.css').read_text()}</style>\n")


def render_app_download(store_url: str) -> str:
    page = shell_page(2, title="Get the Propwash App | Propwash Marine Detailing",
                      description="The Propwash app for iPhone and iPad." if store_url else "The Propwash app isn't out yet. Leave your email and we'll tell you when it is.",
                      canonical=f"{BASE_URL}/app/download/", image=f"{BASE_URL}/assets/app/app-banner.jpg", og_type="website",
                      schemas=[], main=app_template("download", bool(store_url)).replace("{{DOWNLOAD_URL}}", esc(store_url)))
    # Once the app is out, links people already have go straight to the App Store.
    forward = f'<meta http-equiv="refresh" content="0;url={esc(store_url)}">\n' if store_url else ""
    return with_head(page, f"<meta name=\"robots\" content=\"noindex\">\n{forward}<style>{(ROOT / 'src' / 'app.css').read_text()}</style>\n")


def render_door() -> str:
    """Where the door hanger's QR code lands (/door in _redirects). Kept out of search and the sitemap."""
    page = shell_page(1, title="Free Quote at Your Dock | Propwash Marine Detailing",
                      description="We detail boats right at your dock. Leave your email and we'll get back to you with a free quote.",
                      canonical=f"{BASE_URL}/dockside/", image=f"{BASE_URL}/assets/app/app-banner.jpg", og_type="website",
                      schemas=[], main=(ROOT / "src" / "door-page.html").read_text())
    return with_head(page, f"<meta name=\"robots\" content=\"noindex\">\n<style>{(ROOT / 'src' / 'door.css').read_text()}</style>\n")


def strip_html(jobs: list[dict], prefix: str, heading: str) -> str:
    cards = "".join(work_card(j, prefix) for j in jobs[:3])
    return (f'{MARK_START}<section class="pw-recentwork pw-section pw-wrap"><div class="pw-sectionhead"><div>'
            f'<div class="pw-kicker pw-eyebrow pw-muted">Recent work</div><h2>{esc(heading)}</h2></div>'
            f'<p><a href="/work/">See all recent work</a></p></div><div class="pw-cards">{cards}</div></section>{MARK_END}')


def inject_strip(page_path: Path, block: str) -> None:
    text = page_path.read_text()
    text = re.sub(re.escape(MARK_START) + ".*?" + re.escape(MARK_END), "", text, flags=re.S)
    if block:
        if EXTRA_CSS.strip()[:40] not in text:
            text = text.replace("</style>", EXTRA_CSS + "</style>", 1)
        text = text.replace("</main>", block + "</main>", 1)
    page_path.write_text(text)


def update_sitemap(urls: list[str]) -> None:
    path = ROOT / "sitemap.xml"
    text = path.read_text()
    text = re.sub(r"\s*<url><loc>https://propwashmarine\.com/(work|blog|app)/[^<]*</loc>.*?</url>", "", text)
    entries = "".join(f"\n  <url><loc>{u}</loc><changefreq>monthly</changefreq><priority>0.6</priority></url>" for u in urls)
    path.write_text(text.replace("\n</urlset>", entries + "\n</urlset>", 1))


def write(path: Path, content: str, check: bool) -> None:
    if check:
        print(f"would write {path.relative_to(ROOT)}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def main(check: bool = False) -> None:
    jobs, posts = load_work(), load_blog()
    fallback = "assets/v4/" + sorted(p.name for p in (ROOT / "assets" / "v4").glob("*.jpg"))[0] if (ROOT / "assets" / "v4").exists() else ""
    urls = []
    for job in jobs:
        write(ROOT / "work" / job["slug"] / "index.html", render_work(job), check)
        urls.append(f"{BASE_URL}/work/{job['slug']}/")
    if jobs:
        write(ROOT / "work" / "index.html", render_work_index(jobs), check)
        urls.insert(0, f"{BASE_URL}/work/")
    for post in posts:
        write(ROOT / "blog" / post["slug"] / "index.html", render_post(post, fallback), check)
        urls.append(f"{BASE_URL}/blog/{post['slug']}/")
    if posts:
        write(ROOT / "blog" / "index.html", render_blog_index(posts, fallback), check)
        urls.insert(0, f"{BASE_URL}/blog/")
    store_url = app_store_url()
    write(ROOT / "app" / "index.html", render_app(store_url), check)
    write(ROOT / "app" / "download" / "index.html", render_app_download(store_url), check)
    write(ROOT / "dockside" / "index.html", render_door(), check)
    urls.append(f"{BASE_URL}/app/")
    if check:
        print(f"{len(jobs)} job page(s), {len(posts)} post(s) valid")
        return
    for slug, city in CITY_NAMES.items():
        page = ROOT / f"boat-detailing-{slug}" / "index.html"
        if page.exists():
            local = [j for j in jobs if j["city_slug"] == slug]
            inject_strip(page, strip_html(local, "../", f"Recent work in {city}.") if local else "")
    gallery = ROOT / "gallery" / "index.html"
    if gallery.exists():
        inject_strip(gallery, strip_html(jobs, "../", "Recent jobs, start to finish.") if jobs else "")
    update_sitemap(urls)
    print(f"Built {len(jobs)} work page(s), {len(posts)} blog post(s) and the app pages ({'released' if store_url else 'not released yet'})")


if __name__ == "__main__":
    main(check="--check" in sys.argv)
