"""Browser regression for campaign imports. Run from the repository root:
  python -m pip install playwright pillow
  python -m playwright install chromium
  python scripts/qa-campaigns.py
Use --directory dist after npm run build to test the emitted pages.
Fixtures are synthetic and contain no customer records.
"""
import argparse
import functools
import http.server
import io
import os
from pathlib import Path
import threading
import zipfile
from PIL import Image
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser()
parser.add_argument('--directory', default='.')
args=parser.parse_args()
root=Path(args.directory).resolve()
handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root))
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/campanhas.html'
headers='Listar por Lojas;Quebrar por Consultor;GMV-GMV;GMV-Boleto m�dio;GMV-Qtd de Boletos;GMV-Itens por Boleto'
sales=headers+'\n20318 - Bella;1 - Ana Teste;900,00;300,00;3,00;3,00\n20318 - Bella;2 - Bia Teste;0,00;;0,00;\n21529 - Aero;3 - Cida Teste;400,00;200,00;2,00;2,00\n24826 - Partage;4 - Dora Teste;703,68;234,56;3,00;3,33'
manual='20318;275;201.23\n21529;270;88.88\n24826;270;'
def file(name, data):
    return dict(name=name,mimeType='text/csv',buffer=data.encode('utf-8'))
with sync_playwright() as pw:
    channel=os.environ.get('PLAYWRIGHT_CHANNEL')
    browser=pw.chromium.launch(**({'channel':channel} if channel else {}),headless=True)
    page=browser.new_page(accept_downloads=True)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(url)
    page.fill('#day','2026-12-22')
    page.fill('#hour','14:30')
    def import_file(id,data):
        page.set_input_files('#'+id,file(id+'.csv',data))
        page.wait_for_function("()=>imports.size===0")
    def png():
        with page.expect_download() as d:page.click('#png')
        with Image.open(d.value.path()) as im:assert im.format=='PNG' and im.width==1080
    def zipped(expected):
        with page.expect_download() as d:page.click('#zip')
        with zipfile.ZipFile(d.value.path()) as z:
            assert z.testzip() is None
            assert len(z.namelist())==expected
            for n in z.namelist():
                with Image.open(io.BytesIO(z.read(n))) as im:assert im.format=='PNG' and im.width==1080
    def theme(key):page.locator(f'input[name=designTheme][value="{key}"]').evaluate('(e)=>e.click()')
    def batch(k):return page.evaluate('(k)=>batches.find(o=>o.key===k)',k)
    def enabled(id):return page.locator('#'+id).is_enabled()
    # Paste official values before import, import zero-transaction row with blank averages.
    page.fill('#targets',manual)
    import_file('csv',sales)
    assert page.locator('#shop option').count()==3
    page.fill('#prize','R$ 50')
    assert enabled('zip')
    assert batch('20318')['stats'][2][1].endswith('201,23')
    assert batch('21529')['stats'][2][1].endswith('88,88')
    assert batch('24826')['stats'][2][1].endswith('234,56')
    # Re-paste last-store missing average after import: calculated fallback.
    page.fill('#targets',manual)
    page.select_option('#shop','24826')
    assert enabled('png') and enabled('zip')
    assert '234,56' in page.locator('#salesInfo').inner_text()
    # Optional spreadsheet is partial; it must not erase any manual goal.
    import_file('goals','Data;Dia;Bella Meta\n22/12/2026;Ter;290')
    assert batch('20318')['stats'][1][1].endswith('275,00')
    assert batch('21529')['stats'][1][1].endswith('270,00')
    import_file('goals','invalid file')
    assert enabled('zip') and 'opcionais' in page.locator('#notice').inner_text()
    # Explicit partial/valid distinction and same selection on switching themes.
    page.fill('#targets','20318;275;201.23\n21529;;88.88\n24826;270;')
    page.select_option('#shop','21529')
    assert not enabled('png') and not enabled('zip') and 'meta' in page.locator('#error').inner_text()
    page.select_option('#shop','24826')
    assert enabled('png');png()
    page.fill('#targets',manual)
    for mode in [0,1]:
        page.select_option('#mode',index=mode)
        for key in ['padrao','natal','ano-novo']:
            theme(key);assert enabled('zip');zipped(3)
    # A failed required file must NOT silently permit an old snapshot.
    import_file('csv','invalid file')
    assert not enabled('png') and not enabled('zip')
    assert page.locator('#manualSales').is_visible()
    page.fill('#people','20318;Ana Teste;300;3')
    assert not enabled('png')
    page.once('dialog',lambda d:d.accept())
    page.click('#manualSales')
    assert not page.locator('#manualSales').is_visible()
    page.select_option('#shop','20318')
    assert enabled('png') and not enabled('zip')
    import_file('csv',sales);page.fill('#targets',manual)
    assert enabled('zip')
    # Independent CVI modes use their own inputs and enable valid exports.
    import_file('csv','invalid file')
    for mode,field,data in [
        (2,'in0','Norte;350;48;12.300,50'),
        (3,'in1','Cabelo;33;\nMake;400;410\nMultimarcas;600;524'),
        (4,'in2','Luana;6;21000;54\nDione;3;15000;42')]:
        page.select_option('#mode',index=mode)
        page.fill('#day','2026-12-22')
        page.fill('#'+field,data)
        if mode==4:page.fill('#active','134')
        assert enabled('png'),page.locator('#error').inner_text()
        png()
    # Manager rows independently selectable. A blank NPS is not assumed zero.
    page.select_option('#mode',index=5)
    page.fill('#day','2026-12-21')
    page.fill('#in3','Aero;87;28910;100;3,2;8;100\nBella;;26200;100;3;15;100')
    assert page.locator('#unit option').count()==2
    page.select_option('#unit','Aero');assert enabled('png') and not enabled('zip');png()
    page.select_option('#unit','Bella');assert not enabled('png') and 'NPS' in page.locator('#error').inner_text()
    page.fill('#in3','Aero;87;28910;100;3,2;8;100\nBella;84;26200;100;3;15;100')
    assert enabled('zip');zipped(2)
    assert not errors,errors
    browser.close()
print('PASS: blank average fallback, official values, optional goals, required-file recovery, independent modes, PNG and ZIP')
