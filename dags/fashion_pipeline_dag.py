from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from datetime import datetime, timedelta
import asyncio
import sys
import os

# 프로젝트 루트 경로를 시스템 경로에 추가
# [수정 전]
# PROJECT_PATH = '/home/lee/fashion-project'

# [수정 후] Docker 컨테이너 내부 경로로 변경
PROJECT_PATH = '/opt/airflow' 

if PROJECT_PATH not in sys.path:
    sys.path.append(PROJECT_PATH)
    sys.path.append(PROJECT_PATH)

# 크롤러 모듈 임포트
try:
    from crawlers.scripts import scraper_8seconds
    from crawlers.scripts import scraper_uniqlo
    from crawlers.scripts import scraper_zara
    from crawlers.scripts import scraper_topten
except ImportError as e:
    print(f"❌ 모듈 임포트 실패: {e}")
    print(f"현재 sys.path: {sys.path}")

# 비동기 실행 래퍼 함수
def execute_crawler(crawler_module):
    """
    각 크롤러 모듈의 run() 함수를 비동기로 실행합니다.
    """
    print(f"🚀 Starting Crawler: {crawler_module.__name__}")
    asyncio.run(crawler_module.run())

default_args = {
    'owner': 'fashion_engineer',
    'depends_on_past': False,
    'start_date': datetime(2026, 1, 28),
    'email_on_failure': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    'daily_fashion_pipeline_v1',
    default_args=default_args,
    description='패션 데이터 수집(Crawler) -> HDFS -> DB 적재(Spark) 파이프라인',
    schedule_interval='0 2 * * *', # 매일 새벽 2시 실행
    catchup=False,
    tags=['fashion', 'etl', 'spark'],
) as dag:

    # 크롤링 작업 (병렬 실행)
    
    # 8Seconds
    task_8seconds = PythonOperator(
        task_id='crawl_8seconds',
        python_callable=execute_crawler,
        op_args=[scraper_8seconds] # 모듈 자체를 넘김
    )

    # Topten
    task_topten = PythonOperator(
        task_id='crawl_topten',
        python_callable=execute_crawler,
        op_args=[scraper_topten]
    )

    # Uniqlo
    task_uniqlo = PythonOperator(
        task_id='crawl_uniqlo',
        python_callable=execute_crawler,
        op_args=[scraper_uniqlo]
    )

    # Zara
    task_zara = PythonOperator(
        task_id='crawl_zara',
        python_callable=execute_crawler,
        op_args=[scraper_zara]
    )

    # ---------------------------------------------------------
    # 2. Spark 파싱 & DB 적재 작업 (후행 작업)
    # ---------------------------------------------------------
    # 크롤링이 다 끝나면 한 번에 돌리거나, 브랜드별로 쪼개서 돌릴 수 있습니다.
    # 여기서는 'all' 옵션으로 한 번에 처리합니다.
    
    task_spark_etl = BashOperator(
        task_id='spark_parse_and_load',
        bash_command=f'python {PROJECT_PATH}/crawlers/spark_parser.py all',
        env={'PYTHONPATH': PROJECT_PATH} # 파이썬 경로 명시
    )

    # ---------------------------------------------------------
    # 3. 의존성 설정 (Flow)
    # ---------------------------------------------------------
    # 모든 크롤링이 끝나야 -> Spark 작업이 시작됨 

    [task_8seconds, task_topten, task_uniqlo, task_zara] >> task_spark_etl