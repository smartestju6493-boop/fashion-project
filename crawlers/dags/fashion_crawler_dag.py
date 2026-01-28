from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import asyncio
import sys
import os

# scripts 폴더를 인식하기 위한 경로 추가
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 리팩토링한 브랜드별
from scripts.scraper_8seconds import run_8seconds
from scripts.scraper_uniqlo import run_uniqlo
from scripts.scraper_zara import run_zara

# 래퍼 함수
def execute_async_task(brand_func):
    """비동기 루프를 생성하여 크롤러 함수를 실행합니다."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(brand_func())
    finally:
        loop.close()

default_args = {
    'owner': 'data_engineer_student',
    'depends_on_past': False,
    'start_date': datetime(2026, 1, 28),
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    'daily_fashion_crawling_v1',
    default_args=default_args,
    description='8세컨즈, 유니클로, 자라 데이터 수집',
    schedule_interval='0 2 * * *',
    catchup=False,
    tags=['fashion', 'crawler'],
) as dag:

    # 1. 8Seconds 작업
    task_8seconds = PythonOperator(
        task_id='crawl_8seconds',
        python_callable=execute_async_task,
        op_args=[run_8seconds]
    )

    # 2. Uniqlo 작업
    task_uniqlo = PythonOperator(
        task_id='crawl_uniqlo',
        python_callable=execute_async_task,
        op_args=[run_uniqlo]
    )

    # 3. Zara 작업
    task_zara = PythonOperator(
        task_id='crawl_zara',
        python_callable=execute_async_task,
        op_args=[run_zara]
    )

    [task_8seconds, task_uniqlo, task_zara]