import os
import asyncio
import aiohttp
import aiofiles
from PIL import Image
from io import BytesIO
from rembg import remove
from ultralytics import YOLO
import psycopg2
from tqdm import tqdm

# ==========================================
# [설정] DB 정보 & 저장 경로
# ==========================================
DB_CONFIG = {
    "dbname": "fashion_db",
    "user": "admin",
    "password": "password",
    "host": "localhost",
    "port": "5432"
}

# 이미지가 저장될 메인 폴더
BASE_SAVE_DIR = "./datas"
os.makedirs(BASE_SAVE_DIR, exist_ok=True)

async def download_image(session, url):
    """비동기 이미지 다운로드"""
    try:
        async with session.get(url, timeout=10) as response:
            if response.status == 200:
                return await response.read()
    except:
        return None

def process_image(image_data, model, save_path):
    """
    1. 배경 제거 (Rembg)
    2. 옷/사람 탐지 및 크롭 (YOLOv8)
    3. 저장
    """
    try:
        # 1. 바이트 -> PIL 이미지 변환
        original_img = Image.open(BytesIO(image_data)).convert("RGB")
        
        # 2. 배경 제거
        no_bg_img = remove(original_img)
        
        # 3. YOLO 모델로 객체 탐지 (사람 person, 옷 등)
        # YOLOv8n 모델 사용 (자동 다운로드됨)
        results = model(no_bg_img, verbose=False)
        
        # 탐지된 것이 있으면 가장 큰 객체 위주로 크롭
        # (없으면 배경 제거된 원본 사용)
        final_img = no_bg_img
        
        for result in results:
            boxes = result.boxes
            if len(boxes) > 0:
                # 가장 신뢰도 높은 박스 하나만 선택
                box = boxes[0] 
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                final_img = no_bg_img.crop((x1, y1, x2, y2))
                break # 하나만 처리

        # 4. 저장 (PNG로 저장해야 투명 배경 유지됨)
        final_img.save(save_path, "PNG")
        return True
        
    except Exception as e:
        print(f"Processing Error: {e}")
        return False

async def main():
    # 1. DB 연결 및 데이터 가져오기
    print(">>> [DB] 이미지 URL 가져오는 중...")
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    # 아직 처리 안 된(또는 전체) 유니클로 데이터 조회
    # 실제로는 'processed' 컬럼 등을 만들어 관리하는 것이 좋음
    cur.execute("SELECT name, model_code, original_image_url FROM fashion_products WHERE brand='uniqlo'")
    rows = cur.fetchall()
    
    print(f">>> 총 {len(rows)}개의 이미지를 처리합니다.")
    
    # YOLO 모델 로드 (처음 실행 시 자동 다운로드)
    print(">>> [AI] YOLO 모델 로딩 중...")
    model = YOLO("yolov8n.pt") 
    
    # 2. 비동기 다운로드 및 처리 루프
    async with aiohttp.ClientSession() as session:
        for name, code, url in tqdm(rows):
            if not url or "http" not in url:
                continue
                
            # 저장 경로 생성 (datas/uniqlo_images/모델코드.png)
            save_folder = os.path.join(BASE_SAVE_DIR, "uniqlo_images")
            os.makedirs(save_folder, exist_ok=True)
            
            filename = f"{code}.png"
            save_path = os.path.join(save_folder, filename)
            
            # 이미 존재하면 스킵 (중복 방지)
            if os.path.exists(save_path):
                continue
            
            # (1) 다운로드
            img_data = await download_image(session, url)
            
            if img_data:
                # (2) 가공 (배경제거 + 크롭)
                # YOLO는 비동기가 아니므로 동기 방식으로 호출
                process_image(img_data, model, save_path)

    print("✅ 모든 이미지 처리 완료!")
    cur.close()
    conn.close()

if __name__ == "__main__":
    asyncio.run(main())
