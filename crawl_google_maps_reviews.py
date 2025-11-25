from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from time import sleep
import csv
from tqdm import tqdm
from webdriver_manager.chrome import ChromeDriverManager

SEARCH_URL = "https://www.google.com/maps/search/Starbucks+London"
OUTPUT_FILE = "starbucks_reviews_all_branches.csv"
MAX_REVIEWS_PER_BRANCH = 200
MAX_BRANCHES = 15


# ======================================
# INIT DRIVER
# ======================================
def init_driver():
    options = Options()
    options.add_argument("--disable-notifications")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--lang=en")
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


# ======================================
# GET ADDRESS AS BRANCH NAME
# ======================================
def get_branch_address(driver):
    # Main address
    try:
        el = driver.find_element(By.XPATH, "//button[@data-item-id='address']")
        return el.text.strip()
    except:
        pass

    # Fallback
    try:
        el = driver.find_element(By.XPATH, "//div[contains(@class,'Io6YTe') and @aria-label]")
        return el.get_attribute("aria-label").strip()
    except:
        return "Unknown Address"


# ======================================
# GET LIST OF BRANCH LINKS
# ======================================
def get_branch_urls(search_url, max_branches=20):
    driver = init_driver()
    driver.get(search_url)
    sleep(5)

    print("🔍 Đang lấy danh sách chi nhánh Starbucks London...")

    urls = set()
    wait = WebDriverWait(driver, 10)

    scroll_panel = wait.until(
        EC.presence_of_element_located(
            (By.XPATH, "//div[contains(@class,'m6QErb DxyBCb')]")
        )
    )

    last_height = 0
    retry = 0

    while len(urls) < max_branches and retry < 8:
        items = driver.find_elements(By.XPATH, "//a[contains(@href,'/maps/place')]")

        for el in items:
            link = el.get_attribute("href")
            if "Starbucks" in link:
                urls.add(link)

        # Scroll
        driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scroll_panel)
        sleep(1.2)

        new_height = driver.execute_script("return arguments[0].scrollHeight", scroll_panel)
        retry = retry + 1 if new_height == last_height else 0
        last_height = new_height

    driver.quit()
    print(f"✔ Tìm thấy {len(urls)} chi nhánh.\n")
    return list(urls)[:max_branches]


# ======================================
# EXPAND REVIEW IF NEEDED
# ======================================
def expand_review(block):
    try:
        btn = block.find_element(By.XPATH, ".//button[contains(text(),'More')] | .//button[contains(text(),'Thêm')]")
        btn.click()
        sleep(0.3)
    except:
        pass


# ======================================
# CRAWL REVIEWS INSIDE 1 BRANCH
# ======================================
def collect_reviews(driver, max_reviews):
    reviews = []
    seen_ids = set()

    pbar = tqdm(total=max_reviews, desc=" Collecting reviews")

    wait = WebDriverWait(driver, 10)
    panel = wait.until(
        EC.presence_of_element_located(
            (By.XPATH, "//div[contains(@class,'m6QErb DxyBCb kA9KIf dS8AEf')]")
        )
    )

    last_count = 0
    retry_scroll = 0

    while len(reviews) < max_reviews and retry_scroll < 10:
        rows = driver.find_elements(By.XPATH, "//div[@data-review-id]")

        for block in rows:
            try:
                rid = block.get_attribute("data-review-id")
                if rid in seen_ids:
                    continue

                expand_review(block)

                star_el = block.find_element(By.CSS_SELECTOR, "span.kvMYJc")
                star = int(star_el.get_attribute("aria-label")[0])

                text_el = block.find_element(By.CSS_SELECTOR, "span.wiI7pd")
                text = text_el.text.strip()

                if text:
                    seen_ids.add(rid)
                    reviews.append((rid, star, text))
                    pbar.update(1)

            except:
                continue

        driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", panel)
        sleep(1.2)

        retry_scroll = retry_scroll + 1 if len(reviews) == last_count else 0
        last_count = len(reviews)

    pbar.close()
    return reviews[:max_reviews]


# ======================================
# CRAWL 1 BRANCH
# ======================================
def crawl_branch(url):
    driver = init_driver()
    driver.get(url)
    sleep(5)

    wait = WebDriverWait(driver, 15)

    # Branch name = Address
    branch_address = get_branch_address(driver)
    print(f"\n🏪 Crawling branch: {branch_address}")

    # Open review tab
    try:
        review_tab = wait.until(
            EC.element_to_be_clickable(
                (By.XPATH,
                 "//button[contains(@aria-label,'reviews')] | //button[contains(@aria-label,'Review')]")
            )
        )
        review_tab.click()
        sleep(3)
    except:
        print("⚠ Không có tab review!")
        return branch_address, []

    reviews = collect_reviews(driver, MAX_REVIEWS_PER_BRANCH)
    driver.quit()
    return branch_address, reviews


# ======================================
# MAIN: CRAWL ALL BRANCHES
# ======================================
def crawl_all():
    branches = get_branch_urls(SEARCH_URL, MAX_BRANCHES)

    with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["branch", "review_id", "star", "review"])

        for url in branches:
            branch_address, reviews = crawl_branch(url)

            for rid, star, text in reviews:
                writer.writerow([branch_address, rid, star, text])

            print(f"✔ Done: {branch_address} ({len(reviews)} reviews)")

    print("\n🎉 COMPLETED CRAWLING ALL BRANCHES!")


if __name__ == "__main__":
    crawl_all()
