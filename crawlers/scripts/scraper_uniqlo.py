import os
import asyncio
import subprocess
import hashlib
from datetime import datetime
from playwright.async_api import async_playwright

TARGET_URL = "https://www.uniqlo.com/kr/ko/women/outerwear"
HDFS_PATH = "/datalake/raw/uniqlo"
LOCAL_TEMP_DIR = "./temp_data_uni"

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
    print(f">>> [Playwright] 유니클로 접속 시작: {TARGET_URL}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        
        page = await context.new_page()
        product_urls = set()

        try:
            await page.goto(TARGET_URL, timeout=60000)
            await page.wait_for_load_state("domcontentloaded")
            
            print(">>> 상품 목록 로딩 중 (끝까지 스크롤합니다)...")
            
            last_height = await page.evaluate("document.body.scrollHeight")
            scroll_count = 0
            
            while True:
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(2) # 로딩 대기
                
                new_height = await page.evaluate("document.body.scrollHeight")
                if new_height == last_height:
                    print(">>> 스크롤 완료! (더 이상 불러올 상품이 없습니다.)")
                    break
                
                last_height = new_height
                scroll_count += 1
                if scroll_count % 5 == 0:
                    print(f"   ... 스크롤 다운 {scroll_count}회차")

            # 링크 수집
            all_links = await page.locator("a").all()
            print(f">>> 페이지 내 전체 링크 스캔: {len(all_links)}개")

            for link in all_links:
                href = await link.get_attribute("href")
                if href and ("/products/" in href or "/goods/" in href):
                    blacklist = ["review", "cart", "login", "my-account", "wishlist"]
                    if not any(bad_word in href for bad_word in blacklist):
                        if not href.startswith("http"):
                            href = f"https://www.uniqlo.com{href}"
                        product_urls.add(href)
            
            print(f">>> 최종 확보한 상품 링크: {len(product_urls)}개")
            await page.close()

        except Exception as e:
            print(f"❌ 목록 수집 중 에러: {e}")
            await browser.close()
            return

        if not product_urls:
            print("❌ 상품을 하나도 못 찾았습니다.")
            await browser.close()
            return

        target_urls = list(product_urls)
        print(f">>> {len(target_urls)}개의 상품 원본 소스를 저장합니다...")
        
        sem = asyncio.Semaphore(3) # 동시 접속 3개

        async def process_product(url):
            async with sem:
                p_page = await context.new_page()
                try:
                    await p_page.goto(url, timeout=60000)
                    
                    # 로딩 대기 (이미지/가격이 뜰 때까지)
                    try:
                        await p_page.wait_for_load_state("networkidle", timeout=5000)
                    except:
                        pass 
                    
                    # ID 추출
                    product_id = ""
                    if "products/" in url:
                        product_id = url.split("products/")[-1].split("/")[0].split("?")[0]
                    elif "goods/" in url:
                        product_id = url.split("goods/")[-1].split("/")[0].split("?")[0]
                    
                    if not product_id or len(product_id) < 3:
                        product_id = hashlib.md5(url.encode()).hexdigest()[:8]

                    timestamp = datetime.now().strftime('%Y%m%d')
                    filename = f"uniqlo_{product_id}_{timestamp}.html"
                    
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
        print(">>> 모든 작업 완료.")

if __name__ == "__main__":
    asyncio.run(run())