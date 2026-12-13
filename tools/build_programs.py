"""Builds one static page per program (programs/<slug>.html) from the P list in index.html,
plus sitemap.xml. Run from the repo root:  python3 tools/build_programs.py
Re-run it after changing any program in index.html.
Needs: pip install playwright && playwright install chromium
"""
import json, re, html, subprocess, time, os, sys, urllib.parse
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://www.fatcat-balitravel.com'
WA = '6285979812615'
SLUG = {
    'coral': 'csr-coral-planting', 'vw': 'vw-safari', 'vespa': 'riding-vespa',
    'bedugul': 'fun-team-building-bedugul', 'water': 'team-building-watersport',
    'bromo-mid': 'bromo-midnight', 'bromo-2d1n': 'bromo-2-days-1-night',
    'group5d': 'bali-corporate-retreat', 'golf': 'bali-golf-getaway', 'golf18': 'golf-18-holes',
}

src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
P = json.loads(re.search(r'^const P=(\[.*\]);$', src, re.M).group(1))
style = re.search(r'<style>(.*?)</style>', src, re.S).group(1)
ic_line = re.search(r'^const IC=.*$', src, re.M).group(0)
header = re.search(r'<header id="hd">.*?</header>', src, re.S).group(0)
footer = re.search(r'<footer>.*?</footer>', src, re.S).group(0)
wafloat = re.search(r'<a class="wa-float".*?</a>', src, re.S).group(0)

# Header on sub-pages: links go back to the home page sections
header = header.replace('href="#top"', 'href="/"').replace('href="#', 'href="/#').replace('src="images/', 'src="/images/')
wafloat = wafloat.replace('src="images/', 'src="/images/')
footer_static = footer

EXTRA_CSS = """
.tpage{padding:108px 0 70px}
.tpage .bc{font-size:13px;color:var(--ink-soft);margin-bottom:18px}.tpage .bc a{color:var(--ink-soft)}.tpage .bc a:hover{color:var(--orange)}.tpage .bc b{color:var(--ink)}
.tpage .tg{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:30px;align-items:start}
.tpage .modal.tp{max-width:none;margin:0;animation:none;box-shadow:0 10px 30px -20px rgba(43,33,24,.4);border:1px solid var(--line);background:#fff}
.tpage .tp .mhead{height:300px}
.tpage .ans{background:#FFF1E2;border-left:4px solid var(--orange);padding:12px 14px;border-radius:10px;font-size:15px;line-height:1.55;margin:14px 0 4px}
.tpage .side{position:sticky;top:96px;background:#fff;border:1px solid var(--line);border-radius:24px;padding:22px;box-shadow:0 10px 30px -20px rgba(43,33,24,.4)}
.tpage .side small{color:var(--ink-soft);font-size:12.5px;display:block}.tpage .side .pr{font-size:28px;font-weight:800;color:var(--orange);margin:4px 0 2px}
.tpage .side .btn{width:100%;justify-content:center;margin-top:16px}
.tpage .side ul{list-style:none;padding:0;margin:16px 0 0;font-size:13.5px;line-height:1.9;color:var(--ink-soft)}
.tpage .faq{margin-top:34px}.tpage .faq details{border-top:1px solid var(--line);padding:13px 0}.tpage .faq summary{font-weight:700;cursor:pointer}
.tpage .faq p{margin:8px 0 0;color:var(--ink-soft);font-size:14.5px;line-height:1.6}
.tpage .relh{margin:46px 0 16px;font-size:24px;font-weight:800}
.tpage .relg{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}
.tpage a.pc{color:inherit}
@media(max-width:860px){.tpage{padding-top:86px}.tpage .tg{grid-template-columns:1fr}.tpage .side{display:none}.tpage .relg{grid-template-columns:1fr}.tpage .modal.tp{min-height:0;border-radius:24px}.tpage .tp .mhead{height:190px}.tpage .tbl-wrap{overflow-x:auto}}
"""

def num(price):
    d = re.sub(r'[^0-9]', '', price or '')
    return int(d) if d else None

def esc(s):
    return html.escape(str(s or ''), quote=True)

def faq_for(p):
    q = []
    q.append((f"How much does {p['title']} cost?",
              f"From {p['price']} {p['unit']}. Prices depend on group size and season, and we confirm the exact quote for your dates on WhatsApp the same day you ask."))
    q.append(("How many guests can join?", f"{p['min']}."))
    q.append(("Where does it take place?", f"{p['venue']}."))
    inc = p.get('inc')
    if not inc and p.get('fac'):
        inc = [r[0] for r in p['fac'] if r[1]]
    if inc:
        q.append(("What is included?", ', '.join(inc) + '.'))
    if p.get('exc'):
        q.append(("What is not included?", ', '.join(p['exc']) + '.'))
    q.append(("How do I book?", "Send us a message on WhatsApp (+62 859 7981 2615) with your date and group size. We reply with your quote the same day."))
    return q

def page(p, body_html, cards, slug):
    sub = p.get('sub') or p.get('catlabel')
    short = f"{sub} · {p['min']} · {p['venue']} · from {p['price']} {p['unit']}."
    desc = (p.get('desc') or short)
    meta_desc = f"{p['title']} by Fat Cat Bali Travel: {desc} From {p['price']} {p['unit']}."[:300]
    title = f"{p['title']} | {p['catlabel']} | Fat Cat Bali Travel"
    url = f"{SITE}/programs/{slug}"
    img = f"{SITE}/images/{p['imgs'][0]}" if p.get('imgs') else f"{SITE}/images/og-logo.jpg"
    faqs = faq_for(p)
    wa_txt = f"Hi Fat Cat! I'd like to know more about {p['title']}."
    wa = f"https://wa.me/{WA}?text=" + urllib.parse.quote(wa_txt)
    ld = [
        {"@context": "https://schema.org", "@type": "TouristTrip", "name": p['title'], "description": desc,
         "image": img, "url": url, "touristType": p['catlabel'],
         "provider": {"@type": "TravelAgency", "name": "Fat Cat Bali Travel", "url": SITE + "/", "telephone": "+62 859 7981 2615"},
         **({"offers": {"@type": "Offer", "price": num(p['price']), "priceCurrency": "IDR", "url": url,
                        "description": p['unit']}} if num(p['price']) else {})},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Programs", "item": SITE + "/#programs"},
            {"@type": "ListItem", "position": 3, "name": p['title'], "item": url}]},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": a, "acceptedAnswer": {"@type": "Answer", "text": b}} for a, b in faqs]},
    ]
    faq_html = '<div class="faq"><h4 class="t">Questions guests ask</h4>' + ''.join(
        f'<details{" open" if i == 0 else ""}><summary>{esc(a)}</summary><p>{esc(b)}</p></details>' for i, (a, b) in enumerate(faqs)) + '</div>'
    # body_html is the program's rendered pop-up: insert the short answer after the subtitle and the FAQ before the footer
    ans = f'<div class="ans"><b>In short:</b> {esc(short)}</div>'
    if '<div class="sub">' in body_html:
        body_html = re.sub(r'(<div class="sub">.*?</div>)', lambda m: m.group(0) + ans, body_html, count=1)
    else:
        body_html = re.sub(r'(<h2[^>]*>.*?</h2>)', lambda m: m.group(0) + ans, body_html, count=1)
    body_html = body_html.replace('<div class="mfoot">', faq_html + '<div class="mfoot">', 1)
    body_html = re.sub(r'(<table class="tbl">.*?</table>)', r'<div class="tbl-wrap">\1</div>', body_html, flags=re.S)
    checks = [p['min'], p['venue']] + (["Regular, Premium or Exclusive"] if p.get('tiers') else []) + ["Quote on WhatsApp the same day"]
    side = (f'<aside class="side"><small>From</small><div class="pr">{esc(p["price"])}</div><small>{esc(p["unit"])}</small>'
            f'<a class="btn" target="_blank" rel="noopener" href="{wa}">Ask about {esc(p["title"])}</a>'
            '<ul>' + ''.join(f'<li>&#10003; {esc(c)}</li>' for c in checks) + '</ul></aside>')
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(meta_desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(p['title'])} | Fat Cat Bali Travel">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{img}">
<meta property="og:url" content="{url}">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" href="/favicon-32.png" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>{style}{EXTRA_CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
{header}
<main class="tpage"><div class="wrap">
<div class="bc" aria-label="Breadcrumb"><a href="/">Home</a> &rsaquo; <a href="/#programs">Programs</a> &rsaquo; <a href="/#programs">{esc(p['catlabel'])}</a> &rsaquo; <b>{esc(p['title'])}</b></div>
<div class="tg"><article class="modal tp">{body_html}</article>{side}</div>
<h2 class="relh">More trips you might like</h2>
<div class="relg">{cards}</div>
</div></main>
{footer_static}
{wafloat}
<script>
{ic_line}
document.querySelectorAll('[data-i]').forEach(e=>{{if(e.tagName==='A'&&e.dataset.i==='wa')return;e.innerHTML=IC[e.dataset.i]||''}});
const hd=document.querySelector('#hd');addEventListener('scroll',()=>hd.classList.toggle('scrolled',scrollY>40),{{passive:true}});
</script>
</body>
</html>
"""

def main():
    port = 8791
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(port)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1280, 'height': 900})
            pg.goto(f'http://localhost:{port}/index.html', wait_until='load'); pg.wait_for_timeout(600)
            cards = pg.evaluate("() => Object.fromEntries([...document.querySelectorAll('#pgrid .pc')].map(c => [c.dataset.id, c.outerHTML]))")
            bodies = {}
            for p in P:
                pg.evaluate("id => openM(id)", p['id'])
                bodies[p['id']] = pg.evaluate("() => { const m = document.querySelector('#modal').cloneNode(true); m.querySelector('#mx')?.remove(); m.querySelector('h2')?.removeAttribute('id'); return m.innerHTML }")
                pg.evaluate("() => closeM()")
            b.close()
    finally:
        srv.terminate()
    os.makedirs(os.path.join(ROOT, 'programs'), exist_ok=True)
    def card_link(cid):
        h = cards[cid].replace('src="images/', 'src="/images/')
        h = re.sub(r'^<(button|a) class="pc"[^>]*>', f'<a class="pc" href="/programs/{SLUG[cid]}">', h)
        return re.sub(r'</(button|a)>$', '</a>', h)
    for p in P:
        same = [q['id'] for q in P if q['cat'] == p['cat'] and q['id'] != p['id']]
        other = [q['id'] for q in P if q['cat'] != p['cat']]
        rel = (same + other)[:3]
        body = bodies[p['id']].replace('src="images/', 'src="/images/')
        out = page(p, body, ''.join(card_link(r) for r in rel), SLUG[p['id']])
        open(os.path.join(ROOT, 'programs', SLUG[p['id']] + '.html'), 'w', encoding='utf-8').write(out)
        print('wrote programs/' + SLUG[p['id']] + '.html')
    urls = [SITE + '/', SITE + '/airport-transfer'] + [f"{SITE}/programs/{SLUG[p['id']]}" for p in P]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + \
         ''.join(f'  <url><loc>{u}</loc></url>\n' for u in urls) + '</urlset>\n'
    open(os.path.join(ROOT, 'sitemap.xml'), 'w').write(sm)
    print('wrote sitemap.xml')

if __name__ == '__main__':
    main()
