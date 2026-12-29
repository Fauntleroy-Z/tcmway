"""Optional browser regression for the packaged site on a loopback server.

Run with Playwright installed: python3 scripts/check_listening_place.py http://127.0.0.1:PORT
No production site, user profile, or audio downloads are needed.
"""
import json
import re
import sys
from urllib.parse import urlsplit

KEY = 'tcmway.catalog.ep28.v1'
BASE = 'https://tcmway.net/podcast/ep'


def item(number, seconds):
    return dict(guid=f'{BASE}{number}.mp3', seconds=seconds, updatedAt=1798350000000)


def check(browser, origin, width=393, capture=None):
    assert urlsplit(origin).hostname == '127.0.0.1'
    ctx = browser.new_context(viewport={'width': width, 'height': 852}, is_mobile=True,
                              has_touch=True, service_workers='block', ignore_https_errors=True)
    ctx.set_default_timeout(9000)
    ctx.add_init_script("""if (location.origin === %s) {
        window.__TCMWAY_QA__=true;
        localStorage.setItem('tcmway.analytics.off.v1','1');
    }""" % json.dumps(origin))
    media = []
    errors = []
    ctx.route(re.compile(r'^https?://(?!127[.]0[.]0[.]1:)'), lambda route: route.abort())
    ctx.on('request', lambda r: media.append(r.url) if '.mp3' in r.url else None)
    ctx.on('weberror', lambda error: errors.append(str(error.error)))
    page = ctx.new_page()
    page.on('requestfailed', lambda r: print('failed', r.url, r.failure))
    page.on('response', lambda r: print('bad status', r.status, r.url) if r.status >= 400 else None)
    page.goto(origin + '/library/')
    old = item(28, 63.12)

    def put(record, target=page):
        target.evaluate('([key,item])=>localStorage.setItem(key,JSON.stringify(item))', [KEY, record])

    def get():
        return page.evaluate('key=>JSON.parse(localStorage.getItem(key))', KEY)

    def visible(q, show=True):
        page.locator(q).wait_for(state='visible' if show else 'hidden')

    def tap(q):
        page.locator(q).tap()

    def view(where):
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), where
        if capture:
            capture(page, where)

    put(old)
    page.reload()
    assert page.locator('#listen-next').get_attribute('href').endswith('/podcast/#ep28')
    assert page.locator('#count').inner_text() == '1'
    tap('#audio29 .pill')
    page.wait_for_url('**/podcast/#ep29')
    assert page.locator('.catalog-save').count() == 2
    assert page.locator('#ep28 .catalog-resume').inner_text() == 'Resume at 01:03'
    assert page.locator('#ep29 .catalog-save').is_disabled()
    page.evaluate("sessionStorage.setItem('tcmway.catalog.ep29','312.55')")
    page.reload()
    assert get() == old
    assert page.locator('#ep29 .catalog-resume').inner_text() == 'Resume at 05:12'
    page.evaluate("""sessionStorage.removeItem('tcmway.catalog.ep29');
        dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}))""")
    visible('#ep29 .catalog-resume', False)
    assert page.locator('#ep29 .catalog-save').is_disabled() and get() == old
    page.evaluate("""sessionStorage.setItem('tcmway.catalog.ep29','312.55');
        dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}))""")
    visible('#ep29 .catalog-resume')
    view('player')
    tap('#ep29 .catalog-save')
    visible('#change-episode')
    view('choice')
    assert '01:03' in page.locator('#episode-explain').inner_text()
    tap('.catalog-keep')
    visible('#change-episode', False)
    assert get() == old
    tap('#ep29 .catalog-save')
    page.keyboard.press('Escape')
    visible('#change-episode', False)
    assert get() == old

    # No stale confirmation may overwrite a newer tab's bookmark.
    peer = ctx.new_page()
    peer.goto(origin + '/library/')
    tap('#ep29 .catalog-save')
    changed = item(28, 143.5)
    put(changed, peer)
    tap('.catalog-replace')
    page.locator('#ep29 .catalog-status', has_text='changed').wait_for()
    assert get() == changed
    tap('#ep29 .catalog-save')
    tap('.catalog-replace')
    visible('#ep29 .catalog-save', False)
    visible('#ep28 .catalog-resume', False)
    assert get()['guid'] == item(29, 0)['guid'] and get()['seconds'] == 312.55
    peer.locator('#audio-place29', has_text='5:12').wait_for()
    assert peer.locator('#drop-audio').is_hidden()
    peer.close()

    tap('#ep29 .catalog-progress a')
    page.wait_for_url('**/library/')
    assert page.locator('#count').inner_text() == '1'
    view('library')
    tap('[data-filter=saved]')
    visible('#audio28', False)
    visible('#audio29')
    view('saved')
    tap('#manage')
    with page.expect_download() as exported:
        tap('#export')
    data = json.loads(exported.value.path().read_text())
    assert data == dict(schema=1, stories=[], episode=get())
    tap('#close')
    tap('#listen-next')
    page.wait_for_url('**/podcast/#ep29')
    assert page.locator('#ep29 .catalog-resume').inner_text() == 'Resume at 05:12'
    page.evaluate("sessionStorage.setItem('tcmway.catalog.ep28','73.6')")
    page.reload()
    tap('#ep28 .catalog-save')
    tap('.catalog-replace')
    visible('#ep28 .catalog-save', False)
    assert get()['guid'] == old['guid'] and get()['seconds'] == 73.6
    tap('#ep28 .catalog-progress a')
    page.wait_for_url('**/library/')
    tap('#drop-audio')
    assert not get() and page.locator('#listen-next').is_hidden()
    for bad in [item(30, 56), item(29, 1149), item(28, -7), item(29, '10'), {}, None]:
        put(bad)
        page.evaluate("dispatchEvent(new Event('storage'))")
        assert page.locator('#count').inner_text() == '0'
        visible('#listen-next', False)
    put(item(29, 72))
    page.reload()
    tap('#drop-audio29')
    assert not get()
    put(item(29, 78))
    page.reload()
    tap('#manage')
    tap('#clear')
    assert get()['seconds'] == 78
    tap('#clear')
    assert not get()
    assert page.evaluate("localStorage.getItem('tcmway.analytics.off.v1')") == '1'
    assert not media and not errors, (media, errors)
    ctx.close()
    print('PASS', width, 'legacy, session, BFCache, opt-in, cancel, Escape, stale prompt, bidirectional switch, '
          'peer sync, shortcut, saved filter, export, validation, remove, clear, no preloads')


if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--mute-audio', '--no-proxy-server'])
        for w in (320, 393, 430):
            check(b, sys.argv[1].rstrip('/'), w)
        b.close()
