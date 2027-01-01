"""Offline, in-memory typography checks. Does not produce a movie or read any media."""
from pathlib import Path
from playwright.sync_api import sync_playwright, Error

script=Path(__file__).resolve().parents[1]/'engine'/'directed_canvas.js'
fixture=dict(doc=dict(skill='text-motion-card',framesize=[1080,1920],fps=30,
                      plan=dict(cuts=[0,1],lines=['原句'],scenes=[dict(start=0)]),
                      palettes=[dict(bg='#121212')]),photos=[],fonts={},glyphs={})


def check():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        ctx=browser.new_context(offline=True)
        try:
            def paint(extra):
                page=ctx.new_page()
                try:
                    page.set_content('<canvas></canvas>')
                    page.evaluate("()=>{window.draw=({g})=>{g.fillStyle='#fff';g.font='80px sans-serif';"+extra+"}}")
                    page.evaluate('('+script.read_text(encoding='utf8')+'\n)',fixture)
                    return page.evaluate("()=>{snap(0);return audit().stats[0].hold}")
                finally:
                    page.close()
            full="g.fillText('原句',188,500);"
            assert paint(full)==1
            assert paint("g.translate(190,390);g.scale(.15,.15);"+full)==0
            assert paint("g.fillStyle='rgba(255,255,255,.15)';"+full)==0
            for overlay in ["g.globalAlpha=.5;g.fillText('样片水印',188,750);",
                            "g.font='23px sans-serif';g.fillText('额外叠字',188,750);",
                            "g.globalAlpha=.1;g.strokeText('DEMO',188,750);"]:
                try:
                    paint(full+overlay)
                except Error as exc:
                    assert '原文以外' in str(exc) or '测试字样' in str(exc)
                else:
                    raise AssertionError('unapproved label passed')
        finally:
            browser.close()


if __name__=='__main__':
    check()
    print('Typography guard OK')

