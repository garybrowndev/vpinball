"""What Stern publishes for a title: manuals, code cards, and the photos on its game page, each with URL and size.
Downloads nothing: it reads three web pages and asks the server for file sizes (HEAD). references/assets.md, steps 1-3.

    python -I -X utf8 stern_sources.py "munsters"                      manuals and cards whose name or file has every word
    python -I -X utf8 stern_sources.py "munsters" --game the-munsters  also the game page: features, and its photos by shape
    python -I -X utf8 stern_sources.py "bond 60th" --photos all        every photo, not only the tall ones

The game page (sternpinball.com/game/<slug>/) carries its content as JSON: each picture has its file name, bytes and pixel size,
so the straight-down playfield shots (tall, about 1:1.7, one per model) can be told apart before anything is downloaded.
The slug is often the title with dashes; some titles have no page (404). A card link is only listed here: Stern's licence box
comes first, and that tick is Gary's (assets.md).
Python's urllib works on wp.sternpinball.com where curl and PowerShell fail (lessons.md 9).
"""
import argparse
import html
import json
import re
import urllib.request

UA = {'User-Agent': 'Mozilla/5.0'}


def page(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode('utf-8', 'replace')


def size(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA, method='HEAD'), timeout=60) as r:
            return int(r.headers.get('Content-Length') or 0)
    except OSError as e:
        return 'no answer (%s)' % e


def show(n):
    return '{:,} bytes'.format(n) if isinstance(n, int) else n


def words_in(words, *texts):
    t = re.sub(r'[^a-z0-9]', '', ' '.join(texts).lower())
    return all(re.sub(r'[^a-z0-9]', '', w) in t for w in words)


def manuals(words):
    t = page('https://sternpinball.com/manuals/')
    seen = {}
    for a, b in re.findall(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', t, re.S | re.I):
        name = re.sub(r'\s*Download File\s*$', '', re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', b))).strip())
        if words_in(words, name, a.rsplit('/', 1)[-1]):
            seen.setdefault(html.unescape(a), []).append(name)
    return seen


def cards(words):
    t = page('https://sternpinball.com/support/sd-cards/')
    urls = sorted({html.unescape(u) for u in re.findall(r'https?://[^"\'\s<>\\]+\.(?:zip|iso|raw|7z)\b', t)})
    return [u for u in urls if words_in(words, u.split('/gamecode/')[-1])]


def balanced(text, start):
    """The JSON object that starts at text[start], or None."""
    try:
        return json.JSONDecoder().raw_decode(text, start)[0]
    except ValueError:
        return None


def game_page(slug):
    t = page('https://www.sternpinball.com/game/%s/' % slug)
    photos, features = {}, []
    # pictures: {"url": ".../<hash>.webp", "name": "...", "size": n, "mimetype": "...", "imageMeta": {"width": w, "height": h}}
    for m in re.finditer(r'\{"url":\s*"https://site-assets\.plasmic\.app/', t):
        o = balanced(t, m.start())
        if o and o.get('imageMeta'):
            photos.setdefault(o['url'], o)
    for m in re.finditer(r'"gameFeatures":\s*\[', t):
        o = balanced(t, m.end() - 1)
        for f in o or []:
            f = f.get('feature', f) if isinstance(f, dict) else {}
            line = ': '.join(x for x in (f.get('feature title'), f.get('feature description')) if x)
            if line and line not in features:
                features.append(line)
    return list(photos.values()), features


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('words', help='words of the title, e.g. "led zeppelin"')
    ap.add_argument('--game', help='the game page\'s name in the address, e.g. the-munsters')
    ap.add_argument('--photos', choices=('tall', 'all'), default='tall', help='tall = 1.4 times as high as wide or more')
    a = ap.parse_args()
    words = a.words.lower().split()

    print('Manuals (sternpinball.com/manuals/)')
    found = manuals(words)
    for u, names in found.items():
        print('  %s\n    %s   %s' % (', '.join(names), u, show(size(u))))
    print('' if found else '  none with these words')
    print('Code cards (sternpinball.com/support/sd-cards/; the licence tick is Gary\'s)')
    found = cards(words)
    for u in found:
        print('  %s   %s' % (u, show(size(u))))
    print('' if found else '  none with these words: try fewer (a Pro\'s card can be named without "pro")')

    if a.game:
        photos, features = game_page(a.game)
        print('Game page sternpinball.com/game/%s/: %d pictures' % (a.game, len(photos)))
        for f in features:
            print('  feature: ' + re.sub(r'\s+', ' ', f))
        for p in sorted(photos, key=lambda p: (-p['imageMeta']['height'] / p['imageMeta']['width'], p.get('name', ''))):
            w, h = p['imageMeta']['width'], p['imageMeta']['height']
            if a.photos == 'all' or h >= 1.4 * w:
                print('  %4d x %4d  %-52s %s   %s' % (w, h, p.get('name', '?'), p['url'], show(p.get('size'))))


if __name__ == '__main__':
    main()
