import asyncio
import pandas as pd
import aiohttp
from playwright.async_api import async_playwright
from .base_utils import sanitize_filename, download_image, get_unique_filename

from .base_utils import save_to_postgres, sanitize_filename

async def run_zara():
    IMAGES_DIR = "zara_images"
    URL = "https://www.zara.com/kr/ko/woman-outerwear-l1184.html?v1=2419032"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True) 
        context = await browser.new_context(user_agent="...") 
        page = await context.new_page()
        

        products_data = []
        async with aiohttp.ClientSession() as session:
            for url in urls:
                data = await fetch_zara_details(page, url) 
                
                # 공통 함수 사용
                if data["image_url"] != "N/A":
                    filename = get_unique_filename(IMAGES_DIR, f"{sanitize_filename(data['model_name'])}.jpg")
                    data["local_image_path"] = await download_image(session, data["image_url"], IMAGES_DIR, filename)
                
                products_data.append(data)

        pd.DataFrame(products_data).to_csv("zara_products.csv", index=False, encoding="utf-8-sig")
        await browser.close()

# 가격 정보 숫자화 (PostgreSQL INT 타입을 위해)
    clean_price = 0
    if price != "N/A":
        clean_price = int(price.replace(',', ''))

    product_info = {
        "brand": "zara",
        "model_code": model_code,
        "name": name,
        "price": clean_price,
        "description": description,
        "local_image_path": local_path
    }
    
    save_to_postgres(product_info)