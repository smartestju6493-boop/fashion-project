import os
import json
import shutil
from sklearn.model_selection import train_test_split
from tqdm import tqdm

# 폴더 설정
JSON_PATH = 'kdata'
IMAGE_PATH = 'kimages'
OUTPUT_PATH = 'yolo_dataset'

def convert_coordinates(size, box):
    dw, dh = 1. / size[0], 1. / size[1]
    x_center = (box['X좌표'] + box['가로'] / 2.0) * dw
    y_center = (box['Y좌표'] + box['세로'] / 2.0) * dh
    w, h = box['가로'] * dw, box['세로'] * dh
    return (x_center, y_center, w, h)

def process_kfashion(json_dir, img_dir, output_root):
    for split in ['train', 'val']:
        for sub in ['images', 'labels']:
            os.makedirs(os.path.join(output_root, split, sub), exist_ok=True)

    json_files = [f for f in os.listdir(json_dir) if f.endswith('.json')]
    mapping = {'상의': 0, '하의': 1, '아우터': 2, '원피스': 3}
    train_files, val_files = train_test_split(json_files, test_size=0.2, random_state=42)

    def process_split(files, split_name):
        success, no_img, no_label = 0, 0, 0
        for json_name in tqdm(files, desc=f"Processing {split_name}"):
            with open(os.path.join(json_dir, json_name), 'r', encoding='utf-8') as f:
                data = json.load(f)

            "이미지 식별자를 가져와서 파일명으로 사용"
            img_id = data['이미지 정보']['이미지 식별자'] 
            target_img_name = f"{img_id}.jpg"            
            
            img_w = data['이미지 정보']['이미지 너비']
            img_h = data['이미지 정보']['이미지 높이']
            rects = data['데이터셋 정보']['데이터셋 상세설명']['렉트좌표']

            yolo_results = []
            for cat, cls_id in mapping.items():
                for item in rects.get(cat, []):
                    if item and 'X좌표' in item:
                        yolo_coords = convert_coordinates((img_w, img_h), item)
                        yolo_results.append(f"{cls_id} {' '.join([f'{c:.6f}' for c in yolo_coords])}")

            if yolo_results:
                src_img_path = os.path.join(img_dir, target_img_name)
                
                if os.path.exists(src_img_path):
                    # 이미지 복사
                    shutil.copy(src_img_path, os.path.join(output_root, split_name, 'images', target_img_name))
                    # 라벨 저장
                    label_name = f"{img_id}.txt"
                    with open(os.path.join(output_root, split_name, 'labels', label_name), 'w') as lf:
                        lf.write('\n'.join(yolo_results))
                    success += 1
                else:
                    no_img += 1
            else:
                no_label += 1

        print(f"\n--- {split_name} 결과 ---")
        print(f"성공: {success} | 이미지없음: {no_img} | 라벨없음: {no_label}")

    process_split(train_files, 'train')
    process_split(val_files, 'val')

if __name__ == "__main__":
    process_kfashion(JSON_PATH, IMAGE_PATH, OUTPUT_PATH)