"""Use the deployment server's original headless Firefox setup on Linux."""
import os
import re
import sys
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService


def _is_linux():
    return sys.platform.startswith('linux')


def require_season_page(driver, season, label):
    """lolchess.gg stat pages now title their h2 '통계'; the tab title still names the set."""
    pattern = rf'시즌\s*{season}\s*(?:\(세트\s*{season}\)\s*)?{label}'
    headings = (heading.text for heading in driver.find_elements(By.TAG_NAME, 'h2'))
    if not any(re.search(pattern, str(text)) for text in (*headings, driver.title)):
        raise ValueError(f'요청한 시즌{season} 페이지가 아닙니다: {driver.current_url}')


def create_driver(chrome_options, *, headless=True, driver_factory=None,
                  firefox_user_agent=None):
    if driver_factory is not None:
        return driver_factory(options=chrome_options)

    if _is_linux():
        firefox_binary = os.environ.get('FIREFOX_BIN', '/usr/bin/firefox')
        geckodriver = os.environ.get('GECKODRIVER_PATH', '/usr/local/bin/geckodriver')
        if not Path(firefox_binary).is_file() or not Path(geckodriver).is_file():
            raise RuntimeError(
                'Linux 크롤링에는 Firefox와 GeckoDriver가 필요합니다. '
                f'확인할 경로: {firefox_binary}, {geckodriver}. '
                '필요하면 FIREFOX_BIN, GECKODRIVER_PATH를 지정하세요.'
            )

        options = FirefoxOptions()
        options.set_preference('intl.accept_languages', 'ko,ko-KR,ko-kr')
        # The crawlers explicitly wait for their data; unrelated images may load slowly.
        options.page_load_strategy = 'eager'
        if headless:
            options.add_argument('--headless')
        options.binary_location = firefox_binary
        if firefox_user_agent:
            options.set_preference('general.useragent.override', firefox_user_agent)
        driver = webdriver.Firefox(
            service=FirefoxService(geckodriver), options=options,
        )
        driver.set_window_size(1440, 900)
        return driver

    if os.environ.get('CHROME_BIN'):
        chrome_options.binary_location = os.environ['CHROME_BIN']
    driver_path = os.environ.get('CHROMEDRIVER_PATH')
    service = ChromeService(executable_path=driver_path) if driver_path else ChromeService()
    return webdriver.Chrome(options=chrome_options, service=service)
