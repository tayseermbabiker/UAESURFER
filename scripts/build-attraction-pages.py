"""Build attraction ticket-guide pages from data/attractions/*.json.

Usage:
    python scripts/build-attraction-pages.py            # build all
    python scripts/build-attraction-pages.py burj-khalifa-tickets

Rules enforced:
- Every price row needs a price and the page needs prices_checked (YYYY-MM-DD).
  Prices older than MAX_PRICE_AGE_DAYS stop the build: re-check them on Platinumlist.
- Any text containing "TODO:" is a placeholder. It renders as a visible
  "[to confirm]" mark and is listed at the end of the build so it can be filled.
- Related links are only rendered when the target page exists.
The script also adds each page to sitemap.xml and the site search index (search.js).
"""
import json, re, sys, datetime, html
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "attractions"
TEMPLATE = ROOT / "templates" / "attraction-page.html"
CSS_VERSION = "122"
AFF = "ref=yjzkmgy&link="
MAX_PRICE_AGE_DAYS = 45
TODAY = datetime.date.today()

placeholders = []


def aff(url):
    sep = "&" if "?" in url else "?"
    return html.escape(f"{url}{sep}{AFF}", quote=True)


def human(d):
    d = datetime.date.fromisoformat(d)
    return f"{d.day} {d.strftime('%B %Y')}"


def todo(text, where, slug):
    """Return HTML, marking and recording TODO placeholders."""
    if "TODO:" not in text:
        return text
    for m in re.finditer(r"TODO:([^<\]]*)", text):
        placeholders.append(f"{slug}: {where}: {m.group(1).strip()}")
    return re.sub(r"TODO:([^<\]]*)", r'<mark class="att-todo">[to confirm: \1]</mark>', text)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def paragraphs(items, slug, where):
    """List of strings -> <p>, list of lists -> <ul>."""
    out = []
    for i, block in enumerate(items):
        if isinstance(block, list):
            lis = "\n".join(f"                    <li>{todo(x, where, slug)}</li>" for x in block)
            out.append(f"                <ul>\n{lis}\n                </ul>")
        elif isinstance(block, dict) and "h3" in block:
            out.append(f"                <h3>{block['h3']}</h3>")
        else:
            out.append(f"                <p>{todo(block, where, slug)}</p>")
    return "\n".join(out)


def cta_box(title, note, links):
    btns = "\n".join(
        f'                        <a class="pl-book-btn" href="{aff(u)}" target="_blank" rel="sponsored noopener">{t}</a>'
        for t, u in links)
    return f'''
            <div class="pl-book">
                <p class="pl-book-title">{title}</p>
                <p class="pl-book-note">{note}</p>
                <div class="pl-book-links">
{btns}
                </div>
                <p class="pl-disclosure">Affiliate disclosure: UAESurfer earns a commission when you book through these Platinumlist links, at no extra cost to you.</p>
            </div>
'''


def build(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    slug = d["slug"]

    checked = datetime.date.fromisoformat(d["prices_checked"])
    age = (TODAY - checked).days
    if age > MAX_PRICE_AGE_DAYS:
        sys.exit(f"STOP {slug}: prices checked {age} days ago ({d['prices_checked']}). Re-check on Platinumlist and update the JSON.")

    rows = []
    for t in d["tickets"]:
        if not t.get("price"):
            sys.exit(f"STOP {slug}: ticket '{t['name']}' has no price. Use 'TODO: ...' if it cannot be verified.")
        rows.append(
            f'                            <tr><td><strong>{t["name"]}</strong></td>'
            f'<td>{todo(t["includes"], "ticket " + t["name"], slug)}</td>'
            f'<td class="att-price">{todo(t["price"], "price " + t["name"], slug)}</td>'
            f'<td><a class="att-row-btn" href="{aff(t["url"])}" target="_blank" rel="sponsored noopener">Check dates</a></td></tr>')

    faq_html, faq_schema = [], []
    for q in d["faq"]:
        a = todo(q["a"], "faq " + q["q"], slug)
        faq_html.append(f'                <details class="att-faq-item">\n                    <summary>{q["q"]}</summary>\n                    <p>{a}</p>\n                </details>')
        if "TODO:" not in q["a"]:
            faq_schema.append({"@type": "Question", "name": q["q"],
                               "acceptedAnswer": {"@type": "Answer", "text": strip_tags(q["a"])}})
    if not 6 <= len(d["faq"]) <= 8:
        print(f"WARN {slug}: {len(d['faq'])} FAQ entries (brief asks for 6-8)")

    related = []
    for r in d["related"]:
        if (ROOT / r["url"]).exists():
            related.append(f'                    <a class="guide-link-card" href="{r["url"]}"><strong>{r["title"]}</strong><span>{r["blurb"]}</span></a>')

    url = f"https://uaesurfer.com/{slug}.html"
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": d["title"], "description": d["meta_description"],
         "image": d["og_image"], "datePublished": d["published"], "dateModified": d["updated"],
         "author": {"@type": "Organization", "name": "UAESurfer"},
         "publisher": {"@type": "Organization", "name": "UAESurfer",
                       "logo": {"@type": "ImageObject", "url": "https://uaesurfer.com/images/logo.png"}},
         "mainEntityOfPage": url},
        {"@type": "FAQPage", "mainEntity": faq_schema},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://uaesurfer.com/"},
            {"@type": "ListItem", "position": 2, "name": d["emirate_name"], "item": "https://uaesurfer.com/" + d["emirate_guide_url"]},
            {"@type": "ListItem", "position": 3, "name": d["name"], "item": url}]},
    ]}

    primary = d["tickets"][0]["url"]
    mid = d["mid_cta"]
    end = d["end_cta"]
    page = Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        slug=slug, title=html.escape(d["title"]), meta_description=html.escape(d["meta_description"]),
        og_image=d["og_image"], css_version=CSS_VERSION,
        schema_json=json.dumps(schema, indent=2, ensure_ascii=False),
        name=d["name"], h1=d["h1"], subtitle=d["subtitle"],
        emirate_name=d["emirate_name"], emirate_guide_url=d["emirate_guide_url"],
        updated_human=human(d["updated"]), prices_checked_human=human(d["prices_checked"]),
        primary_url=aff(primary), cta_top=d["cta_top"],
        answer_heading=d["answer_heading"], answer_html=paragraphs(d["answer"], slug, "answer"),
        price_rows="\n".join(rows), price_note=todo(d.get("price_note", ""), "price note", slug),
        which_heading=d["which_heading"], which_html=paragraphs(d["which"], slug, "which ticket"),
        mid_cta=cta_box(mid["title"], mid["note"], [(l["label"], l["url"]) for l in mid["links"]]),
        best_time_html=paragraphs(d["best_time"], slug, "best time"),
        getting_there_html=paragraphs(d["getting_there"], slug, "getting there"),
        tips_html=paragraphs(d["tips"], slug, "tips"),
        before_html=paragraphs(d["before_you_go"], slug, "before you go"),
        faq_html="\n".join(faq_html),
        end_cta=cta_box(end["title"], end["note"], [(l["label"], l["url"]) for l in end["links"]]),
        related_html="\n".join(related),
    )
    (ROOT / f"{slug}.html").write_text(page, encoding="utf-8", newline="\n")
    register(d)
    print(f"built {slug}.html  (prices checked {d['prices_checked']}, {len(rows)} tickets, {len(d['faq'])} FAQs, {len(related)} related links)")


def register(d):
    """Add/refresh the page in sitemap.xml and the search.js index."""
    slug, loc = d["slug"], f"https://uaesurfer.com/{d['slug']}.html"
    sm = ROOT / "sitemap.xml"
    s = sm.read_text(encoding="utf-8")
    if f"<loc>{loc}</loc>" in s:
        s = re.sub(rf"(<loc>{re.escape(loc)}</loc>\s*<lastmod>)[^<]*", rf"\g<1>{d['updated']}", s)
    else:
        s = s.replace("</urlset>", f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{d['updated']}</lastmod>\n"
                                    f"    <changefreq>weekly</changefreq>\n    <priority>0.9</priority>\n  </url>\n\n</urlset>")
    sm.write_text(s, encoding="utf-8", newline="\n")

    js = ROOT / "search.js"
    s = js.read_text(encoding="utf-8")
    if f"url: '{slug}.html'" not in s:
        esc = lambda x: x.replace("\\", "\\\\").replace("'", "\\'")
        entry = (f"    {{\n      url: '{slug}.html',\n      title: '{esc(d['search']['title'])}',\n"
                 f"      description: '{esc(d['search']['description'])}',\n"
                 f"      keywords: '{esc(d['search']['keywords'])}'\n    }},\n")
        s = s.replace("  var SEARCH_INDEX = [\n", "  var SEARCH_INDEX = [\n" + entry, 1)
        js.write_text(s, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    only = set(sys.argv[1:])
    for p in sorted(DATA.glob("*.json")):
        if not only or p.stem in only:
            build(p)
    if placeholders:
        print("\nPLACEHOLDERS TO FILL:")
        for p in placeholders:
            print("  -", p)
    else:
        print("\nNo placeholders.")
