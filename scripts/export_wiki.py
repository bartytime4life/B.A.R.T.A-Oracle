"""Build a standalone GitHub Wiki tree in a new directory. Never publishes."""
from pathlib import Path
from urllib.parse import unquote, urlsplit
import argparse
import shutil
import check_docs as audit

PROJECT = 'https://github.com/bartytime4life/B.A.R.T.A-Oracle'
WIKI = PROJECT + '/wiki/'
RAW = 'https://raw.githubusercontent.com/wiki/bartytime4life/B.A.R.T.A-Oracle/'
NAV = [('Home', 'Home'), ('Start', 'Five-minute check'), ('Stocks', 'Managed stocks'),
       ('Contracts', 'Kalshi'), ('Forecasts', 'Forecasts and AI'), ('Studies', 'Research register'),
       ('Architecture', 'Architecture'), ('Recovery', 'Backup and recovery'),
       ('Engineering', 'Development'), ('Reference', 'Task reference'),
       ('Glossary', 'Glossary'), ('Directory', 'All documents')]


def name(path):
    if path.parent == audit.GUIDE:
        return path.stem
    if path.parent == audit.ROOT / 'docs':
        return 'Guide-' + path.stem
    return 'Project-' + path.stem


def export(out, revision):
    if audit.main():
        raise SystemExit('Resolve document errors first.')
    mapping = {p: name(p) for p in audit.pages()}
    if len({v.lower() for v in mapping.values()}) != len(mapping):
        raise SystemExit('Duplicate wiki name')
    out.mkdir(parents=True, exist_ok=False)
    shutil.copytree(audit.GUIDE / 'art', out / 'art')
    for path, key in mapping.items():
        def convert(match):
            image, label, href = match.groups()
            ref = urlsplit(href)
            if ref.scheme or ref.netloc or not ref.path:
                return match.group()
            target = (path.parent / unquote(ref.path)).resolve()
            if target in mapping:
                url = WIKI + mapping[target]
            elif image:
                url = RAW + target.relative_to(audit.GUIDE).as_posix()
            else:
                url = PROJECT + '/blob/' + revision + '/' + target.relative_to(audit.ROOT).as_posix()
            if ref.fragment:
                url += '#' + ref.fragment
            return f'{image}[{label}]({url})'

        text = audit.LINK.sub(convert, path.read_text('utf-8'))
        (out / (key + '.md')).write_text(text, encoding='utf-8')
    side = '**Oracle**\n\n' + ''.join(f'- [{label}]({WIKI}{page})\n' for page, label in NAV)
    foot = f'[Home]({WIKI}Home) · [All documents]({WIKI}Directory) · HOLD / ABSTAIN · Paper only\n'
    (out / '_Sidebar.md').write_text(side, 'utf-8')
    (out / '_Footer.md').write_text(foot, 'utf-8')
    count = 0
    for path in out.glob('*.md'):
        for _, _, url in audit.LINK.findall(path.read_text('utf-8')):
            if url.startswith(WIKI):
                dest = out / (urlsplit(url).path.split('/')[-1] + '.md')
                frag = urlsplit(url).fragment
                if not dest.is_file() or (frag and frag not in audit.headings(dest.read_text('utf-8'))):
                    raise SystemExit('Missing wiki target ' + url)
                count += 1
            if url.startswith(RAW) and not (out / url[len(RAW):]).is_file():
                raise SystemExit('Missing wiki asset')
    print(f'{len(mapping)} content pages, sidebar, footer, {count} verified page links')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--revision', default='main', help='Source revision for code links')
    args = parser.parse_args()
    export(args.destination.resolve(), args.revision)
