import time
import random
import json
import os
import csv
import re
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from webdriver_manager.chrome import ChromeDriverManager

# ========== CONFIG ==========
COOKIES_CSV = "cookies.csv"   # optional, not needed for quotes.toscrape.com
TARGET_URL = "http://quotes.toscrape.com/page/1/"
OUTPUT_JSON = "quotes_links.json"
PROFILES_JSON = "quotes_profiles.json"
BASE_URL = "http://quotes.toscrape.com"
WAIT_SECONDS = 10
DELAY_MIN = 1
DELAY_MAX = 2
# ============================

RE_ID = re.compile(r"/page/(\d+)/")


def parse_cookie_string(cookie_string):
    cookies = []
    if not cookie_string:
        return cookies
    for part in cookie_string.split(';'):
        part = part.strip()
        if not part:
            continue
        if '=' not in part:
            continue
        name, value = part.split('=', 1)
        cookies.append((name.strip(), value.strip()))
    return cookies


def add_cookies_to_driver(driver, cookies, domain=".toscrape.com"):
    for name, value in cookies:
        cookie_dict = {"name": name, "value": value, "domain": domain}
        try:
            driver.add_cookie(cookie_dict)
        except Exception:
            try:
                driver.add_cookie({"name": name, "value": value})
            except Exception:
                print(f"Could not add cookie: {name}")


def extract_links_on_page(driver):
    elements = driver.find_elements(By.CSS_SELECTOR, "span a")
    urls = []
    for el in elements:
        href = el.get_attribute("href")
        if href and "author" in href:
            urls.append(href)
    return list(dict.fromkeys(urls))  # unique preserving order


def find_next_button(driver):
    try:
        btn = driver.find_element(By.CSS_SELECTOR, 'li.next a')
        if not btn.is_displayed():
            return None
        return btn
    except Exception:
        return None


def scrape_listing_pages(driver, wait, pages_limit):
    collected = []
    page = 1
    while True:
        print(f"Scraping listing page {page}...")
        links = extract_links_on_page(driver)
        for u in links:
            if u not in collected:
                collected.append(u)
        if pages_limit is not None and page >= pages_limit:
            break
        next_btn = find_next_button(driver)
        if not next_btn:
            break
        driver.execute_script("arguments[0].click();", next_btn)
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div.quote')))
        except Exception:
            time.sleep(1)
        page += 1
        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
    return collected


def scrape_profiles(driver, wait, links):
    results = []
    for idx, url in enumerate(links, start=1):
        print(f"Visiting profile {idx}/{len(links)}: {url}")
        try:
            driver.get(url)
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'h3.author-title')))

            name = driver.find_element(By.CSS_SELECTOR, 'h3.author-title').text.strip()
            born = driver.find_element(By.CSS_SELECTOR, 'span.author-born-date').text.strip()
            location = driver.find_element(By.CSS_SELECTOR, 'span.author-born-location').text.strip()
            desc = driver.find_element(By.CSS_SELECTOR, 'div.author-description').text.strip()

            results.append({
                "profile": url,
                "name": name,
                "born": born,
                "location": location,
                "description": desc
            })

            time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
        except Exception as e:
            print(f"Error scraping profile {url}: {e}")
            results.append({"profile": url, "name": None, "born": None, "location": None, "description": None})
    return results


def main():
    pages_limit = 2  # demo: scrape 2 pages max
    print("Pages limit:", pages_limit)

    options = Options()
    options.add_argument("--headless=new")  # run headless for demo
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    wait = WebDriverWait(driver, WAIT_SECONDS)

    all_links_results = {}

    try:
        driver.get(TARGET_URL)
        collected = scrape_listing_pages(driver, wait, pages_limit)
        print(f"Collected {len(collected)} author links")
        all_links_results["quotes_demo"] = collected
    finally:
        driver.quit()

    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(all_links_results, f, indent=2, ensure_ascii=False)
    print(f"Saved listing links to {OUTPUT_JSON}")

    # scrape profiles
    profiles_results = {}
    options = Options()
    options.add_argument("--headless=new")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, WAIT_SECONDS)

    try:
        profs = scrape_profiles(driver, wait, all_links_results["quotes_demo"])
        profiles_results["quotes_demo"] = profs
    finally:
        driver.quit()

    with open(PROFILES_JSON, 'w', encoding='utf-8') as f:
        json.dump(profiles_results, f, indent=2, ensure_ascii=False)

    print(f"Saved profiles output to {PROFILES_JSON}")
    print(json.dumps(profiles_results, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
