"""
import os
import cv2
import json
from ultralytics import YOLO

# 1. 경로 설정 (로컬 환경에 맞게)
MODEL_PATH = 'models/best.pt'      # 👈 models 폴더 안에 best.pt가 있어야 함
INPUT_DIR = 'inputs'             # 👈 inputs 폴더 안에 분석할 사진이 있어야 함
OUTPUT_CROP_DIR = 'outputs/crops'
os.makedirs(OUTPUT_CROP_DIR, exist_ok=True)
os.makedirs(INPUT_DIR, exist_ok=True)

print("🚀 파이프라인 시작 중...")

# 2. 모델 로드 체크
if not os.path.exists(MODEL_PATH):
    print(f"❌ 에러: 모델 파일을 찾을 수 없습니다: {MODEL_PATH}")
    exit()

model = YOLO(MODEL_PATH)
print("✅ YOLO 모델 로드 완료!")

# 3. 입력 이미지 확인
test_images = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
if not test_images:
    print(f"❌ 에러: '{INPUT_DIR}' 폴더에 분석할 이미지 파일이 없습니다. 사진을 넣어주세요!")
    exit()

print(f"📸 분석할 이미지 발견: {test_images}")

# 4. 추론 로직 (VLM 부분은 일단 주석 처리하고 검출만 확인)
for img_name in test_images:
    img_path = os.path.join(INPUT_DIR, img_name)
    print(f"🔍 {img_name} 분석 중...")
    
    results = model.predict(source=img_path, conf=0.5)
    
    for r in results:
        if len(r.boxes) == 0:
            print(f"⚠️ {img_name}: 옷을 찾지 못했습니다.")
            continue
            
        for i, box in enumerate(r.boxes):
            cls_id = int(box.cls[0])
            label = model.names[cls_id]
            print(f"   ✨ 검출 성공: {label} (신뢰도: {box.conf[0]:.2f})")
            
            # 크롭 및 저장 테스트
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            crop = r.orig_img[y1:y2, x1:x2]
            crop_path = os.path.join(OUTPUT_CROP_DIR, f"crop_{i}_{img_name}")
            cv2.imwrite(crop_path, crop)
            print(f"   💾 크롭 이미지 저장됨: {crop_path}")

print("\n🏁 모든 작업이 완료되었습니다!")
"""