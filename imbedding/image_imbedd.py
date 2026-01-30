import os
import cv2
import json
import numpy as np
from ultralytics import YOLO
from rembg import remove
from fashion_clip.fashion_clip import FashionCLIP
from PIL import Image

# --- [설정] ---
BASE_PATH = "C:/workspaces/연습3"
MODEL_PATH = os.path.join(BASE_PATH, "models/best.pt")
INPUT_DIR = os.path.join(BASE_PATH, "inputs")
OUTPUT_NO_BG_DIR = os.path.join(BASE_PATH, "outputs/no_background_images")
RESULT_JSON_PATH = os.path.join(BASE_PATH, "outputs/final_data_with_vectors.json")

# 출력 폴더 생성
os.makedirs(OUTPUT_NO_BG_DIR, exist_ok=True)

class FashionPipeline:
    def __init__(self):
        # 1. YOLO 모델 로드
        print("⏳ Loading YOLO model...")
        self.yolo_model = YOLO(MODEL_PATH)
        
        # 2. FashionCLIP 모델 로드 (처음 실행 시 모델 다운로드로 시간 소요됨)
        print("⏳ Loading FashionCLIP model...")
        self.fclip = FashionCLIP('fashion-clip')
        print("✅ All models loaded!")

    def extract_vector(self, image_path):
        """이미지 경로를 받아 FashionCLIP 벡터(List)를 반환"""
        # FashionCLIP은 파일 경로 리스트를 입력으로 받습니다.
        embeddings = self.fclip.encode_images([image_path], batch_size=1)
        # numpy array를 리스트로 변환 (JSON 저장을 위해)
        return embeddings[0].tolist()

    def process_image(self, image_path):
        filename = os.path.basename(image_path)
        img = cv2.imread(image_path)
        
        if img is None:
            return []

        # YOLO 탐지
        results = self.yolo_model.predict(source=img, conf=0.5, save=False, verbose=False)
        processed_data = []

        for r in results:
            for i, box in enumerate(r.boxes):
                label = self.yolo_model.names[int(box.cls[0])]
                
                # 1. 좌표 추출 및 크롭
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                crop_bgr = r.orig_img[y1:y2, x1:x2]
                
                # 2. 배경 제거 (Rembg)
                crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
                crop_rgba = remove(crop_rgb) # 배경 제거된 RGBA
                
                # 저장 (FashionCLIP이 읽을 수 있게 파일로 저장)
                save_name = f"{os.path.splitext(filename)[0]}_{label}_{i}.png"
                save_path = os.path.join(OUTPUT_NO_BG_DIR, save_name)
                
                # OpenCV 저장을 위해 RGBA -> BGRA 변환
                crop_bgra = cv2.cvtColor(crop_rgba, cv2.COLOR_RGBA2BGRA)
                cv2.imwrite(save_path, crop_bgra)
                
                # 3. FashionCLIP 벡터 추출 👈 핵심!
                # 배경 제거된 이미지를 그대로 FashionCLIP에 넣습니다.
                print(f"   🧬 Vectorizing: {save_name}...")
                vector = self.extract_vector(save_path)
                
                # 4. 데이터 구조화
                item_data = {
                    "origin_file": filename,
                    "processed_file": save_path,
                    "category": label,
                    "embedding": vector, # 512차원 숫자 배열
                    # 나중에 여기에 VLM 결과도 추가하면 됩니다.
                    # "vlm_metadata": call_ollama(...) 
                }
                processed_data.append(item_data)
                
        return processed_data

# --- [Airflow Task용 실행 함수] ---
def run_fashion_pipeline():
    pipeline = FashionPipeline()
    
    image_files = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(('.jpg', '.png'))]
    all_results = []

    print(f"🚀 Processing {len(image_files)} images...")
    
    for img_file in image_files:
        path = os.path.join(INPUT_DIR, img_file)
        results = pipeline.process_image(path)
        all_results.extend(results)

    # JSON 저장
    with open(RESULT_JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False) # 벡터가 있어서 파일이 꽤 큽니다
        
    print(f"🏁 완료! 데이터 저장됨: {RESULT_JSON_PATH}")

if __name__ == "__main__":
    run_fashion_pipeline()