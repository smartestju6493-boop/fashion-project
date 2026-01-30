import os
import cv2
import json
import base64
import requests
from ultralytics import YOLO

# --- [로컬 설정] ---
MODEL_PATH = 'models/best.pt'
INPUT_DIR = 'inputs'
OUTPUT_CROP_DIR = 'outputs/crops'
RESULT_JSON_PATH = 'outputs/results_ollama.json'
OLLAMA_API_URL = "http://localhost:11434/api/generate"

os.makedirs(OUTPUT_CROP_DIR, exist_ok=True)
model = YOLO(MODEL_PATH)

def encode_image_to_base64(image):
    _, buffer = cv2.imencode('.jpg', image)
    return base64.b64encode(buffer).decode('utf-8')

def call_ollama_llava(image, category):
    """로컬 Ollama의 Llava 모델에 분석 요청"""
    base64_img = encode_image_to_base64(image)
    
    prompt = f"""
    Analyze this fashion item image. The category is '{category}'.
    Provide the details strictly in JSON format with these keys:
    'material', 'fit', 'style', 'color'.
    Do not include any other text in the response.
    """

    payload = {
        "model": "llava",
        "prompt": prompt,
        "images": [base64_img],
        "stream": False,  # 결과를 한 번에 받기 위해 필수
        "format": "json"  # JSON 형식 응답 강제
    }

    try:
        response = requests.post(OLLAMA_API_URL, json=payload)
        # Ollama는 'response' 키에 결과 텍스트를 담아줍니다.
        result_text = response.json().get('response', '{}')
        return result_text
    except Exception as e:
        return f'{{"error": "{str(e)}"}}'

# --- [메인 실행 로직] ---
print("🚀 Ollama(Llava) 기반 로컬 파이프라인 시작...")
test_images = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(('.jpg', '.png'))]
final_results = []

for img_name in test_images:
    img_path = os.path.join(INPUT_DIR, img_name)
    results = model.predict(source=img_path, conf=0.5)
    
    for r in results:
        for i, box in enumerate(r.boxes):
            label = model.names[int(box.cls[0])]
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            crop = r.orig_img[y1:y2, x1:x2]
            
            print(f"🔍 {img_name} - {label} 분석 중 (로컬 Llava)...")
            vlm_out = call_ollama_llava(crop, label)
            
            final_results.append({
                "origin_file": img_name,
                "category": label,
                "vlm_data": json.loads(vlm_out)
            })

with open(RESULT_JSON_PATH, 'w', encoding='utf-8') as f:
    json.dump(final_results, f, ensure_ascii=False, indent=4)

print(f"\n🏁 분석 완료! 결과 파일: {RESULT_JSON_PATH}")