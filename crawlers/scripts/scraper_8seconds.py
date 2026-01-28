import asyncio
import os
import pandas as pd
import aiohttp
from playwright.async_api import async_playwright
from .base_utils import sanitize_filename, download_image, get_unique_filename

from .base_utils import save_to_postgres, sanitize_filename

async def run_8seconds():
    URL = "https://www.ssfshop.com/8seconds/Outerwear/list?dspCtgryNo=SFMA41A07&brandShopNo=BDMA07A01&brndShopId=8SBSS"
    OUTPUT_CSV = "8seconds_products.csv"
    IMAGES_DIR = "8seconds_images"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()
        
        print(f"Navigating to 8Seconds: {URL}")
        await page.goto(URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        all_products = []
        async with aiohttp.ClientSession() as session:
            for page_num in range(1, 4):
                if page_num > 1:
                    page_btn = page.locator(f"#page_{page_num}")
                    if await page_btn.count() > 0:
                        await page_btn.click()
                        await page.wait_for_timeout(3000)
                    else: break

                items = page.locator("li.god-item")
                for i in range(await items.count()):
                    item = items.nth(i)
                    try:
                        model_code = await item.get_attribute("view-godno")
                        name = (await item.locator(".name").first.text_content()).strip()
                        img_url = await item.locator(".god-img img").first.get_attribute("src")
                        
                        # 상세 페이지 이동 (설명 추출)
                        await item.locator("a").first.click()
                        await page.wait_for_selector(".gods-about", timeout=5000)
                        description = (await page.locator(".gods-about .about-desc").first.text_content()).strip()
                        await page.go_back()

                        # 공통 유틸리티 활용 이미지 다운로드
                        local_path = "N/A"
                        if img_url:
                            filename = get_unique_filename(IMAGES_DIR, f"{model_code}.jpg")
                            local_path = await download_image(session, img_url, IMAGES_DIR, filename)

                        all_products.append({
                            "model_code": model_code, "name": name, 
                            "description": description, "local_image_path": local_path
                        })
                    except Exception as e:
                        print(f"Error: {e}")
                        continue

        pd.DataFrame(all_products).to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
        await browser.close()

# 가격 정보 숫자화 (PostgreSQL INT 타입을 위해)
    clean_price = 0
    if price != "N/A":
        clean_price = int(price.replace(',', ''))

    product_info = {
        "brand": "8seconds",
        "model_code": model_code,
        "name": name,
        "price": clean_price,
        "description": description,
        "local_image_path": local_path
    }
    
    save_to_postgres(product_info)