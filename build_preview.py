"""Build a network-free single-file reader using the checked local assets."""
from base64 import b64encode
from pathlib import Path
import argparse
from datetime import datetime, timezone
from feeds import read_snapshot, APP
from discovery import bundle
from fx_history import read as read_ecb

WEB = APP.parent


def build() -> str:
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
    page = page.replace('<script src="equitai.js"></script>', '<script>'+bundle().decode('ascii')+'</script>')
    for name in ('treasury','quant','science','ecb','regimes','physical','radar','quarterly','surveillance','timing','allocation','payroll','economic','statement16','ghost','chronology','population','trajectory','proof','reconstruction','xray','coverage','recovery','rollover','policy','macro',
                 'contract_math','cpi','research','kalshi','app'):
        src = (WEB / (name+'.js')).read_text('utf-8')
        if '</script' in src.lower():
            raise ValueError('Unexpected script closing tag')
        page=page.replace(f'<script src="{name}.js"></script>','<script>'+src+'</script>')
    page=page.replace('<body>', '<body data-preview="true">')
    if '<script src=' in page or '<link rel="stylesheet"' in page:
        raise ValueError('External dependency detected')
    return page+'\n<!-- Bundled Inter font license\n'+(WEB/'fonts/OFL.txt').read_text()+'\n-->\n'


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args=parser.parse_args()
    args.output.write_text(build(),encoding='utf-8')
