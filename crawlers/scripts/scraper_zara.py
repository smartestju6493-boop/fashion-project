import os
import asyncio
import subprocess
import hashlib
from datetime import datetime
from playwright.async_api import async_playwright

TARGET_URL = "https://www.zara.com/kr/ko/woman-outerwear-l1184.html?v1=2419032" 
HDFS_PATH = "/datalake/raw/zara"
LOCAL_TEMP_DIR = "./temp_data_zara"

os.makedirs(LOCAL_TEMP_DIR, exist_ok=True)

async def save_to_hdfs_via_docker(local_path, filename):
    try:
        subprocess.run(f"docker exec fashion-namenode hdfs dfs -mkdir -p {HDFS_PATH}", shell=True, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(f"docker cp {local_path} fashion-namenode:/tmp/{filename}", shell=True, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(f"docker exec fashion-namenode hdfs dfs -put -f /tmp/{filename} {HDFS_PATH}/{filename}", shell=True, check=True, stdout=subprocess.DEVNULL)
        size_kb = os.path.getsize(local_path) / 1024
        print(f"  ✅ [HDFS] 업로드 완료: {filename} ({size_kb:.1f} KB)")
        return True
    except Exception as e:
        print(f"  ❌ [HDFS] 업로드 실패: {e}")
        return False

async def run():
    print(f">>> [Playwright] ZARA 접속 시작: {TARGET_URL}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=["--start-maximized"]) 
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        await context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        page = await context.new_page()
        product_urls = set()

        try:
            await page.goto(TARGET_URL, timeout=90000)
            await page.wait_for_timeout(3000)

            print(">>> 스크롤 다운 중 (ZARA는 무한 스크롤)...")
            for i in range(10):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(1.5)

            print(">>> 상품 링크 추출 중...")
            links = await page.locator("a").all()
            
            for link in links:
                href = await link.get_attribute("href")
                if href and "-p" in href and ".html" in href:
                    clean_url = href.split("?")[0]
                    product_urls.add(clean_url)
            
            print(f">>> 최종 확보한 상품 링크: {len(product_urls)}개")
            await page.close()

        except Exception as e:
            print(f"❌ 목록 수집 실패: {e}")
            await browser.close()
            return

        target_urls = list(product_urls)
        print(f">>> {len(target_urls)}개의 ZARA 상품을 저장합니다...")
        
        sem = asyncio.Semaphore(3)

        async def process_product(url):
            async with sem:
                p_page = await context.new_page()
                try:
                    await p_page.goto(url, timeout=60000)
                    try:
                        await p_page.wait_for_load_state("domcontentloaded", timeout=5000)
                    except: pass

                    # ID 추출
                    try:
                        product_id = url.split("-p")[-1].split(".html")[0]
                    except:
                        product_id = hashlib.md5(url.encode()).hexdigest()[:10]

                    timestamp = datetime.now().strftime('%Y%m%d')
                    filename = f"zara_{product_id}_{timestamp}.html"
                    
                    content = await p_page.content()
                    local_filepath = os.path.join(LOCAL_TEMP_DIR, filename)
                    with open(local_filepath, "w", encoding="utf-8") as f:
                        f.write(content)
                    
                    await save_to_hdfs_via_docker(local_filepath, filename)
                    
                except Exception as e:
                    print(f"   ⚠️  실패 ({url}): {e}")
                finally:
                    await p_page.close()

        tasks = [process_product(url) for url in target_urls]
        await asyncio.gather(*tasks)
        
        await browser.close()
        print(">>> ZARA 크롤링 완료.")

if __name__ == "__main__":
    asyncio.run(run())