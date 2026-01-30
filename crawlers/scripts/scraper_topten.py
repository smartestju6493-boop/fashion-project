import os
import asyncio
import subprocess
import hashlib
import re
from datetime import datetime
from playwright.async_api import async_playwright

TARGET_URL = "https://topten10.goodwearmall.com/display/category/list?dspCtgryNo=SSMA41A04"
HDFS_PATH = "/datalake/raw/topten"
LOCAL_TEMP_DIR = "./temp_data_topten"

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
    print("--- [START] 탑텐 크롤러 시작 (Headless Mode) ---", flush=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--start-maximized"
            ]
        )
        
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        await context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        page = await context.new_page()
        
        print(f">>> 1. 목록 페이지 접속: {TARGET_URL}", flush=True)
        try:
            await page.goto(TARGET_URL, timeout=60000, wait_until="domcontentloaded")
        except Exception as e:
            print(f"❌ 접속 실패: {e}")
            await browser.close()
            return

        collected_products = {} # {god_no: url}
        page_num = 1
        
        while True:
            print(f">>> [Page {page_num}] 상품 스캔 중...", flush=True)
            
            previous_height = 0
            no_change_count = 0
            while True:
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(1)
                current_height = await page.evaluate("document.body.scrollHeight")
                if current_height == previous_height:
                    no_change_count += 1
                    if no_change_count >= 3: break
                else:
                    no_change_count = 0
                previous_height = current_height
            
            items = await page.locator("a.tile-link").all()
            print(f"       발견된 항목 수: {len(items)}개", flush=True)
            
            new_items_found = False
            for item in items:
                try:
                    onclick = await item.get_attribute("onclick")
                    if onclick and "goGodDetail" in onclick:
                        match = re.search(r"goGodDetail\('([^']+)'", onclick)
                        if match:
                            god_no = match.group(1)
                            if god_no not in collected_products:
                                detail_url = f"https://topten10.goodwearmall.com/product/{god_no}/detail"
                                collected_products[god_no] = detail_url
                                new_items_found = True
                except:
                    continue

            print(f"       현재까지 확보된 상품: {len(collected_products)}개", flush=True)
            
            next_btn = page.locator("div.pagination button.next")
            if await next_btn.count() > 0 and not await next_btn.is_disabled():
                print("       다음 페이지로 이동...", flush=True)
                await next_btn.click()
                await page.wait_for_timeout(3000)
                page_num += 1
            else:
                print("       마지막 페이지입니다.", flush=True)
                break
        
        if collected_products:
            print(f"\n>>> 2. 상세 페이지 {len(collected_products)}개 저장 시작...", flush=True)
            
            sem = asyncio.Semaphore(5)

            async def process_product(god_no, url):
                async with sem:
                    p_page = await context.new_page()
                    try:
                        await p_page.goto(url, timeout=60000)
                        try:
                            await p_page.wait_for_selector(".goods-tit", timeout=5000)
                        except: pass
                        
                        timestamp = datetime.now().strftime('%Y%m%d')
                        filename = f"topten_{god_no}_{timestamp}.html"
                        
                        content = await p_page.content()
                        
                        if len(content) < 1000:
                            print(f"   ⚠️  [차단 의심] {god_no} (용량 적음)", flush=True)
                            return

                        local_path = os.path.join(LOCAL_TEMP_DIR, filename)
                        with open(local_path, "w", encoding="utf-8") as f:
                            f.write(content)
                        
                        await save_to_hdfs_via_docker(local_path, filename)
                        
                    except Exception as e:
                        print(f"   [실패] {god_no}: {e}", flush=True)
                    finally:
                        await p_page.close()

            tasks = [process_product(god_no, url) for god_no, url in collected_products.items()]
            await asyncio.gather(*tasks)

        await browser.close()
    
    print("--- [END] 탑텐 크롤링 완료 ---", flush=True)

if __name__ == "__main__":
    asyncio.run(run())