import os
import asyncio
import subprocess
import hashlib
from datetime import datetime
from playwright.async_api import async_playwright
from pyvirtualdisplay import Display

# ==========================================
# [설정] ZARA (WSL 디버깅 모드)
# ==========================================
TARGET_URL = "https://www.zara.com/kr/ko/man-jackets-l794.html?v1=2351980" 
HDFS_PATH = "/datalake/raw/zara"
LOCAL_TEMP_DIR = "./temp_data_zara"

os.makedirs(LOCAL_TEMP_DIR, exist_ok=True)

async def save_to_hdfs_via_docker(local_path, filename):
    try:
        subprocess.run(f"docker exec fashion-namenode hdfs dfs -mkdir -p {HDFS_PATH}", shell=True, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(f"docker cp {local_path} fashion-namenode:/tmp/{filename}", shell=True, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(f"docker exec fashion-namenode hdfs dfs -put -f /tmp/{filename} {HDFS_PATH}/{filename}", shell=True, check=True, stdout=subprocess.DEVNULL)
        return True
    except:
        return False

async def run():
    print("--- [START] 스크립트 시작 ---", flush=True)
    
    display = None
    try:
        # 1. 가상 모니터 켜기
        print(">>> 1. 가상 모니터(Xvfb) 시동 중...", end="", flush=True)
        display = Display(visible=0, size=(1920, 1080))
        display.start()
        print(" [성공]", flush=True)

        print(">>> 2. Playwright 브라우저 런칭 중...", end="", flush=True)
        async with async_playwright() as p:
            # [핵심] WSL 멈춤 방지 옵션 추가
            browser = await p.chromium.launch(
                headless=False,  # Xvfb 덕분에 False 가능
                args=["--start-maximized", "--no-sandbox", "--disable-dev-shm-usage"],
                env={"DBUS_SESSION_BUS_ADDRESS": "/dev/null"}  # 👈 멈춤 방지 핵심 코드
            )
            print(" [성공]", flush=True)

            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
                viewport={"width": 1920, "height": 1080}
            )
            # 봇 탐지 회피
            await context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            page = await context.new_page()
            product_urls = set()

            try:
                print(f">>> 3. 사이트 접속 시도: {TARGET_URL}", flush=True)
                # 타임아웃 60초
                await page.goto(TARGET_URL, timeout=60000, wait_until="domcontentloaded")
                print(">>>    접속 성공! (로딩 대기 중...)", flush=True)
                
                await asyncio.sleep(5)
                
                # 디버깅용 스크린샷 1
                await page.screenshot(path="debug_zara_step1.png")
                print(">>>    (화면 캡처 완료: debug_zara_step1.png)", flush=True)

                print(">>> 4. 스크롤 다운 시작", flush=True)
                for i in range(5):
                    print(f"       스크롤 {i+1}/5...", flush=True)
                    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    await asyncio.sleep(2)

                print(">>> 5. 상품 링크 추출 중...", flush=True)
                links = await page.locator("li.product-grid-product a").all()
                
                # 만약 그리드 못 찾으면 전체 링크 검색
                if not links:
                    print("   ⚠️ 그리드 클래스 없음. 전체 링크 검색...", flush=True)
                    links = await page.locator("a").all()

                for link in links:
                    href = await link.get_attribute("href")
                    if href and "-p" in href and ".html" in href:
                         product_urls.add(href.split("?")[0])
                
                print(f">>> ✨ 최종 확보한 상품 링크: {len(product_urls)}개", flush=True)
                await page.close()

            except Exception as e:
                print(f"\n❌ 목록 수집 중 에러: {e}", flush=True)
                await page.screenshot(path="error_screenshot.png")
                await browser.close()
                if display: display.stop()
                return

            # 상세 페이지 저장
            if product_urls:
                target_urls = list(product_urls)
                print(f">>> 6. 상세 페이지 {len(target_urls)}개 저장 시작...", flush=True)
                
                sem = asyncio.Semaphore(3)

                async def process_product(url):
                    async with sem:
                        p_page = await context.new_page()
                        try:
                            await p_page.goto(url, timeout=60000)
                            await asyncio.sleep(1)
                            
                            product_id = hashlib.md5(url.encode()).hexdigest()[:10]
                            try: product_id = url.split("-p")[-1].split(".html")[0]
                            except: pass

                            timestamp = datetime.now().strftime('%Y%m%d')
                            filename = f"zara_{product_id}_{timestamp}.html"
                            
                            content = await p_page.content()
                            local_path = os.path.join(LOCAL_TEMP_DIR, filename)
                            with open(local_path, "w", encoding="utf-8") as f:
                                f.write(content)
                            
                            await save_to_hdfs_via_docker(local_path, filename)
                            print(f"   [저장] {filename}", flush=True)
                        except:
                            print(f"   [실패] {url}", flush=True)
                        finally:
                            await p_page.close()

                tasks = [process_product(url) for url in target_urls]
                await asyncio.gather(*tasks)

            await browser.close()

    except Exception as e:
        print(f"\n❌ 치명적 오류: {e}", flush=True)
    finally:
        if display:
            display.stop()
            print(">>> 가상 모니터 종료.", flush=True)
    
    print("--- [END] 작업 완료 ---", flush=True)

if __name__ == "__main__":
    asyncio.run(run())