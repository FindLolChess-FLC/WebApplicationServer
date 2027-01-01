"""Collect current tactics.tools team-composition summaries with Selenium."""
import re
import tempfile

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from Crawling.crawl.browser import create_driver


URL = 'https://tactics.tools/ko/team-compositions'
CARD_SELECTOR = '.tc-summary-wrap'
CARD_SCRIPT = r"""
return Array.from(document.querySelectorAll('.tc-summary-wrap')).map(card => {
    // Each unit slot holds the portrait (some wrapped with an unlock badge) and an
    // absolutely positioned item row.
    const units = Array.from(card.querySelectorAll('div[class*="mx-[3px]"]'));
    return {
        title: card.querySelector('.text-lg.pl-1')?.textContent.trim(),
        tips: Array.from(card.querySelectorAll(
            'div.flex.flex-col.gap-2.text-sm.font-montserrat.font-medium > div > .truncate'
        ), tag => tag.textContent.trim()).filter(Boolean),
        champions: units.map(unit => {
            const items = Array.from(unit.querySelectorAll('.absolute img[alt]'));
            const portrait = Array.from(unit.querySelectorAll('img[alt]'))
                .find(image => image.alt && !items.includes(image));
            return {
                name: portrait?.alt,
                star: 0,
                location: 0,
                items: items.map(item => item.alt),
            };
        }),
        complete: false,
    };
});
"""


# The Korean page still shows these playstyle tags in English.
TIP_PATTERNS = (
    (r'Level (\d+) Reroll', r'\1레벨 리롤 덱입니다.'),
    (r'Fast Level (\d+)', r'\1레벨까지 빠르게 올리는 덱입니다.'),
    (r'Fast Level (\d+)\+', r'\1레벨 이상까지 빠르게 올리는 덱입니다.'),
    (r'Consistent', '성적이 안정적인 덱입니다.'),
    (r'Items Dependent', '핵심 아이템이 갖춰졌을 때 고려합니다.'),
    (r'Emblems Dependent', '상징이 있을 때 고려합니다.'),
)


def korean_tip(tip):
    for pattern, text in TIP_PATTERNS:
        if re.fullmatch(pattern, tip):
            return '· ' + re.sub(pattern, text, tip)
    return tip


def validate_tactics_records(records):
    if not records:
        raise ValueError('tactics.tools 덱 목록이 비어 있습니다.')
    titles = set()
    for record in records:
        title = record.get('title') or ''
        slots = record.get('champions') or []
        if not title or len(title) > 50:
            raise ValueError(f'tactics.tools 덱 제목이 잘못되었습니다: {title}')
        # Different decks may share a title on the site: number them like stored metas.
        number = 2
        while title in titles:
            suffix = f' {number}'
            title = record['title'][:50 - len(suffix)] + suffix
            number += 1
        record['title'] = title
        record['tips'] = [korean_tip(tip) for tip in record.get('tips') or []]
        if not 5 <= len(slots) <= 28 or any(not slot.get('name') for slot in slots):
            raise ValueError(f'{title}: 챔피언 목록이 비어 있거나 잘못되었습니다.')
        if any(slot['location'] != 0 or slot['star'] != 0 for slot in slots):
            raise ValueError(f'{title}: 출처에 없는 배치·별 정보를 추정하면 안 됩니다.')
        titles.add(title)
    return records


def collect_tactics_meta(*, timeout=30, driver_factory=None):
    options = webdriver.ChromeOptions()
    options.add_argument('--headless=new')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--window-size=1440,900')
    options.add_argument('--lang=ko-KR')
    with tempfile.TemporaryDirectory(prefix='flc-tactics-chrome-') as profile:
        options.add_argument(f'--user-data-dir={profile}')
        driver = create_driver(options, driver_factory=driver_factory)
        try:
            driver.set_page_load_timeout(timeout)
            driver.get(URL)
            try:
                WebDriverWait(driver, timeout).until(
                    lambda d: d.find_elements(By.CSS_SELECTOR, CARD_SELECTOR))
            except TimeoutException as exc:
                raise ValueError(f'tactics.tools 덱 목록을 찾지 못했습니다: {driver.title}') from exc
            # Cards are appended as the bottom of the page enters the viewport.
            stable_scrolls = 0
            for _ in range(10):
                before = len(driver.find_elements(By.CSS_SELECTOR, CARD_SELECTOR))
                driver.execute_script('window.scrollTo(0, document.body.scrollHeight)')
                try:
                    WebDriverWait(driver, 2).until(
                        lambda d: len(d.find_elements(By.CSS_SELECTOR, CARD_SELECTOR)) > before)
                except TimeoutException:
                    stable_scrolls += 1
                    if stable_scrolls >= 2:
                        break
                else:
                    stable_scrolls = 0
            return validate_tactics_records(driver.execute_script(CARD_SCRIPT))
        finally:
            driver.quit()
