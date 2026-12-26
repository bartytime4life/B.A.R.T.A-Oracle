"""Optional full UI exercise. Only uses an isolated temp home and browser profile."""
from pathlib import Path
import os, sys, tempfile, threading, json
from time import perf_counter
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from oracle import OracleServer
from build_preview import build

def exercise(p, url, online, screenshots=None):
    errors=[]
    rejected=[]
    def inspect(response):
        if response.status==400 and response.url.endswith('/api'):
            rejected.append(json.loads(response.request.post_data)['action'])
        elif response.status>=400 and not response.url.endswith('/favicon.ico'):
            errors.append(response.status)
    p.on('response',inspect)
    p.set_default_timeout(4000)
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' and 'Failed to load resource:' not in msg.text else None)
    def click(a):
        p.locator('button[data-action="'+a+'"]').first.click()
    def go(a):
        if p.viewport_size['width']<=990:
            click('menu')
        p.locator('nav [data-action="go:'+a+'"]').click()
        p.locator('main h1').wait_for()
    def snap(name):
        if screenshots and online:
            p.screenshot(path=str(Path(screenshots)/(name+'.png')))
    def check_size():
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),p.locator('h1').inner_text()
    t=perf_counter()
    p.goto(url)
    expect(p.locator('#rates svg')).to_be_visible()
    print('ready in ms', round((perf_counter()-t)*1000))
    click('day:-1')
    click('day:1')
    click('tenor:7')
    click('range:5')
    expect(p.locator('main')).to_contain_text('5 sessions')
    p.locator('#rates').focus()
    p.keyboard.press('ArrowLeft')
    expect(p.locator('#rates .tip')).to_be_visible()
    click('theme')
    click('theme')
    p.keyboard.press('Control+k')
    click('topic:0')
    expect(p.locator('#answer')).to_contain_text('ANSWER')
    p.locator('#question input').fill('Buy my stock')
    p.locator('#question input').press('Enter')
    expect(p.locator('#answer')).to_contain_text('DENY')
    click('close')
    go('stocks')
    expect(p.locator('main')).to_contain_text('$516.98')
    p.locator('#stockForm select').select_option('2')
    p.locator('#stockForm button').click()
    expect(p.locator('main')).to_contain_text('$516.16')
    click('nvda')
    expect(p.locator('main')).to_contain_text('$1,235.50')
    click('resetStock')
    with p.expect_download() as sample:
        click('exampleStock')
    p.locator('#stockLoad input').set_input_files({'name':'example.json','mimeType':'application/json','buffer':sample.value.path().read_bytes()})
    p.locator('#stockLoad button').click()
    expect(p.locator('main')).to_contain_text('Operator import')
    go('lab')
    p.locator('#test button').click()
    expect(p.locator('#equity')).to_be_visible()
    expect(p.locator('main')).to_contain_text('$54.81')
    snap('lab')
    click('stress')
    expect(p.locator('main')).to_contain_text('0.070')
    click('reveal')
    expect(p.locator('main')).to_contain_text('-2.12 pp')
    expect(p.locator('main')).to_contain_text('Final window already viewed')
    click('export')
    with p.expect_download() as item:
        click('json')
    assert json.loads(item.value.path().read_text())['tests']['holdout']['excess']<0
    go('replay')
    p.locator('#predict button').click()
    expect(p.locator('main')).to_contain_text('Recorded 50%')
    click('step:1')
    expect(p.locator('main')).to_contain_text('Brier score 0.2500')
    p.locator('#lag [name=delay]').fill('40')
    p.locator('#lag button').click()
    go('wealth')
    p.locator('#plan [name=years]').fill('7')
    p.locator('#plan .primary').click()
    expect(p.locator('main')).to_contain_text('At year 7')
    snap('wealth')
    click('extra')
    expect(p.locator('dialog')).to_contain_text('after 7 years')
    click('close')
    click('savePlan')
    go('forecast')
    expect(p.locator('#forecast')).to_be_visible()
    click('auditRange:58')
    expect(p.locator('main')).to_contain_text('0.2594')
    click('auditRange:0')
    click('recordAudit')
    go('graph')
    click('edge:2')
    click('hypothesis')
    go('council')
    click('recordDecision')
    if online:
        click('qwen')
        expect(p.locator('#dialogtitle')).to_contain_text('unavailable')
        click('close')
        go('desk')
        p.locator('[name=qty]').fill('20')
        p.locator('[name=thesis]').fill('Check bounds')
        p.locator('[name=exit]').fill('End of exercise')
        p.locator('#order button').click()
        expect(p.locator('#notice')).to_contain_text('20%')
        p.locator('[name=qty]').fill('1')
        p.locator('#order button').click()
        expect(p.locator('dialog')).to_contain_text('$0.14')
        click('confirm')
        expect(p.locator('main')).to_contain_text('$9,999.86')
        click('stop')
        expect(p.locator('#order button')).to_be_disabled()
        p.reload()
        go('desk')
        expect(p.locator('#order button')).to_be_disabled()
        click('stop')
        go('data')
        with p.expect_download() as example:
            click('sample')
        p.locator('[type=file]').set_input_files({'name':'LAB.csv','mimeType':'text/csv','buffer':example.value.path().read_bytes()})
        for name,value in {'name':'Fixture <b>v1</b>','source':'QA fixture','license':'Synthetic','asOf':'2025-06-13'}.items():
            p.locator('#upload [name='+name+']').fill(value)
        p.locator('#upload button').click()
        expect(p.locator('table')).to_contain_text('Fixture <b>v1</b>')
        click('verify')
        expect(p.locator('dialog')).to_contain_text('Verification passed')
        click('close')
        p.route('**/api',lambda r:r.fulfill(status=200, json={"verified":False}))
        click('verify')
        expect(p.locator('dialog')).to_contain_text('Verification failed')
        click('close')
        p.unroute('**/api')
        click('backup')
        expect(p.locator('dialog')).to_contain_text('sha256')
        click('close')
        p.locator('table tr:last-child button').click()
        expect(p.locator('#test')).to_be_visible()
        p.locator('#test button').click()
        expect(p.locator('#equity')).to_be_visible()
    go('journal')
    p.locator('#note textarea').fill('Preserve rejected hypothesis')
    p.locator('#note select').select_option(label='Reject')
    p.locator('#note button').click()
    expect(p.locator('main')).to_contain_text('Reject ·')
    with p.expect_download() as item:
        click('saveEvents')
    recorded=json.loads(item.value.path().read_text())['events']
    assert any(r['data'].get('type')=='outcome' for r in recorded)
    if online:
        assert len([r for r in recorded if r['kind']=='fill'])==1
        assert any(r['kind']=='deny' for r in recorded)
    go('stocks')
    tape=dict(symbol='TEST',source='Synthetic sample',basis='raw USD cents',bars=[],rows=[])
    for i,v in enumerate([100,100,50,49,49,49,49,49,49,49]):
        day=f'2020-01-{i+1:02}'
        tape['bars'].append(dict(date=day,open=v,high=v,low=v,close=v,volume=1000000))
        tape['rows'].append([day,v*100]+{2:[0,None,2,1],3:[100,'2020-01-06']}.get(i,[]))
    p.locator('#stockLoad input').set_input_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(tape).encode()})
    p.locator('#stockLoad button').click()
    click('sendLab')
    p.locator('#test select').select_option('hold')
    p.locator('#test button').click()
    expect(p.locator('main')).to_contain_text('Corporate actions · strategy')
    go('regimes')
    expect(p.locator('#fxPath')).to_be_visible()
    p.locator('#regimeForm select[name=code]').select_option('JPY')
    p.locator('#regimeForm select[name=period]').select_option('Recent')
    p.locator('#regimeForm select[name=bps]').select_option('20')
    p.locator('#regimeForm button').click()
    expect(p.locator('main')).to_contain_text('Growth of 100 JPY')
    p.locator('#fxPath').focus()
    p.keyboard.press('ArrowLeft')
    expect(p.locator('#fxPath .tip')).to_be_visible()
    for width in [390,820,1360]:
        p.set_viewport_size({'width':width,'height':900})
        for mode in ['overview','stocks','regimes','wealth','lab','forecast','graph','replay','council','data','journal','desk']:
            go(mode)
            p.wait_for_timeout(110)
            check_size()
    assert not errors,errors
    assert rejected==(['interpret','preview'] if online else []),rejected
    print('PASS', 'loopback' if online else 'offline', len(recorded), 'journal records')
    p.close()


if __name__=='__main__':
    os.environ.pop('ORACLE_LOCAL_QWEN',None)
    with tempfile.TemporaryDirectory() as tmp, OracleServer(Path(tmp)) as s,sync_playwright() as pw:
        threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            b=pw.chromium.launch(executable_path=os.getenv('ORACLE_TEST_BROWSER') or None)
            preview=Path(tmp)/'offline.html'
            preview.write_text(build(),encoding='utf-8')
            for online,url in [(True,s.launch_url),(False,preview.as_uri())]:
                p=b.new_page(viewport={'width':1360,'height':950})
                exercise(p,url,online,os.getenv('ORACLE_TEST_SCREENSHOTS'))
            b.close()
        finally:
            s.shutdown()
