import os
import cv2
import psycopg2
import requests
import numpy as np
from ultralytics import YOLO
from rembg import remove
from PIL import Image
import io

# 설정
BASE_PATH = "C:/project"
MODEL_PATH = os.path.join(BASE_PATH, "project_classification/models/best.pt")
OUTPUT_DIR = os.path.join(BASE_PATH, "datalake/processed_images")
DB_CONFIG = {
    "host": "localhost",
    "database": "fashion_db",
    "user": "postgres_user",
    "password": "your_password",
    "port": "5432"
}

os.makedirs(OUTPUT_DIR, exist_ok=True)

def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)

def download_image_from_url(url):
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            arr = np.frombuffer(resp.content, np.uint8)
            return cv2.imdecode(arr, cv2.IMREAD_COLOR)
    except Exception as e:
        print(f"Download failed: {url} - {e}")
    return None

def process_images_from_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 처리할 이미지 조회 (아직 로컬 경로가 없는 것들)
    # original_image_url은 Spark에서 들어옴
    cursor.execute("SELECT id, original_image_url, model_code FROM fashion_products WHERE local_image_path IS NULL AND original_image_url IS NOT NULL LIMIT 50")
    rows = cursor.fetchall()
    
    if not rows:
        print("No images to process.")
        return

    model = YOLO(MODEL_PATH)

    for row in rows:
        prod_id, url, model_code = row
        print(f"Processing {model_code}...")
        
        img = download_image_from_url(url)
        if img is None:
            continue
            
        # YOLO Processing
        results = model.predict(source=img, conf=0.5, save=False, verbose=False)
        
        saved_path = None
        
        for r in results:
            for i, box in enumerate(r.boxes):
                # 가장 높은 정확도의 객체 하나만 처리한다고 가정 (또는 로직에 따라 다름)
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cropped = r.orig_img[y1:y2, x1:x2]
                
                # Rembg
                cropped_rgb = cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB)
                out_rgba = remove(cropped_rgb)
                out_bgr = cv2.cvtColor(out_rgba, cv2.COLOR_RGBA2BGRA)
                
                # Save
                filename = f"{model_code}_{i}_nobg.png"
                full_path = os.path.join(OUTPUT_DIR, filename)
                cv2.imwrite(full_path, out_bgr)
                
                saved_path = full_path
                break # 하나만 처리
            
            if saved_path:
                break
        
        if saved_path:
            # DB Update
            update_sql = "UPDATE fashion_products SET local_image_path = %s WHERE id = %s"
            cursor.execute(update_sql, (saved_path, prod_id))
            conn.commit()
            print(f"Updated {model_code} -> {saved_path}")

    conn.close()

if __name__ == "__main__":
    process_images_from_db()
