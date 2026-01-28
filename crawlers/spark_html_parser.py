from pyspark.sql import SparkSession
from pyspark.sql.functions import udf, input_file_name, current_timestamp, lit
from pyspark.sql.types import StructType, StructField, StringType, IntegerType
from bs4 import BeautifulSoup
import os

# PostgreSQL Configuration
DB_URL = "jdbc:postgresql://localhost:5432/fashion_db"
DB_PROPERTIES = {
    "user": "postgres_user",
    "password": "your_password",
    "driver": "org.postgresql.Driver"
}

def parse_html(html_content, file_path):
    """
    BeautifulSoup을 사용하여 HTML에서 필요한 정보 추출
    반환: (name, model_code, price, image_url, description)
    """
    if not html_content:
        return (None, None, None, None, None)

    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # --- [추출 로직 구현] ---
        # 실제 사이트 구조에 맞춰 수정 필요 (CSS Selector 등)
        
        # 예시: Uniqlo
        name = soup.select_one('h1.product-name').text.strip() if soup.select_one('h1.product-name') else "Unknown"
        model_code = soup.select_one('span.product-code').text.strip() if soup.select_one('span.product-code') else os.path.basename(file_path).split('.')[0]
        
        price_tag = soup.select_one('span.price')
        price = int(re.sub(r'[^\d]', '', price_tag.text)) if price_tag else 0
        
        # 이미지 URL (OpenGraph 태그 등 활용)
        image_url = soup.select_one('meta[property="og:image"]')['content'] if soup.select_one('meta[property="og:image"]') else None
        
        description = soup.select_one('div.description').text.strip() if soup.select_one('div.description') else ""

        return (name, model_code, price, image_url, description)
    except Exception as e:
        return (f"Error: {e}", None, 0, None, None)

def run_spark_job():
    # Spark 세션 생성 (Postgres Driver 포함 설정 필요)
    spark = SparkSession.builder \
        .appName("FashionHTMLParser") \
        .config("spark.jars.packages", "org.postgresql:postgresql:42.2.18") \
        .getOrCreate()

    # HDFS에서 HTML 파일 읽기 (wholeTextFiles 사용)
    # 경로: /datalake/raw/{brand}/*/*.html
    hdfs_input_path = "hdfs://localhost:9000/datalake/raw/uniqlo/*/*.html" # 일단 Uniqlo만 대상
    
    # RDD 생성: (filename, content)
    html_rdd = spark.sparkContext.wholeTextFiles(hdfs_input_path)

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
    
    # Brand 컬럼 추가 (경로 기반 또는 하드코딩)
    df = df.withColumn("brand", lit("uniqlo"))
    df = df.withColumn("created_at", current_timestamp())

    # PostgreSQL 저장 (Append 모드)
    # 실제로는 Upsert가 필요할 수 있으나 Spark JDBC는 기본적으로 Append/Overwrite 지원
    # 중복 방지를 위해선 staging 테이블에 넣고 SQL로 Merge 하거나, foreachPartition으로 psycopg2 사용 권장
    
    # 여기서는 간단히 JDBC append 사용
    df.write.jdbc(url=DB_URL, table="fashion_products", mode="append", properties=DB_PROPERTIES)

    print("✅ Spark Job Completed: Data saved to PostgreSQL")
    spark.stop()

if __name__ == "__main__":
    import re
    run_spark_job()
