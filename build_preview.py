"""Build a network-free single-file reader using the checked local assets."""
from base64 import b64encode
from pathlib import Path
import argparse
import json
import re
from datetime import datetime, timezone
from feeds import read_snapshot, APP
from discovery import bundle
from fx_history import read as read_ecb

WEB = APP.parent


def offline_studies(script: bytes) -> str:
    """Validate the full bundle first. Materialize each top-level value once, on first read."""
    prefix = "globalThis.EquitAI="
    text = script.decode("ascii")
    if not text.startswith(prefix) or not text.endswith(";"):
        raise ValueError("Unexpected study bundle")
    data = json.loads(text[len(prefix):-1])

    def literal(value):
        return json.dumps(value, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")

    fields = []
    for name, value in data.items():
        key = literal(name)
        fields.append(
            f"get [{key}](){{const value={literal(value)};"
            f"Object.defineProperty(this,{key},"
            "{value,enumerable:true,writable:true,configurable:true});return value}"
        )
    return prefix + "{" + ",".join(fields) + "};"


def build(*, forecast_center=False) -> str:
    read_ecb()
    read_snapshot(APP, datetime.now(timezone.utc).date())
    page = (WEB / 'index.html').read_text('utf-8')
    style = (WEB / 'styles.css').read_text('utf-8')
    for weight in (400, 700):
        name = f'fonts/i{weight}.woff'
        style = style.replace(name, 'data:font/woff;base64,'+b64encode((WEB/name).read_bytes()).decode())
    policy = "default-src 'none'; font-src data:; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
    page = page.replace('<head>', f'<head><meta http-equiv="Content-Security-Policy" content="{policy}">')
    page = page.replace('<link rel="stylesheet" href="styles.css">','<style>'+style+'</style>')
    page = page.replace('<script src="equitai.js"></script>', '<script>'+offline_studies(bundle())+'</script>')
    for name in re.findall(r'<script src="([a-z0-9_]+)\.js"></script>', page):
        src = (WEB / (name+'.js')).read_text('utf-8')
        if '</script' in src.lower():
            raise ValueError('Unexpected script closing tag')
        page=page.replace(f'<script src="{name}.js"></script>','<script>'+src+'</script>')
    start = ' data-start="forward55"' if forecast_center else ''
    page=page.replace('<body>', '<body data-preview="true"'+start+'>')
    if '<script src=' in page or '<link rel="stylesheet"' in page:
        raise ValueError('External dependency detected')
    return page+'\n<!-- Bundled Inter font license\n'+(WEB/'fonts/OFL.txt').read_text()+'\n-->\n'


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument("--forecast-center", action="store_true")
    args=parser.parse_args()
    args.output.write_text(build(forecast_center=args.forecast_center),encoding='utf-8')
