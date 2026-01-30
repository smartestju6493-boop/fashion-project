import os
import cv2
import json
import base64
import requests
from ultralytics import YOLO

# --- [설정 및 경로 정의] ---
# Airflow에서는 반드시 절대 경로를 사용해야 파일 누락을 방지할 수 있습니다.
BASE_PATH = "C:/workspaces/연습3" 
MODEL_PATH = os.path.join(BASE_PATH, "models/best.pt")
INPUT_DIR = os.path.join(BASE_PATH, "inputs")
OUTPUT_CROP_DIR = os.path.join(BASE_PATH, "outputs/crops")
RESULT_JSON_PATH = os.path.join(BASE_PATH, "outputs/final_results.json")
OLLAMA_API_URL = "http://localhost:11434/api/generate"

# --- [한국어 매핑 사전] ---
# 영문 키워드를 서비스용 표준 한국어로 변환합니다.
CATEGORY_MAP = {
    'material': {
        'Cotton': '면', 'Denim': '데님', 'Knit': '니트', 
        'Leather': '가죽', 'Wool': '울/모', 'Polyester': '폴리에스터'
    },
    'fit': {
        'Oversized': '오버핏', 'Slim': '슬림핏', 
        'Regular': '레귤러핏', 'Loose': '루즈핏'
    },
    'vibe': {
        'Minimal': '미니멀', 'Casual': '캐주얼', 
        'Street': '스트릿', 'Vintage': '빈티지'
    }
}

def encode_image(image):
    _, buffer = cv2.imencode('.jpg', image)
    return base64.b64encode(buffer).decode('utf-8')

def call_ollama(image, category):
    """로컬 Llava 모델에 영문 분석 요청"""
    base_64_img = encode_image(image)
    prompt = f"""
    Analyze this '{category}' image and return ONLY a JSON object.
    Required keys: 'material', 'fit', 'vibe'.
    Values should be one of the labels you know about clothing.
    """
    payload = {
        "model": "llava",
        "prompt": prompt,
        "images": [base_64_img],
        "stream": False,
        "format": "json"
    }
    try:
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=60)
        return json.loads(response.json().get('response', '{}'))
    except Exception as e:
        print(f"❌ VLM API Error: {e}")
        return {}

def process_vision_data():
    """Airflow Task에서 호출할 메인 함수"""
    os.makedirs(OUTPUT_CROP_DIR, exist_ok=True)
    
    # 1. 모델 로드
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"모델 파일을 찾을 수 없습니다: {MODEL_PATH}")
    model = YOLO(MODEL_PATH)
    
    # 2. 이미지 파일 리스트업
    test_images = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(('.jpg', '.png'))]
    if not test_images:
        print("💡 분석할 이미지가 없습니다.")
        return

    processed_data = []

    for img_name in test_images:
        img_path = os.path.join(INPUT_DIR, img_name)
        results = model.predict(source=img_path, conf=0.5)
        
        for r in results:
            for i, box in enumerate(r.boxes):
                label = model.names[int(box.cls[0])]
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                crop = r.orig_img[y1:y2, x1:x2]
                
                # 3. VLM 분석 (영어)
                print(f"🔍 Analyzing {img_name} - {label}...")
                vlm_eng = call_ollama(crop, label)
                
                # 4. 한국어 매핑 전처리
                korean_metadata = {
                    "origin_file": img_name,
                    "category": label,
                    "material": CATEGORY_MAP['material'].get(vlm_eng.get('material'), '기타'),
                    "fit": CATEGORY_MAP['fit'].get(vlm_eng.get('fit'), '일반핏'),
                    "style": CATEGORY_MAP['vibe'].get(vlm_eng.get('vibe'), '캐주얼')
                }
                processed_data.append(korean_metadata)

    # 5. 최종 결과 저장
    with open(RESULT_JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(processed_data, f, ensure_ascii=False, indent=4)
    
    print(f"🏁 파이프라인 완료! 결과 저장: {RESULT_JSON_PATH}")

# 로컬 테스트용
if __name__ == "__main__":
    process_vision_data()