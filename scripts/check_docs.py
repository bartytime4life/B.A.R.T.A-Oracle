"""Offline audit of local Markdown paths, anchors, tables and guide navigation."""
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'(!?)\[([^\]\n]*)\]\(([^)\s]+)\)')
GUIDE = ROOT / 'docs/guide'


def pages():
    return sorted([*ROOT.glob('*.md'), *(ROOT / 'docs').rglob('*.md'),
                   ROOT / 'evidence/equitai/DATA_LICENSE.md'])


def slug(text):
    return re.sub(r'[^\w -]', '', text.lower()).replace(' ', '-')


def headings(text):
    seen = Counter()
    for title in re.findall(r'^#{1,6} (.+)$', text, re.M):
        key = slug(LINK.sub(r'\2', title))
        yield key if not seen[key] else f'{key}-{seen[key]}'
        seen[key] += 1


def exact(path):
    return (path.is_relative_to(ROOT) and path.exists() and
            all(part.name in {x.name for x in part.parent.iterdir()}
                for part in (path, *path.parents) if part != ROOT and part.is_relative_to(ROOT)))


def main():
    docs = {p: re.sub(r'^```.*?^```[^\n]*', '', p.read_text('utf-8'), flags=re.M | re.S)
            for p in pages()}
    ids = {p: set(headings(body)) for p, body in docs.items()}
    graph = {p: set() for p in docs}
    failures, external, images = [], set(), set()
    links = tables = 0
    for p, body in docs.items():
        width = None
        for n, line in enumerate(body.splitlines(), 1):
            where = f'{p.relative_to(ROOT)}:{n}'
            if line.startswith('|') and line.rstrip().endswith('|'):
                cols = len(re.findall(r'(?<!\\)\|', line))
                if width is None:
                    tables += 1
                    width = cols
                elif cols != width:
                    failures.append(where + ' table width')
            else:
                width = None
            for image, alt, url in LINK.findall(line):
                ref = urlsplit(url)
                if image and not alt.strip():
                    failures.append(where + ' missing alt text')
                if ref.scheme or ref.netloc:
                    external.add(url)
                    continue
                links += 1
                dest = (p.parent / unquote(ref.path)).resolve() if ref.path else p
                if not exact(dest):
                    failures.append(where + ' missing or wrong case ' + url)
                if dest in docs:
                    graph[p].add(dest)
                    if ref.fragment and unquote(ref.fragment) not in ids[dest]:
                        failures.append(where + ' missing heading ' + url)
                if image:
                    images.add(dest)
    seen, todo = set(), [ROOT / 'README.md']
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo.extend(graph[p])
    failures.extend('unreachable ' + str(p.relative_to(ROOT)) for p in docs.keys() - seen)
    for svg in (GUIDE / 'art').glob('*.svg'):
        root = ElementTree.parse(svg).getroot()
        if svg not in images or not all(root.findtext('{*}' + tag) for tag in ('title', 'desc')):
            failures.append('unlinked SVG or missing title/description ' + svg.name)
    print(f'{len(docs)} documents, {links} local references, {tables} tables, '
          f'{len(images)} linked images, {len(external)} external URLs (not fetched)')
    for issue in failures:
        print(issue)
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
