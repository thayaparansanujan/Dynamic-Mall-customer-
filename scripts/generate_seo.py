import os
import json
import urllib.request
import urllib.parse
import html
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = 'https://mydynamic.lk'
NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'
ET.register_namespace('', NS)

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / '_site'

SECTIONS = {
    'real-estate',
    'house-business-rent',
    'job-bank',
    'manpower-services',
    'business-services',
    'boat-services',
    'classes',
    'event-management',
    'property-maintenance',
    'vehicle-repair-wash',
    'shopping'
}


def fetch():
    key = os.environ['SUPABASE_PUBLIC_KEY']
    cursor = ''
    rows = []

    while True:
        req = urllib.request.Request(
            'https://kezmwjhyssqlvyyvnclq.supabase.co/rest/v1/rpc/dge_public_post_seo',
            data=json.dumps({
                'p_after': cursor,
                'p_limit': 200
            }).encode(),
            headers={
                'apikey': key,
                'Content-Type': 'application/json'
            }
        )

        with urllib.request.urlopen(req, timeout=45) as r:
            page = json.load(r)

        if not isinstance(page, list):
            raise ValueError('Unexpected RPC response')

        if not page:
            print(f'Published posts received: {len(rows)}')
            return rows

        nxt = page[-1]['post_key']

        if nxt <= cursor:
            raise ValueError('Pagination did not advance')

        rows.extend(page)
        cursor = nxt


def render(rows):
    if DEST.exists():
        shutil.rmtree(DEST)

    DEST.mkdir()

    for name in [
        'index.html',
        'CNAME',
        'robots.txt',
        'sitemap.xml'
    ]:
        shutil.copy2(ROOT / name, DEST / name)

    shutil.copytree(
        ROOT / 'services',
        DEST / 'services'
    )

    (DEST / '.nojekyll').touch()

    tree = ET.parse(DEST / 'sitemap.xml')

    seen = set()
    links = {}
    generated = 0
    skipped = 0
    auto_descriptions = 0

    for row in rows:
        key = row['post_key']
        section = row['section']

        title = ' '.join(
            (row['title'] or '').split()
        )

        desc = (row['description'] or '').strip()
        loc = (row['location'] or '').strip()

        if (
            section not in SECTIONS
            or not re.fullmatch(
                r'[a-z_]+:[a-zA-Z0-9-]+', key
            )
            or key in seen
        ):
            raise ValueError(
                'Invalid or duplicate post key'
            )

        seen.add(key)

        if not title:
            skipped += 1
            continue

        # Automatic SEO description
        if not desc:
            if loc:
                desc = (
                    f"{title} in {loc}. "
                    "View listing details on "
                    "My Dynamic Sri Lanka."
                )
            else:
                desc = (
                    f"{title}. View listing details "
                    "on My Dynamic Sri Lanka."
                )

            auto_descriptions += 1

        slug = key.replace(':', '-')
        path = f'/posts/{slug}/'
        url = BASE + path

        target = (
            DEST / path.strip('/') / 'index.html'
        )

        target.parent.mkdir(parents=True)

        def e(value):
            return html.escape(
                str(value), quote=True
            )

        meta = ' '.join(
            (desc + ' ' + loc).split()
        )[:155]

        image = row.get('image_url') or ''
        parsed = urllib.parse.urlsplit(image)

        image = (
            image
            if parsed.scheme == 'https'
            and parsed.netloc
            else ''
        )

        pic = (
            f'<img src="{e(image)}" '
            f'alt="{e(title)}" loading="lazy">'
            if image else ''
        )

        og = (
            f'<meta property="og:image" '
            f'content="{e(image)}">'
            if image else ''
        )

        target.write_text(
            f'''<!doctype html>
<html lang="en-LK">
<head>
<meta charset="utf-8">
<meta name="viewport"
content="width=device-width,initial-scale=1">

<title>{e(title)} | My Dynamic</title>

<meta name="description"
content="{e(meta)}">

<meta name="robots"
content="index,follow">

<link rel="canonical"
href="{e(url)}">

<meta property="og:title"
content="{e(title)}">

<meta property="og:description"
content="{e(meta)}">

<meta property="og:url"
content="{e(url)}">

<meta property="og:type"
content="website">

{og}

<style>
body {{
    font:17px/1.6 system-ui,sans-serif;
    background:#f6f8fb;
    color:#17283e;
    margin:0;
}}
main {{
    max-width:760px;
    margin:auto;
    padding:32px 20px;
}}
img {{
    max-width:100%;
    max-height:550px;
    object-fit:contain;
    border-radius:12px;
}}
a {{
    color:#075a9c;
}}
.desc {{
    white-space:pre-wrap;
    overflow-wrap:anywhere;
}}
</style>
</head>

<body>
<main>

<a href="/">My Dynamic</a>

<h1>{e(title)}</h1>

<p>{e(loc)}</p>

{pic}

<p class="desc">{e(desc)}</p>

<p>
<a href="/?service={e(section)}">
View current listings and contact options
</a>
</p>

<p>
<a href="/services/{e(section)}/">
Explore this service
</a>
</p>

</main>
</body>
</html>''',
            encoding='utf-8'
        )

        node = ET.SubElement(
            tree.getroot(),
            f'{{{NS}}}url'
        )

        ET.SubElement(
            node,
            f'{{{NS}}}loc'
        ).text = url

        links.setdefault(
            section, []
        ).append((path, title))

        generated += 1

        print(f'SEO page created: {url}')

    for section, items in links.items():
        p = (
            DEST / 'services'
            / section / 'index.html'
        )

        text = p.read_text(encoding='utf-8')

        listing = (
            '<section style="max-width:900px;'
            'margin:24px auto;padding:20px">'
            '<h2>Current listings</h2><ul>'
            + ''.join(
                f'<li><a href="{html.escape(path)}">'
                f'{html.escape(title)}</a></li>'
                for path, title in items
            )
            + '</ul></section>'
        )

        p.write_text(
            text.replace(
                '</body>',
                listing + '</body>',
                1
            ),
            encoding='utf-8'
        )

    tree.write(
        DEST / 'sitemap.xml',
        encoding='utf-8',
        xml_declaration=True
    )

    print('--------------------------------')
    print('MY DYNAMIC AUTOMATIC SEO REPORT')
    print(f'Published posts: {len(rows)}')
    print(f'SEO pages generated: {generated}')
    print(f'Auto descriptions: {auto_descriptions}')
    print(f'Skipped posts: {skipped}')
    print(f'Total sitemap URLs: {len(tree.getroot())}')
    print('Sitemap updated successfully')
    print('--------------------------------')


if __name__ == '__main__':
    render(fetch())
