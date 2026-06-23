from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

OUT = Path('probe_output')
OUT.mkdir(exist_ok=True)

DEFAULT_URLS = [
    'https://www.nycgovparks.org/facilities/recreationcenters/X104/schedule#Center',
    'https://www.nycgovparks.org/facilities/recreationcenters/X044/schedule#Center',
]

PROGRAM_RE = re.compile(r'#program_\d+')
NEXT_RE = re.compile(r'Next\s+7\s+days', re.I)
BLOCK_RE = re.compile(r'403|Forbidden|Access Denied|Request blocked', re.I)


def safe_name(url: str) -> str:
    p = urlparse(url)
    bits = [x for x in p.path.split('/') if x]
    return '_'.join(bits[-4:]).replace('-', '_') or 'page'


def scan_page(page, url: str) -> dict:
    started = datetime.now(timezone.utc).isoformat()
    name = safe_name(url)

    response_status = 'none'
    final_url = url
    title = ''
    text = ''
    html = ''
    error = ''

    try:
        response = page.goto(url, wait_until='domcontentloaded', timeout=60000)
        response_status = str(response.status) if response else 'none'
        page.wait_for_timeout(2500)
        title = page.title()
        final_url = page.url
        text = page.locator('body').inner_text(timeout=10000)
        html = page.content()
        page.screenshot(path=str(OUT / f'{name}.png'), full_page=True)
    except PlaywrightTimeoutError as e:
        error = f'timeout: {e}'
    except Exception as e:
        error = f'{type(e).__name__}: {e}'

    (OUT / f'{name}.txt').write_text(text or '', encoding='utf-8')
    (OUT / f'{name}.html').write_text(html or '', encoding='utf-8')

    program_count = len(set(PROGRAM_RE.findall(html + '\n' + text)))
    next_count = len(NEXT_RE.findall(text + '\n' + html))
    blocked = bool(BLOCK_RE.search(text + '\n' + html + '\n' + error)) or response_status in {'403', '429'}

    return {
        'started': started,
        'url': url,
        'final_url': final_url,
        'status': response_status,
        'title': title,
        'program_links': program_count,
        'next_7_days_mentions': next_count,
        'blocked': blocked,
        'error': error,
        'text_file': str(OUT / f'{name}.txt'),
        'html_file': str(OUT / f'{name}.html'),
        'screenshot': str(OUT / f'{name}.png'),
    }


def main() -> int:
    urls = sys.argv[1:] or DEFAULT_URLS
    rows = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={'width': 1366, 'height': 1800},
            user_agent=(
                'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
                '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
            ),
        )

        for url in urls:
            page = context.new_page()
            rows.append(scan_page(page, url))
            page.close()

        browser.close()

    lines = []
    lines.append('NYC Parks headless browser probe')
    lines.append('Generated: ' + datetime.now(timezone.utc).isoformat())
    lines.append('')

    ok_any = False
    for r in rows:
        ok = (not r['blocked']) and int(r['program_links']) > 0
        ok_any = ok_any or ok
        lines.extend([
            f"URL: {r['url']}",
            f"Final: {r['final_url']}",
            f"HTTP: {r['status']}",
            f"Title: {r['title']}",
            f"Program links: {r['program_links']}",
            f"Next 7 days mentions: {r['next_7_days_mentions']}",
            f"Blocked: {'yes' if r['blocked'] else 'no'}",
            f"Result: {'PASS' if ok else 'FAIL'}",
            f"Text: {r['text_file']}",
            f"HTML: {r['html_file']}",
            f"Screenshot: {r['screenshot']}",
            ''
        ])
        if r['error']:
            lines.append('Error: ' + r['error'])
            lines.append('')

    report = '\n'.join(lines)
    (OUT / 'probe_report.txt').write_text(report, encoding='utf-8')
    print(report)

    return 0 if ok_any else 2


if __name__ == '__main__':
    raise SystemExit(main())
