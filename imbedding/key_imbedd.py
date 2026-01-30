import pandas as pd
import torch
import numpy as np
from fashion_clip.fashion_clip import FashionCLIP
from google.colab import files

# 1. 모델 로드
device = "cuda" if torch.cuda.is_available() else "cpu"
fclip = FashionCLIP('fashion-clip')

# 2. 우리가 보고 싶은 '후보 속성' 리스트 (영문으로 정의해야 정확합니다)
# Mood, Style, Detail을 섞어서 정의합니다.
candidate_labels = candidate_labels = {
    # 1. 브랜드 무드 및 감성 (Mood & Vibe)
    "sophisticated and chic": "세련되고 시크한",
    "luxurious and elegant": "고급스럽고 우아한",
    "minimalist and clean": "미니멀하고 깔끔한",
    "casual and daily": "캐주얼한 데일리룩",
    "formal and classic": "포멀하고 클래식한",
    "trendy and stylish": "트렌디하고 스타일리시한",
    "cozy and warm": "포근하고 따뜻한 느낌",
    "vintage and retro": "빈티지하고 레트로한",

    # 2. 실루엣 및 핏 (Silhouette & Fit)
    "oversized and relaxed fit": "여유로운 오버핏",
    "structured and tailored": "형태감이 잡힌 테일러드",
    "slim and regular fit": "깔끔한 슬림/레귤러핏",
    "cropped and short length": "트렌디한 숏기장",
    "long and flowing silhouette": "길게 떨어지는 롱기장",

    # 3. 핵심 소재 및 질감 (Material & Texture) - 시각적 변별력이 큰 것들
    "luxurious velvet texture": "고급스러운 벨벳 질감",
    "warm padded puffer": "볼륨감 있는 패딩",
    "soft fleece and wool": "부드러운 플리스/울 소재",
    "rugged denim and leather": "탄탄한 데님/가죽 소재",
    "solid and plain pattern": "심플한 솔리드 패턴",

    # 4. 주요 디테일 (Key Details)
    "high-neck and stand collar": "목을 감싸는 하이넥",
    "lapel collar and blazer style": "라펠 칼라의 재킷 스타일",
    "functional pocket details": "실용적인 포켓 디테일",
    "layered and versatile": "활용도 높은 레이어드 스타일"
}

label_en = list(candidate_labels.keys())
label_ko = list(candidate_labels.values())

# 3. 데이터 로드 및 통합
file_names = ['8seconds_products.csv', 'uniqlo_products.csv', 'zara_products.csv']
all_dfs = []
for f in file_names:
    try:
        temp = pd.read_csv(f)
        temp['brand'] = f.split('_')[0]
        all_dfs.append(temp)
    except: pass
df = pd.concat(all_dfs, ignore_index=True)

# 4. Zero-shot Scoring 프로세스
print("속성 점수 매기기 시작 (Zero-shot)...")

# 4-1. 후보 라벨들을 먼저 임베딩합니다 (한 번만 하면 됨)
label_features = fclip.encode_text(label_en, batch_size=32)
label_features /= np.linalg.norm(label_features, axis=-1, keepdims=True)

# 4-2. 각 상품의 상세 설명을 임베딩하고 라벨과 비교합니다
descriptions = df['description'].fillna("").tolist()
# 텍스트가 너무 길면 모델이 힘들어할 수 있으니 앞부분 200자만 사용 권장
descriptions = [d[:200] for d in descriptions] 

text_features = fclip.encode_text(descriptions, batch_size=32)
text_features /= np.linalg.norm(text_features, axis=-1, keepdims=True)

# 4-3. 코사인 유사도 계산 (유사도 점수 산출)
# 점수가 높을수록 해당 속성에 가깝다는 뜻입니다.
similarities = (text_features @ label_features.T)

# 5. 결과 정리 (상위 5개 속성 매칭)
top_k = 5
results = []
for i in range(len(similarities)):
    # 점수가 높은 순으로 인덱스 정렬
    top_indices = similarities[i].argsort()[-top_k:][::-1]
    # 해당 인덱스의 한글 라벨 가져오기
    top_tags = [label_ko[idx] for idx in top_indices]
    results.append(", ".join(top_tags))

df['zero_shot_keywords'] = results

# 6. 저장 및 다운로드
df.to_csv('fashion_zero_shot_results.csv', index=False, encoding='utf-8-sig')
files.download('fashion_zero_shot_results.csv')
print("완료! 이제 '섬유, 가공' 대신 '세련된, 벨벳' 등이 나올 것입니다.")