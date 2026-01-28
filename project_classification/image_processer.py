import os
import cv2
from ultralytics import YOLO
from rembg import remove # rembg 라이브러리 사용

# --- [설정 및 경로 정의] ---
BASE_PATH = "C:/workspaces/연습3" # 프로젝트의 최상위 경로 (Airflow에서 중요)
MODEL_PATH = os.path.join(BASE_PATH, "models/best.pt") # 학습된 YOLO 모델 경로
INPUT_DIR = os.path.join(BASE_PATH, "inputs") # 원본 이미지가 있는 폴더
OUTPUT_CROPPED_DIR = os.path.join(BASE_PATH, "outputs/cropped_images") # 크롭된 이미지가 저장될 폴더
OUTPUT_NO_BG_DIR = os.path.join(BASE_PATH, "outputs/no_background_images") # 배경 제거된 이미지가 저장될 폴더

# 출력 폴더가 없으면 생성
os.makedirs(OUTPUT_CROPPED_DIR, exist_ok=True)
os.makedirs(OUTPUT_NO_BG_DIR, exist_ok=True)

def process_single_image(image_path):
    """
    단일 이미지를 받아 YOLO 탐지, 크롭, 배경 제거를 수행하고 저장하는 함수
    """
    if not os.path.exists(MODEL_PATH):
        print(f"❌ 에러: 모델 파일을 찾을 수 없습니다: {MODEL_PATH}")
        return []

    # YOLO 모델 로드
    model = YOLO(MODEL_PATH)
    
    # 이미지 로드 (OpenCV는 BGR 순서)
    img = cv2.imread(image_path)
    if img is None:
        print(f"❌ 에러: 이미지를 불러올 수 없습니다: {image_path}")
        return []

    print(f"🔍 '{os.path.basename(image_path)}' 이미지 처리 시작...")

    results = model.predict(source=img, conf=0.5, save=False, verbose=False) # save=False: predict가 자체적으로 저장하지 않도록

    processed_file_paths = []

    for r in results:
        # 원본 이미지를 그대로 사용 (predict의 결과 객체에서 가져옴)
        original_img_rgb = r.orig_img # YOLOv8/11은 기본적으로 RGB 이미지 배열을 반환합니다.
        
        if len(r.boxes) == 0:
            print(f"⚠️ '{os.path.basename(image_path)}': 옷을 찾지 못했습니다.")
            continue
            
        for i, box in enumerate(r.boxes):
            cls_id = int(box.cls[0])
            label = model.names[cls_id] # 'Top', 'Bottom', 'Dress' 등
            confidence = float(box.conf[0])
            
            # 바운딩 박스 좌표 추출
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            
            # 1. 크롭 (Crop)
            cropped_img = original_img_rgb[y1:y2, x1:x2]
            cropped_filename = f"{os.path.splitext(os.path.basename(image_path))[0]}_{label}_crop_{i}.png"
            cropped_save_path = os.path.join(OUTPUT_CROPPED_DIR, cropped_filename)
            cv2.imwrite(cropped_save_path, cropped_img)
            print(f"   💾 크롭 이미지 저장됨: {cropped_save_path} (Category: {label}, Conf: {confidence:.2f})")

            # 2. 배경 제거 (Remove Background)
            # rembg는 RGB 이미지를 기대하므로, OpenCV BGR 이미지를 RGB로 변환 (optional, rembg가 자동으로 처리하기도 함)
            # 그러나 투명도를 위해 RGBA로 처리하는 것이 일반적
            cropped_img_rgb = cv2.cvtColor(cropped_img, cv2.COLOR_BGR2RGB) # OpenCV는 BGR, rembg는 RGB 선호
            
            try:
                # rembg.remove는 PIL Image 또는 NumPy 배열을 받아서 RGBA NumPy 배열을 반환
                output_no_bg_rgba = remove(cropped_img_rgb)
                
                # PNG로 저장하기 위해 RGBA -> BGRA 변환 후 cv2.imwrite
                output_no_bg_bgr = cv2.cvtColor(output_no_bg_rgba, cv2.COLOR_RGBA2BGRA)
                
                no_bg_filename = f"{os.path.splitext(os.path.basename(image_path))[0]}_{label}_nobg_{i}.png"
                no_bg_save_path = os.path.join(OUTPUT_NO_BG_DIR, no_bg_filename)
                cv2.imwrite(no_bg_save_path, output_no_bg_bgr)
                print(f"   🗑️ 배경 제거 이미지 저장됨: {no_bg_save_path}")
                processed_file_paths.append(no_bg_save_path) # VLM 처리를 위해 이 경로를 반환할 수 있음
            except Exception as e:
                print(f"   ❌ 배경 제거 실패 ({label}, {os.path.basename(image_path)}): {e}")

    return processed_file_paths

# --- [스크립트 실행 예시] ---
if __name__ == "__main__":
    # inputs 폴더에 테스트할 이미지를 넣어두세요 (예: 'test_fashion.jpg')
    test_image_name = '31851.jpg' # 실제 inputs 폴더에 있는 파일명으로 변경하세요
    test_image_path = os.path.join(INPUT_DIR, test_image_name)

    if os.path.exists(test_image_path):
        processed_files = process_single_image(test_image_path)
        print(f"\n--- 처리 결과 파일: {processed_files} ---")
    else:
        print(f"테스트 이미지 '{test_image_name}'를 '{INPUT_DIR}' 폴더에서 찾을 수 없습니다.")
        print("테스트할 이미지를 inputs 폴더에 넣어주세요.")