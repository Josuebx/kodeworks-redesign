"""Pull KodeWorks content (projects, people, photos, logos, fonts) into the Astro project.

Usage: python3 scripts/prepare.py <dir-with-downloaded-source>
The source dir holds prosjekter.json / eksperter.json (Next.js page data from kodeworks.no)
and an assets/ folder with fonts, logos and photos downloaded from the live site.
Outputs are committed, so the Vercel build never needs network access.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

from PIL import Image

SRC = os.path.abspath(sys.argv[1])
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'public')
DATA = os.path.join(ROOT, 'src', 'data')
ASSETS = os.path.join(ROOT, 'src', 'assets')
for d in ['images/projects', 'images/people', 'images/site', 'fonts', 'logos']:
    os.makedirs(os.path.join(PUB, d), exist_ok=True)
os.makedirs(DATA, exist_ok=True)
os.makedirs(ASSETS, exist_ok=True)


def slugify(s):
    s = s.replace('ø', 'o').replace('Ø', 'O').replace('æ', 'ae').replace('Æ', 'Ae').replace('å', 'a').replace('Å', 'A')
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def dl(url, out):
    if os.path.exists(out) and os.path.getsize(out) > 2000:
        return
    subprocess.run(['curl', '-sSL', '--fail', '-o', out, url], check=True)


def dims(url):
    m = re.search(r'-(\d+)x(\d+)\.\w+$', url)
    return (int(m.group(1)), int(m.group(2))) if m else (1, 1)


def dedupe(items):
    seen, out = set(), []
    for i in items or []:
        k = i.strip()
        if k and k.lower() not in seen:
            seen.add(k.lower())
            out.append(k)
    return out


SECTORS = {
    'energi': ('Energi og industri', ['aize', 'digital-tvilling-teknologi', 'kongsberg', 'statkraft', 'sunlitsea',
                                      'technipfmc', 'thalesnorway', 'skandiaenergi', 'kilter', 'bnentreprenor']),
    'finans': ('Finans og bolig', ['dnb', 'developer-dnb-no', 'klp', 'obos', 'thomsonreuters']),
    'samfunn': ('Samfunn og mobilitet', ['avinor', 'ruter', 'mollerit', 'lawenforcementagency', 'inatur']),
    'produkt': ('Produkt og oppstart', ['remarkable', 'nomono', 'lildog-with-lilbit', 'vaskehjelp', 'gintel',
                                        'bitfix-helse', 'sesam']),
}
SECTOR_OF = {slug: key for key, (_, slugs) in SECTORS.items() for slug in slugs}

projects_raw = json.load(open(os.path.join(SRC, 'prosjekter.json')))['props']['pageProps']['projects']
people_raw = json.load(open(os.path.join(SRC, 'eksperter.json')))['props']['pageProps']['people']
project_slugs = {p['slug'] for p in projects_raw}

# ---------- people ----------
people = []
for p in people_raw:
    name = f"{p['firstName'].strip()} {p['lastName'].strip()}"
    slug = slugify(name)
    w, h = dims(p['imageUrl'])
    crop = 'top' if h / w > 1.45 else 'center'
    out = os.path.join(PUB, 'images/people', slug + '.jpg')
    dl(f"{p['imageUrl']}?w=720&h=900&fit=crop&crop={crop}&fm=jpg&q=80", out)
    projs = []
    for x in p.get('projects') or []:
        is_project = x['slug'] in project_slugs
        projs.append({'name': x['name'], 'slug': x['slug'], 'isProject': is_project,
                      'label': x['name'] if is_project else 'Administrasjon'})
    socials = [{'type': s['type'], 'url': s['url']} for s in (p.get('socials') or []) if s.get('url')]
    people.append({'slug': slug, 'name': name, 'firstName': p['firstName'].strip(), 'email': p['email'].strip(),
                   'image': f'/images/people/{slug}.jpg', 'projects': projs, 'socials': socials})

# ---------- projects ----------
projects = []
for p in projects_raw:
    slug = p['slug']
    out = os.path.join(PUB, 'images/projects', slug + '.jpg')
    dl(f"{p['imageUrl']}?w=1600&h=1067&fit=crop&crop=center&fm=jpg&q=80", out)
    body = [c['value']['text'].strip() for c in (p.get('content') or [])
            if isinstance(c.get('value'), dict) and isinstance(c['value'].get('text'), str) and c['value']['text'].strip()]
    extra = (p.get('extraDescription') or '').strip()
    if extra and extra.lower() != 'extra descrition' and extra not in body:
        body.insert(0, extra)
    sector = SECTOR_OF.get(slug, 'produkt')
    experts = [{'slug': x['slug'], 'name': x['name'], 'image': x['image']}
               for x in people if any(pp['slug'] == slug for pp in x['projects'])]
    projects.append({'slug': slug, 'name': p['name'].strip(), 'sector': sector, 'sectorLabel': SECTORS[sector][0],
                     'description': (p.get('description') or {}).get('no', '').strip(), 'body': body,
                     'image': f'/images/projects/{slug}.jpg', 'tech': dedupe(p.get('technologies')),
                     'experts': experts})

json.dump(projects, open(os.path.join(DATA, 'projects.json'), 'w'), ensure_ascii=False, indent=1)
json.dump(people, open(os.path.join(DATA, 'people.json'), 'w'), ensure_ascii=False, indent=1)
json.dump([{'key': k, 'label': v[0]} for k, v in SECTORS.items()], open(os.path.join(DATA, 'sectors.json'), 'w'),
          ensure_ascii=False, indent=1)

# ---------- site photos ----------
photos = {
    'oslokontor.jpeg': ('oslo-kontor.jpg', 2400),
    'trondheimkontor.jpeg': ('trondheim-kontor.jpg', 1600),
    'kontoret.jpeg': ('kontoret.jpg', 900),
    'eirik_l.jpg': ('eirik.jpg', 960),
    'tjenester1.png': ('tjeneste-utvikling.jpg', 1400),
    'tjenester3.png': ('tjeneste-team.jpg', 1400),
    'tjenester2.png': ('tjeneste-ai.jpg', 1400),
}
for src, (dst, width) in photos.items():
    im = Image.open(os.path.join(SRC, 'assets/photos', src))
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGB', im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert('RGB')
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(os.path.join(PUB, 'images/site', dst), 'JPEG', quality=82, progressive=True)
    print(dst, im.size)

# ---------- fonts + logos ----------
for f in os.listdir(os.path.join(SRC, 'assets/fonts')):
    shutil.copy(os.path.join(SRC, 'assets/fonts', f), os.path.join(PUB, 'fonts', f))
for f in os.listdir(os.path.join(SRC, 'assets/logos')):
    shutil.copy(os.path.join(SRC, 'assets/logos', f), os.path.join(PUB, 'logos', f))

# ---------- brand svgs ----------
logo = open(os.path.join(SRC, 'assets/logo-white.svg')).read()
logo = re.sub(r'\s(id|data-name)="[^"]*"', '', logo).replace('fill="#ffffff"', 'fill="currentColor"')
open(os.path.join(ASSETS, 'logo.svg'), 'w').write(logo)

iso = open(os.path.join(SRC, 'assets/KW_symbol_green.svg')).read()
iso = re.sub(r'<defs>.*?</defs>', '', iso, flags=re.S)
iso = re.sub(r'\s(id|data-name|class)="[^"]*"', '', iso)
iso = iso.replace('<svg ', '<svg fill="currentColor" ', 1)
open(os.path.join(ASSETS, 'isotype.svg'), 'w').write(iso)

d = re.search(r'<path[^>]*\sd="([^"]+)"', iso).group(1)
fav = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#254333"/>'
       '<g transform="translate(17.6 7) scale(0.0748)"><path fill="#b6ff9e" transform="translate(-3.02 -2.01)" d="'
       + d + '"/></g></svg>')
open(os.path.join(PUB, 'favicon.svg'), 'w').write(fav)

print(len(projects), 'projects,', len(people), 'people')
