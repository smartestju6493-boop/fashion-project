from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
# 기존에 만든 vlm_ollama.py의 로직을 함수로 가져옵니다.

default_args = {
    'owner': 'gemini',
    'start_date': datetime(2026, 1, 27),
    'retries': 1,
    'retry_delay': timedelta(minutes=5)
}

def vision_processing_logic():
    """
    YOLO 탐지 -> Llava 분석(영문) -> 한글 매핑 전처리 로직 실행
    """
    # 앞서 작성한 영문-한글 매핑 사전을 여기에 포함시킵니다.
    CATEGORY_MAP = {
        'material': {'Cotton': '면', 'Denim': '데님', 'Knit': '니트'},
        'fit': {'Oversized': '오버핏', 'Slim': '슬림핏'}
    }
    
    # ... (기존 vlm_ollama.py의 로직 수행) ...
    print("YOLO 및 Llava 파이프라인 실행 완료 및 한글 전처리 완료")

with DAG(
    dag_id='dupe_fashion_pipeline',
    default_args=default_args,
    schedule_interval='@daily',  # 매일 신상을 수집하고 분석
    catchup=False
) as dag:

    crawl_task = PythonOperator(
        task_id='crawl_spa_brand',
        python_callable=lambda: print("크롤링 시작...")
    )

    vision_task = PythonOperator(
        task_id='process_vision_data',
        python_callable=vision_processing_logic
    )

    db_load_task = PythonOperator(
        task_id='load_to_db',
        python_callable=lambda: print("DB 적재 완료")
    )

    crawl_task >> vision_task >> db_load_task