"""Build "things to do" list pages from data/lists/*.json.

Usage:
    python scripts/build-list-pages.py                         # build all
    python scripts/build-list-pages.py things-to-do-in-dubai

Same rules as build-attraction-pages.py:
- A price may only appear as "price" on an item together with "price_checked"
  (YYYY-MM-DD). Prices older than 45 days stop the build.
- "TODO:" text renders as a visible placeholder and is listed after the build.
- Links to our own guides render only when the page exists.
"""
import importlib.util, json, sys, datetime, html
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ap", ROOT / "scripts" / "build-attraction-pages.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)

DATA = ROOT / "data" / "lists"
TEMPLATE = ROOT / "templates" / "list-page.html"


def build(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    slug = d["slug"]
    n = sum(len(s["items"]) for s in d["sections"])
    title = d["title"].replace("{n}", str(n))
    h1 = d["h1"].replace("{n}", str(n))
    meta = d["meta_description"].replace("{n}", str(n))

    jump, sections, i = [], [], 0
    for s in d["sections"]:
        jump.append(f'                <a href="#{s["id"]}">{s["heading"]}</a>')
        cards = []
        for it in s["items"]:
            i += 1
            meta_bits = []
            if it.get("price"):
                if not it.get("price_checked"):
                    sys.exit(f"STOP {slug}: '{it['name']}' has a price but no price_checked date")
                age = (ap.TODAY - datetime.date.fromisoformat(it["price_checked"])).days
                if age > ap.MAX_PRICE_AGE_DAYS:
                    sys.exit(f"STOP {slug}: '{it['name']}' price checked {age} days ago. Re-check it.")
                meta_bits.append(f'<span><strong>Price:</strong> {it["price"]} <small>(checked {ap.human(it["price_checked"])})</small></span>')
            elif it.get("cost"):
                meta_bits.append(f'<span><strong>Cost:</strong> {ap.todo(it["cost"], "cost " + it["name"], slug)}</span>')
            if it.get("best_for"):
                meta_bits.append(f'<span><strong>Best for:</strong> {it["best_for"]}</span>')
            btns = []
            if it.get("guide") and (ROOT / it["guide"]).exists():
                btns.append(f'<a class="lst-guide-btn" href="{it["guide"]}">Read our ticket guide</a>')
            if it.get("book"):
                btns.append(f'<a class="pl-book-btn" href="{ap.aff(it["book"])}" target="_blank" rel="sponsored noopener">{it.get("book_label", "Book on Platinumlist")}</a>')
            tip = f'\n                    <p class="lst-tip"><strong>Tip:</strong> {ap.todo(it["tip"], "tip " + it["name"], slug)}</p>' if it.get("tip") else ""
            cards.append(f'''                <article class="lst-item" id="item-{i}">
                    <h3><span class="lst-num">{i}</span> {it["name"]}</h3>
                    <p>{ap.todo(it["text"], "text " + it["name"], slug)}</p>{tip}
                    <p class="lst-meta">{" ".join(meta_bits)}</p>
                    {"<p class='lst-btns'>" + " ".join(btns) + "</p>" if btns else ""}
                </article>''')
        intro = f'\n                <p class="section-intro">{s["intro"]}</p>' if s.get("intro") else ""
        sections.append(f'''
            <section class="content-section lst-section" id="{s["id"]}">
                <h2>{s["heading"]}</h2>{intro}
{chr(10).join(cards)}
            </section>''')

    faq_html, faq_schema = [], []
    for q in d["faq"]:
        faq_html.append(f'                <details class="att-faq-item">\n                    <summary>{q["q"]}</summary>\n                    <p>{ap.todo(q["a"], "faq " + q["q"], slug)}</p>\n                </details>')
        if "TODO:" not in q["a"]:
            faq_schema.append({"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": ap.strip_tags(q["a"])}})

    related = [f'                    <a class="guide-link-card" href="{r["url"]}"><strong>{r["title"]}</strong><span>{r["blurb"]}</span></a>'
               for r in d["related"] if (ROOT / r["url"]).exists()]

    url = f"https://uaesurfer.com/{slug}.html"
    item_list = [{"@type": "ListItem", "position": k + 1, "name": ap.strip_tags(it["name"])}
                 for k, it in enumerate([it for s in d["sections"] for it in s["items"]])]
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": title, "description": meta, "image": d["og_image"],
         "datePublished": d["published"], "dateModified": d["updated"],
         "author": {"@type": "Organization", "name": "UAESurfer"},
         "publisher": {"@type": "Organization", "name": "UAESurfer",
                       "logo": {"@type": "ImageObject", "url": "https://uaesurfer.com/images/logo.png"}},
         "mainEntityOfPage": url},
        {"@type": "ItemList", "name": h1, "numberOfItems": n, "itemListElement": item_list},
        {"@type": "FAQPage", "mainEntity": faq_schema},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://uaesurfer.com/"},
            {"@type": "ListItem", "position": 2, "name": d["emirate_name"], "item": "https://uaesurfer.com/" + d["emirate_guide_url"]},
            {"@type": "ListItem", "position": 3, "name": h1, "item": url}]},
    ]}

    end = d["end_cta"]
    page = Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        slug=slug, title=html.escape(title), meta_description=html.escape(meta), og_image=d["og_image"],
        css_version=ap.CSS_VERSION, schema_json=json.dumps(schema, indent=2, ensure_ascii=False),
        name=h1, h1=h1, subtitle=d["subtitle"], emirate_name=d["emirate_name"],
        emirate_guide_url=d["emirate_guide_url"], updated_human=ap.human(d["updated"]),
        primary_url=ap.aff(d["top_cta_url"]), cta_top=d["cta_top"],
        answer_heading=d["answer_heading"], answer_html=ap.paragraphs(d["answer"], slug, "answer"),
        jump_html="\n".join(jump), sections_html="\n".join(sections),
        faq_heading=d["faq_heading"], faq_html="\n".join(faq_html),
        end_cta=ap.cta_box(end["title"], end["note"], [(l["label"], l["url"]) for l in end["links"]]),
        related_html="\n".join(related),
    )
    (ROOT / f"{slug}.html").write_text(page, encoding="utf-8", newline="\n")
    ap.register({**d, "title": title})
    print(f"built {slug}.html  ({n} items, {len(d['faq'])} FAQs, {len(related)} related links)")


if __name__ == "__main__":
    only = set(sys.argv[1:])
    for p in sorted(DATA.glob("*.json")):
        if not only or p.stem in only:
            build(p)
    if ap.placeholders:
        print("\nPLACEHOLDERS TO FILL:")
        for p in ap.placeholders:
            print("  -", p)
    else:
        print("\nNo placeholders.")
