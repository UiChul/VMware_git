import time
import os
import csv
import re
from datetime import datetime
from mss import mss
from mss.tools import to_png
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import pyautogui

# ----------------------------------------------------
# ⚙️ 체증 환경 설정
# ----------------------------------------------------
CSV_FILENAME = "hdhd_final.csv" # 앞서 수집 완료한 CSV 파일명
BASE_SAVE_DIR = "./evidence_captures"      # 증거물이 저장될 최상위 루트 폴더
COMPLETED_LOG = "completed_captures.txt"   # 끊겼을 때 이어하기를 위한 완료 기록장

def sanitize_filename(title):
    """파일명으로 사용할 수 없는 특수문자를 안전하게 제거합니다."""
    return re.sub(r'[\\/*?:"<>|]', "", title).strip()

def load_completed_urls():
    """이미 채증 완료된 URL 목록을 기록장에서 불러옵니다."""
    if not os.path.exists(COMPLETED_LOG):
        return set()
    with open(COMPLETED_LOG, mode='r', encoding='utf-8') as f:
        return set(line.strip() for line in f)

def mark_as_completed(url):
    """채증이 완료된 URL을 기록장에 추가 저장합니다."""
    with open(COMPLETED_LOG, mode='a', encoding='utf-8') as f:
        f.write(url + "\n")

def phase2_evidence_capture():
    print("1. 체증용 브라우저를 설정하고 초기화합니다...")
    chrome_options = Options()
    chrome_options.add_argument("--window-size=1200,900")
    chrome_options.add_argument("--window-position=0,0")
    
    # 주의: 채증 단계에서는 본문 이미지가 온전히 다 보여야 하므로 
    # 수집기(Phase 1)처럼 이미지 로딩을 차단하거나 eager 모드를 쓰지 않습니다.
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    
    print("\n[대기] 브라우저 활성화 완료. 10초 내로 우측 빈 공간에 UTCK 프로그램을 배치하세요.")
    time.sleep(10)
    
    # 이어받기 로그 및 CSV 파일 로드
    completed_urls = load_completed_urls()
    target_data = []
    
    if not os.path.exists(CSV_FILENAME):
        print(f"❌ [에러] '{CSV_FILENAME}' 파일이 존재하지 않습니다. 수집(Phase 1)을 먼저 진행해 주세요.")
        driver.quit()
        return

    with open(CSV_FILENAME, mode='r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        next(reader) # 헤더(컬럼명) 행 제외
        for row in reader:
            if row:
                target_data.append(row)
                
    total_count = len(target_data)
    print(f"\n총 {total_count}개의 수집 목록 중 작업을 시작합니다. (기 완료 건은 자동 제외)")

    with mss() as sct:
        # 멀티 모니터 환경 대응 (주 모니터 인덱스 타겟팅)
        monitor_index = 1 if len(sct.monitors) > 1 else 0
        monitor = sct.monitors[monitor_index]
        
        for index, row in enumerate(target_data):
            day, wt_main_url, ep_title, ep_url = row
            
            # 이미 처리한 URL은 연산 없이 스킵 (초고속 패스)
            if ep_url in completed_urls:
                continue
                
            # 요일별 타겟 저장 폴더 동적 생성
            day_folder = os.path.join(BASE_SAVE_DIR, f"Day_{day}")
            os.makedirs(day_folder, exist_ok=True)
            
            # 고유 식별을 위해 메인 URL에서 웹툰 고유 ID 추출 및 제목 정제
            wt_id = wt_main_url.split('/')[-1]
            safe_title = sanitize_filename(ep_title)
            timestamp = datetime.now().strftime("%H%M%S")
            
            print(f"\n[{index+1}/{total_count}] 요일: {day} | {ep_title} 채증 시작...")
            
            try:
                # 1. 대상 회차 URL로 브라우저 이동
                driver.get(ep_url)
                
                # 불법 사이트 특유의 느린 무거운 타사 광고 및 본문 로딩 속도를 고려해 대기
                time.sleep(3.5) 
                
                # 2. 검증된 80% 화면 배율 축소 적용
                driver.execute_script("document.body.style.zoom='80%';")
                time.sleep(0.8) # 축소 후 레이아웃 재배치용 미세 대기
                
                # ----------------------------------------------------
                # 3. 상단 채증 영역 이동 및 캡처 (Home -> PageDown 2번)
                # ----------------------------------------------------
                pyautogui.press('home')
                time.sleep(0.8) # 최상단 이동 스크롤 대기
                
                # 테스트로 찾아내신 가장 이상적인 상단 광고 스킵 간격 적용
                pyautogui.press('pagedown', presses=2, interval=0.4)
                time.sleep(0.8) # 키 입력 후 렌더링 안정을 위한 대기
                
                top_filename = os.path.join(day_folder, f"{wt_id}_01_top_{timestamp}.png")
                sct_img = sct.grab(monitor)
                to_png(sct_img.rgb, sct_img.size, output=top_filename)
                
                # ----------------------------------------------------
                # 4. 하단 채증 영역 이동 및 캡처 (End -> PageUp 2번)
                # ----------------------------------------------------
                pyautogui.press('end')
                time.sleep(0.8) # 최하단 이동 스크롤 대기
                
                # 테스트로 찾아내신 가장 이상적인 하단 댓글/광고 스킵 간격 적용
                pyautogui.press('pageup', presses=2, interval=0.4)
                time.sleep(0.8) 
                
                bottom_filename = os.path.join(day_folder, f"{wt_id}_02_bottom_{timestamp}.png")
                sct_img = sct.grab(monitor)
                to_png(sct_img.rgb, sct_img.size, output=bottom_filename)
                
                print(f"  -> 📸 상/하단 캡처 파일 저장 완료 (Day_{day})")
                
                # 정상적으로 파일 두 장이 완료되면 기록장에 저장하여 다음 실행 시 스킵 보장
                mark_as_completed(ep_url)
                
            except Exception as e:
                print(f"❌ [에러 발생] {ep_title} 채증 중 오류가 발생하여 건너뜁니다: {e}")
                continue
                
    driver.quit()
    print("\n✅ 모든 대상 요일의 웹툰 채증 자동화 프로세스가 완료되었습니다.")

if __name__ == "__main__":
    phase2_evidence_capture()