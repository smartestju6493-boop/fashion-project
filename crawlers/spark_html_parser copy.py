from pyspark.sql import SparkSession
from pyspark.sql.functions import udf, input_file_name, current_timestamp, lit
from pyspark.sql.types import StructType, StructField, StringType, IntegerType
from bs4 import BeautifulSoup
import re
import os

# ==========================================
# [설정] DB 연결 정보
# ==========================================
DB_URL = "jdbc:postgresql://localhost:5432/fashion_db"
DB_PROPERTIES = {
    "user": "admin",
    "password": "password",
    "driver": "org.postgresql.Driver"
}

def parse_html(html_content, file_path):
    """
    HTML에서 상품 정보 추출 (Uniqlo 맞춤형)
    """
    if not html_content:
        return (None, None, 0, None, None)

    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        filename = os.path.basename(file_path)

        # 1. 상품명 (메타 태그 우선 사용 -> 실패시 파일명)
        # og:title이 가장 깔끔하게 "상품명 - 유니클로" 형태로 들어있음
        meta_title = soup.select_one('meta[property="og:title"]')
        if meta_title and meta_title.get('content'):
            name = meta_title['content'].replace(" | UNIQLO KR", "").replace("- 유니클로", "").strip()
        else:
            # 메타 태그 없으면 타이틀 태그 시도
            if soup.title:
                name = soup.title.text.replace("- 유니클로", "").strip()
            else:
                name = filename.split('_')[1] # 최후의 수단: 파일명

        # 2. 모델 코드 (파일명에서 추출하는 게 가장 정확함)
        # 예: uniqlo_E483810-000_20260129.html -> E483810-000
        try:
            # 'uniqlo_' 뒤에서부터 '_' 앞까지
            model_code = filename.split('uniqlo_')[1].split('_')[0]
        except:
            model_code = "UNKNOWN"
        
        # 3. 가격 (분석된 클래스 사용: fr-ec-price-text)
        price = 0
        price_tag = soup.select_one('p.fr-ec-price-text')
        
        # 만약 p태그가 없으면 div나 span에서도 찾기 (보조)
        if not price_tag:
            price_tag = soup.select_one('.price-currency')
            
        if price_tag:
            # "59,900원" -> 숫자만 추출
            price_text = price_tag.text
            price = int(re.sub(r'[^\d]', '', price_text))
        
        # 4. 이미지 URL (og:image 사용)
        img_tag = soup.select_one('meta[property="og:image"]')
        image_url = img_tag['content'] if img_tag else ""
        
        # 5. 설명 (og:description 사용)
        desc_tag = soup.select_one('meta[property="og:description"]')
        description = desc_tag['content'] if desc_tag else ""

        return (name, model_code, price, image_url, description)

    except Exception as e:
        # 에러 나도 멈추지 않고 로깅만 함
        print(f"Error parsing {file_path}: {e}")
        return ("ParseError", "ERROR", 0, "", "")

def run_spark_job():
    # Spark 세션 생성 (호스트네임 설정 포함)
    spark = SparkSession.builder \
        .appName("FashionHTMLParser") \
        .config("spark.jars.packages", "org.postgresql:postgresql:42.6.0") \
        .config("spark.hadoop.dfs.client.use.datanode.hostname", "true") \
        .getOrCreate()

    print(">>> Spark Session Created!")

    # HDFS에서 HTML 파일 읽기
    hdfs_input_path = "hdfs://localhost:9000/datalake/raw/uniqlo/*.html"
    print(f">>> Reading from: {hdfs_input_path}")
    
    html_rdd = spark.sparkContext.wholeTextFiles(hdfs_input_path)

    if html_rdd.isEmpty():
        print("❌ HDFS에 데이터가 없습니다.")
        spark.stop()
        return

    # 파싱 수행
    parsed_rdd = html_rdd.map(lambda x: parse_html(x[1], x[0]))

    # DataFrame 변환
    schema = StructType([
        StructField("name", StringType(), True),
        StructField("model_code", StringType(), True),
        StructField("price", IntegerType(), True),
        StructField("original_image_url", StringType(), True),
        StructField("description", StringType(), True)
    ])
    
    df = spark.createDataFrame(parsed_rdd, schema)
    
    # 메타 데이터 추가
    df = df.withColumn("brand", lit("uniqlo")) \
           .withColumn("created_at", current_timestamp())

    print(">>> Extracted Data Preview:")
    df.select("name", "model_code", "price").show(5, truncate=False)

    # PostgreSQL 저장
    print(">>> Saving to PostgreSQL...")
    try:
        df.write.jdbc(url=DB_URL, table="fashion_products", mode="append", properties=DB_PROPERTIES)
        print("✅ Spark Job Completed: Data saved to PostgreSQL")
    except Exception as e:
        print(f"❌ DB Save Failed: {e}")

    spark.stop()

if __name__ == "__main__":
    run_spark_job()