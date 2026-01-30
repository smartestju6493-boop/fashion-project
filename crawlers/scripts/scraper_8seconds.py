import os
import asyncio
import subprocess
from datetime import datetime
from playwright.async_api import async_playwright

# target url
BASE_URL = "https://www.ssfshop.com/8Seconds/Outerwear/list?dspCtgryNo=SFMA41A07&brandShopNo=BDMA07A01&brndShopId=8SBSS"
HDFS_PATH = "/datalake/raw/8seconds"
LOCAL_TEMP_DIR = "./temp_data_8seconds"

os.makedirs(LOCAL_TEMP_DIR, exist_ok=True)

async def save_to_hdfs_via_docker(local_path, filename):
    try:
        subprocess.run(f"docker exec fashion-namenode hdfs dfs -mkdir -p {HDFS_PATH}", shell=True, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(f"docker cp {local_path} fashion-namenode:/tmp/{filename}", shell=True, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(f"docker exec fashion-namenode hdfs dfs -put -f /tmp/{filename} {HDFS_PATH}/{filename}", shell=True, check=True, stdout=subprocess.DEVNULL)
        size_kb = os.path.getsize(local_path) / 1024
        print(f"   [HDFS 저장] {filename} ({size_kb:.1f} KB)", flush=True)
        return True
    except:
        return False

async def run():
    print("--- [START] 8seconds 크롤러 ---", flush=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        await context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        page = await context.new_page()
        
        print(f">>> 1. 목록 접속: {BASE_URL}", flush=True)
        await page.goto(BASE_URL, timeout=60000, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)
        
        try: await page.evaluate("document.querySelectorAll('.btn_close').forEach(b => b.click())")
        except: pass

        # 페이지 확인
        for page_num in range(1, 5):
            print(f"\n>>> [Page {page_num}] 진입 중...", flush=True)
            
            # 페이지 이동
            if page_num > 1:
                try:
                    await page.click(f"#page_{page_num}")
                    await page.wait_for_timeout(3000)
                except Exception as e:
                    print(f"   ⚠️ 페이지 {page_num} 이동 실패 (끝?): {e}")
                    break

            # 스크롤 다운
            for _ in range(3):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(1)

            # 현재 페이지의 상품 개수 확인
            count = await page.locator("li.god-item").count()
            print(f"     발견된 항목 수: {count}개 -> 순차 수집 시작", flush=True)

            for i in range(count):
                try:
                    # Stale Element 방지
                    items = page.locator("li.god-item")
                    if i >= await items.count(): break
                    
                    item = items.nth(i)
                    model_code = await item.get_attribute("view-godno")
                    
                    if not model_code: continue
                    
                    print(f"   [{i+1}/{count}] {model_code} 처리 중...", end="", flush=True)

                    link = item.locator("a").first
                    await link.click()
                    
                    try:
                        await page.wait_for_selector(".gods-about", timeout=5000)
                    except:
                        print(" [로딩실패/Skip]")
                        await page.go_back()
                        await page.wait_for_timeout(1000)
                        continue

                    # 저장
                    content = await page.content()
                    timestamp = datetime.now().strftime('%Y%m%d')
                    filename = f"8seconds_{model_code}_{timestamp}.html"
                    local_path = os.path.join(LOCAL_TEMP_DIR, filename)
                    
                    with open(local_path, "w", encoding="utf-8") as f:
                        f.write(content)
                    
                    # HDFS 업로드
                    if await save_to_hdfs_via_docker(local_path, filename):
                        print(" [완료]", flush=True)
                    else:
                        print(" [HDFS실패]", flush=True)

                    # 뒤로 가기 (목록으로 복귀)
                    await page.go_back()
                    
                    # 목록 복귀 후 안정화 대기
                    await page.wait_for_timeout(1500)

                except Exception as e:
                    print(f"\n      ❌ 에러: {e}", flush=True)
                    try: await page.go_back()
                    except: pass
                    continue

        await browser.close()
    print("--- [END] 8seconds 크롤링 완료 ---", flush=True)

if __name__ == "__main__":
    asyncio.run(run())