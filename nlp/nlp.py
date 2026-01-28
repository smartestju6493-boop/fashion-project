import pandas as pd
import torch
from konlpy.tag import Mecab
from keybert import KeyBERT
from fashion_clip.utils import get_model
import re

# 1. 초기 설정 및 모델 로드
print("모델 로드 중... (Ko-sroberta & Fashion-CLIP)")
mecab = Mecab()
kw_model = KeyBERT('jhgan/ko-sroberta-multitask')
fclip_model = get_model()

# 2. Fashion Dictionary
fashion_dict = {
    "패딩": "padding", "코트": "coat", "숏": "short", "쇼트": "short", "오버핏": "overfit",
    "나일론": "nylon", "웰론": "wellon", "자켓": "jacket", "재킷": "jacket", "데님": "denim",
    "벨벳": "velvet", "후리스": "fleece", "플리스": "fleece", "울": "wool", "점퍼": "jumper"
}


# 2. 전처리 함수
def get_refined_nouns(text):
    """MeCab으로 명사만 추출하여 정제 (노이즈 제거)"""
    if not isinstance(text, str): return ""
    # 특수문자 제거 및 명사 추출
    text = re.sub(r'[^\w\s]', ' ', text)
    nouns = mecab.nouns(text)
    # 1글자 단어 및 '모델', '신장' 같은 일반 노이즈 제외
    stop_nouns = ['모델', '신장', '아이템', '완성', '매치', '활용']
    return " ".join([w for w in nouns if len(w) > 1 and w not in stop_nouns])

def translate_to_eng(keyword_str):
    """한국어 키워드를 FashionCLIP이 이해할 수 있는 영어로 변환"""
    if not keyword_str: return "clothing"
    ko_list = keyword_str.split(", ")
    en_list = [fashion_dict.get(k, k) for k in ko_list]
    return " ".join(en_list)

# 3. 데이터 로드 및 통합 (8seconds, Uniqlo, Zara)
print("CSV 데이터 로드 및 통합 중...")
files = {
    '8seconds': '8seconds_products.csv',
    'uniqlo': 'uniqlo_products.csv',
    'zara': 'zara_products.csv'
}

all_dfs = []
for brand, file in files.items():
    temp_df = pd.read_csv(file)
    temp_df['brand'] = brand
    # 모든 파일에 공통으로 존재하는 컬럼 위주로 정리
    # Zara와 Uniqlo는 'model_name', 8seconds는 'model_code'를 사용하므로 'id'로 통일
    if 'model_code' in temp_df.columns:
        temp_df = temp_df.rename(columns={'model_code': 'product_id'})
    else:
        temp_df = temp_df.rename(columns={'model_name': 'product_id'})
    
    all_dfs.append(temp_df[['brand', 'product_id', 'name', 'description']])

df = pd.concat(all_dfs, ignore_index=True)

# 4. 키워드 추출 파이프라인
print("단계 1: 텍스트 정제 및 한국어 키워드 추출 시작...")
df['refined_nouns'] = df['description'].apply(get_refined_nouns)

def extract_keywords(text):
    if not text.strip(): return ""
    # 명사 뭉치에서 가장 핵심적인 단어 5개 선정
    res = kw_model.extract_keywords(text, keyphrase_ngram_range=(1, 1), top_n=5)
    return ", ".join([word[0] for word in res])

df['ko_keywords'] = df['refined_nouns'].apply(extract_keywords)

print("단계 2: 영문 변환 및 FashionCLIP 임베딩 생성 시작...")
df['en_keywords'] = df['ko_keywords'].apply(translate_to_eng)

# FashionCLIP 임베딩 수행
text_inputs = df['en_keywords'].tolist()
embeddings = fclip_model.encode_text(text_inputs, batch_size=32)

# 벡터 값을 리스트 형태로 변환하여 저장
df['clip_vector'] = embeddings.tolist()

# 5. 최종 결과 저장
output_cols = ['brand', 'product_id', 'name', 'description', 'ko_keywords', 'en_keywords', 'clip_vector']
df[output_cols].to_csv('final_fashion_vectors.csv', index=False, encoding='utf-8-sig')

print(f"성공적으로 완료되었습니다! 총 {len(df)}개의 상품 데이터가 'final_fashion_vectors.csv'에 저장되었습니다.")