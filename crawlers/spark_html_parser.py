import sys
from pyspark.sql import SparkSession
from pyspark.sql.functions import current_timestamp, lit
from pyspark.sql.types import StructType, StructField, StringType, IntegerType
from bs4 import BeautifulSoup
import re
import os


DB_URL = "jdbc:postgresql://localhost:5432/fashion_db"
DB_PROPERTIES = {
    "user": "admin",
    "password": "password",
    "driver": "org.postgresql.Driver"
}

#  브랜드별 파싱 로직
def parse_uniqlo(soup, filename):
    meta_title = soup.select_one('meta[property="og:title"]')
    if meta_title:
        name = meta_title['content'].replace(" | UNIQLO KR", "").replace("- 유니클로", "").strip()
    else:
        name = soup.title.text.strip() if soup.title else filename

    try: model_code = filename.split('uniqlo_')[1].split('_')[0]
    except: model_code = "UNKNOWN"

    price = 0
    price_tag = soup.select_one('p.fr-ec-price-text') or soup.select_one('.price-currency')
    if price_tag:
        price = int(re.sub(r'[^\d]', '', price_tag.text))

    desc_tag = soup.select_one('meta[property="og:description"]')
    description = desc_tag['content'] if desc_tag else ""
    
    return name, model_code, price, description

def parse_8seconds(soup, filename):
    name = "Unknown"
    
    # 상품명
    title_tag = soup.select_one('#goodDtlTitle') or soup.select_one('h3.goods_title')
    if title_tag:
        name = title_tag.text.strip()
    else:
        meta_title = soup.select_one('meta[property="og:title"]')
        if meta_title:
            name = meta_title['content'].replace(" | SSF Shop", "").strip()

    try: model_code = filename.split('8seconds_')[1].split('_')[0]
    except: model_code = "UNKNOWN"

    # 2. 가격 (사용자 제보 HTML 구조 반영)
    price = 0
    
    sale_price_tag = soup.select_one('.price-info .gods-price .sale .price')
    
    if not sale_price_tag:
        sale_price_tag = soup.select_one('.price-info .gods-price .price')
    
    if not sale_price_tag:
        sale_price_tag = soup.select_one('#goods_price')

    if sale_price_tag:
        clean_text = re.sub(r'[^\d]', '', sale_price_tag.get_text())
        if clean_text:
            price = int(clean_text)
    if price == 0:
         price_meta = soup.select_one('meta[property="product:price:amount"]')
         if price_meta:
             try: price = int(float(price_meta['content']))
             except: pass

    # 3. 설명
    desc_tag = soup.select_one('.gods-about .about-desc')
    description = desc_tag.text.strip() if desc_tag else ""
    if not description:
        meta_desc = soup.select_one('meta[property="og:description"]')
        description = meta_desc['content'] if meta_desc else ""

    return name, model_code, price, description

def parse_zara(soup, filename):
    name_tag = soup.select_one('h1.product-detail-info__header-name')
    if name_tag:
        name = name_tag.text.strip()
    else:
        meta_title = soup.select_one('meta[property="og:title"]')
        name = meta_title['content'].replace(" - ZARA 대한민국", "").strip() if meta_title else "Unknown"

    try: model_code = filename.split('zara_')[1].split('_')[0]
    except: model_code = "UNKNOWN"

    price = 0
    price_tag = soup.select_one('.price-current__amount .money-amount__main')
    if not price_tag:
        price_meta = soup.select_one('meta[property="product:price:amount"]')
        if price_meta:
            try: price = int(float(price_meta['content']))
            except: pass
    if price == 0 and price_tag:
        price = int(re.sub(r'[^\d]', '', price_tag.text))

    desc_tag = soup.select_one('.product-detail-description .expandable-text__inner-content')
    description = desc_tag.text.strip() if desc_tag else ""

    return name, model_code, price, description

def parse_topten(soup, filename):
    #상품명 추출
    name_tag = soup.select_one('h1')
    if name_tag:
        name = name_tag.text.strip()
    else:
        meta_title = soup.select_one('meta[property="og:title"]')
        name = meta_title['content'].replace("| 탑텐 공식몰", "").replace("TOPTEN10", "").strip() if meta_title else "Unknown"

    try: model_code = filename.split('topten_')[1].split('_')[0]
    except: model_code = "UNKNOWN"

    # 2. 가격 추출 
    price = 0
    
    price_section = soup.select_one('.goods-price') or soup.select_one('.price-area') or soup.select_one('.price-view')
    
    if price_section:
        full_text = price_section.get_text()
        candidates = re.findall(r'[\d,]+', full_text)
        valid_prices = [int(c.replace(',', '')) for c in candidates if c.replace(',', '').isdigit() and int(c.replace(',', '')) > 100]
        if valid_prices:
            price = min(valid_prices) # 할인가(낮은 가격) 선택

    if price == 0:
        won_nodes = soup.find_all(string="원")
        
        for won in won_nodes:
            parent = won.parent
            for _ in range(3):
                if parent:
                    text = parent.get_text()
                    candidates = re.findall(r'[\d,]+', text)
                    for c in candidates:
                        clean_num = int(c.replace(',', ''))
                        if clean_num > 100: # 100원 이상이면 가격으로 인정
                            price = clean_num
                            break
                if price > 0: break
                parent = parent.parent
            if price > 0: break

    if price == 0:
        price_meta = soup.select_one('meta[property="product:price:amount"]')
        if price_meta:
            try: price = int(float(price_meta['content']))
            except: pass

    desc_tag = soup.select_one('meta[property="og:description"]')
    description = desc_tag['content'] if desc_tag else ""

    return name, model_code, price, description

BRAND_STRATEGIES = {
    "uniqlo": parse_uniqlo,
    "8seconds": parse_8seconds,
    "zara": parse_zara,
    "topten": parse_topten
}

# 공통 로직
def parse_html_wrapper(html_content, file_path, brand_name):
    if not html_content: return (None, None, 0, None, None)
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        filename = os.path.basename(file_path)
        
        func = BRAND_STRATEGIES.get(brand_name)
        if func:
            name, model_code, price, description = func(soup, filename)
        else:
            return ("UnknownBrand", "ERR", 0, "", "")
            
        img_tag = soup.select_one('meta[property="og:image"]')
        image_url = img_tag['content'] if img_tag else ""

        return (name, model_code, price, image_url, description)
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        return ("ParseError", "ERROR", 0, "", "")

def run_spark_job():
    spark = SparkSession.builder \
        .appName("UnifiedFashionParser") \
        .config("spark.jars.packages", "org.postgresql:postgresql:42.6.0") \
        .config("spark.hadoop.dfs.client.use.datanode.hostname", "true") \
        .getOrCreate()
    
    print(">>> Spark Session Created!")
    target_brand = sys.argv[1] if len(sys.argv) > 1 else "all"

    for brand_name in BRAND_STRATEGIES.keys():
        if target_brand != "all" and brand_name != target_brand:
            continue

        print(f"\n>>> 🚀 Processing Brand: {brand_name.upper()} ...")
        hdfs_path = f"hdfs://localhost:9000/datalake/raw/{brand_name}/*.html"
        
        try:
            html_rdd = spark.sparkContext.wholeTextFiles(hdfs_path)
            if html_rdd.isEmpty():
                print(f"   ⚠️  Skipping {brand_name}: No data found.")
                continue

            parsed_rdd = html_rdd.map(lambda x: parse_html_wrapper(x[1], x[0], brand_name))

            schema = StructType([
                StructField("name", StringType(), True),
                StructField("model_code", StringType(), True),
                StructField("price", IntegerType(), True),
                StructField("original_image_url", StringType(), True),
                StructField("description", StringType(), True)
            ])
            df = spark.createDataFrame(parsed_rdd, schema)
            
            df = df.withColumn("brand", lit(brand_name)) \
                   .withColumn("created_at", current_timestamp())

            df.write.jdbc(url=DB_URL, table="fashion_products", mode="append", properties=DB_PROPERTIES)
            print(f"   ✅ Saved {brand_name} data to PostgreSQL")
            
        except Exception as e:
            print(f"   ❌ Failed processing {brand_name}: {e}")

    spark.stop()

if __name__ == "__main__":
    run_spark_job()