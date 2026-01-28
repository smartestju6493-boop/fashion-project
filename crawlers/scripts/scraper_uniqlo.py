import asyncio
import pandas as pd
import aiohttp
from playwright.async_api import async_playwright

# 스크립트로 직접 실행 시 상대 경로 임포트 문제 해결을 위한 처리
if __name__ == "__main__" and __package__ is None:
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from scripts.base_utils import sanitize_filename, download_image, get_unique_filename
    from scripts.hdfs_utils import save_html_to_hdfs
else:
    from .base_utils import sanitize_filename, download_image, get_unique_filename
    from .hdfs_utils import save_html_to_hdfs

async def run_uniqlo():
    URL = "https://www.uniqlo.com/kr/ko/women/outerwear"
    CONCURRENCY_LIMIT = 5

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(URL)

        # 무한 스크롤 및 URL 수집 (기존 로직 유지)
        # 실제로는 더 많은 스크롤이 필요할 수 있음
        links = await page.locator("a.product-tile__link").all()
        urls = list(set([await link.get_attribute("href") for link in links]))
        await page.close()

        print(f"Found {len(urls)} products. Starting HDFS ingestion...")
        
        sem = asyncio.Semaphore(CONCURRENCY_LIMIT)

        # 세션은 이미지 다운로드용이었으므로 필요 없을 수 있으나, 혹시 모를 확장을 위해 유지하거나 제거
        # 여기서는 HTML만 저장하므로 aiohttp session 불필요
        
        async def process_product(url):
            async with sem:
                p_page = await context.new_page()
                try:
                    full_url = f"https://www.uniqlo.com{url}" if not url.startswith("http") else url
                    await p_page.goto(full_url)
                    
                    # HTML 컨텐츠 가져오기
                    html_content = await p_page.content()
                    
                    # Product ID 추출 (URL에서)
                    # 예: .../product/12345 -> 12345
                    # URL 구조에 따라 다를 수 있음. 단순하게 마지막 세그먼트 사용
                    product_id = url.split('/')[-1].split('?')[0]
                    if not product_id:
                        product_id = "unknown_" + sanitize_filename(url)
                    
                    # HDFS 저장
                    save_html_to_hdfs(html_content, "uniqlo", product_id)
                    
                except Exception as e:
                    print(f"❌ Error processing {url}: {e}")
                finally:
                    await p_page.close()

        await asyncio.gather(*[process_product(u) for u in urls])
        await browser.close()
