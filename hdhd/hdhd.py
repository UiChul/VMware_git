import csv
import re
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
# 페이지 로딩 에러 무시를 위한 예외 처리
from selenium.common.exceptions import TimeoutException, WebDriverException

CSV_FILENAME = "11.csv"

def setup_fast_driver():
    chrome_options = Options()
    
    # 1. 페이지 로딩 전략: HTML 뼈대만 로딩되면 즉시 진행
    chrome_options.page_load_strategy = 'eager'
    
    # 2. 크롬 내부 설정 (이미지 로딩 차단, 불필요한 알림 차단)
    prefs = {
        "profile.managed_default_content_settings.images": 2, # 2는 차단을 의미
        "profile.default_content_setting_values.notifications": 2
    }
    chrome_options.add_experimental_option("prefs", prefs)
    
    # 리눅스 환경 안정성을 위한 추가 옵션
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    # 전체 페이지 응답 타임아웃을 15초로 제한 (무한 로딩 방지)
    driver.set_page_load_timeout(15) 
    return driver

def get_webtoon_links_fast(driver, day, page):
    url = f"https://hdhd510.net/wt/%EC%97%B0%EC%9E%AC%EC%A4%91/{day}/all/%EC%B5%9C%EC%8B%A0/%EC%A0%84%EC%B2%B4?gbun=&wpage=&page={page}"
    print(f"\n[탐색] 요일:{day}, 페이지:{page}")
    
    try:
        driver.get(url)
    except TimeoutException:
        print("  [경고] 페이지 로딩 타임아웃 (HTML은 로딩되었을 수 있으므로 계속 진행합니다)")
    
    webtoon_links = []
    try:
        # 3. 스마트 대기: 해당 요소가 나타날 때까지만 최대 5초 대기
        items = WebDriverWait(driver, 5).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.section-item-inner a"))
        )
        for item in items:
            href = item.get_attribute("href")
            if href and "webtoon" in href:
                webtoon_links.append(href)
    except TimeoutException:
        # 5초가 지나도 요소가 안 나타나면 해당 페이지에 내용이 없는 것으로 간주
        pass
        
    return list(set(webtoon_links))

def get_episode_links_fast(driver, webtoon_url):
    try:
        driver.get(webtoon_url)
    except TimeoutException:
        pass # 타임아웃 무시
        
    episodes = []
    try:
        # 3. 스마트 대기: 회차 리스트(tr.tborder)가 나타날 때까지만 대기
        rows = WebDriverWait(driver, 5).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "tr.tborder"))
        )
        for row in rows:
            onclick_text = row.get_attribute("onclick")
            if onclick_text:
                match = re.search(r"location\.href='([^']+)'", onclick_text)
                if match:
                    ep_url = match.group(1)
                    ep_title = row.text.strip().replace('\n', ' ')
                    if not ep_title:
                        ep_title = f"회차_{ep_url.split('/')[-2]}"
                    episodes.append((ep_title, ep_url))
    except TimeoutException:
        pass
        
    episodes.reverse()
    return episodes

def append_to_csv(data_list):
    file_exists = os.path.isfile(CSV_FILENAME)
    with open(CSV_FILENAME, mode='a', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Day", "Webtoon_Main_URL", "Episode_Title", "Episode_URL"])
        writer.writerows(data_list)

def main():
    driver = setup_fast_driver()
    
    try:
        for day in range(6, 7): 
            print(f"\n{'='*50}\n🎯 요일 [{day}] 초고속 수집 시작\n{'='*50}")
            page = 1
            
            while True:
                wt_links = get_webtoon_links_fast(driver, day, page)
                
                if not wt_links:
                    print(f"  [알림] 더 이상 웹툰이 없습니다. 다음 요일로 넘어갑니다.")
                    break
                
                print(f"  => 발견: {len(wt_links)}개")
                
                for wt_url in wt_links:
                    ep_list = get_episode_links_fast(driver, wt_url)
                    print(f"    - 수집 회차: {len(ep_list)}개 (CSV 저장 중...)")
                    
                    batch_data = [[day, wt_url, ep, url] for ep, url in ep_list]
                    append_to_csv(batch_data)
                
                page += 1
                
    except Exception as e:
        print(f"\n❌ [에러 발생]: {e}")
    finally:
        driver.quit()
        print(f"\n종료되었습니다.")

if __name__ == "__main__":
    main()