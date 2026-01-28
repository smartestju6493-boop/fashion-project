import os
import cv2
import psycopg2
import json
import numpy as np
from fashion_clip.fashion_clip import FashionCLIP
from PIL import Image

# Ollama가 설치되어 있다고 가정 (pip install ollama)
# 만약 없다면 requests로 로컬 API 호출 가능 (http://localhost:11434)
import requests 

# 설정
DB_CONFIG = {
    "host": "localhost",
    "database": "fashion_db",
    "user": "postgres_user",
    "password": "your_password",
    "port": "5432"
}
OLLAMA_URL = "http://localhost:11434/api/generate"

def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)

class UnifiedEmbedder:
    def __init__(self):
        print("⏳ Loading FashionCLIP...")
        self.fclip = FashionCLIP('fashion-clip')
        print("✅ FashionCLIP loaded.")

    def get_image_embedding(self, image_path):
        """이미지 파일 경로 -> FashionCLIP 벡터 (List)"""
        if not os.path.exists(image_path):
            return None
        embeddings = self.fclip.encode_images([image_path], batch_size=1)
        return embeddings[0].tolist()

    def get_text_embedding(self, text):
        """텍스트 -> FashionCLIP 벡터 (List)"""
        if not text:
            return None
        embeddings = self.fclip.encode_text([text], batch_size=1)
        return embeddings[0].tolist()

    def generate_keywords_llava(self, image_path):
        """LLaVA (via Ollama)를 사용하여 키워드 추출"""
        try:
            # 이미지를 base64로 인코딩? Ollama API는 path를 지원하지 않을 수 있음
            # Ollama /api/generate는 'images' 필드에 base64 지원
            import base64
            with open(image_path, "rb") as f:
                b64_img = base64.b64encode(f.read()).decode('utf-8')

            prompt = "Describe this fashion item. Return only 5 keywords separated by commas (e.g. materials, style, fit)."
            
            payload = {
                "model": "llava",
                "prompt": prompt,
                "images": [b64_img],
                "stream": False
            }
            
            resp = requests.post(OLLAMA_URL, json=payload, timeout=60)
            if resp.status_code == 200:
                result = resp.json()
                return result.get('response', '').strip()
            else:
                print(f"Ollama Error: {resp.text}")
                return None
        except Exception as e:
            print(f"LLaVA Error: {e}")
            return None

    def process_items(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 처리 대상: 로컬 이미지는 있는데 임베딩이 없는 항목
        # DB 스키마에 embedding_image, embedding_text, keywords 컬럼이 있어야 함
        # 여기서는 컬럼이 있다고 가정하거나 JSONB 컬럼(metadata)에 넣을 수 있음.
        # 편의상 'fashion_products' 테이블에 컬럼이 추가되었다고 가정하고 UPDATE 수행
        
        # 1. 컬럼 확인 및 추가 (없으면)
        try:
            cursor.execute("ALTER TABLE fashion_products ADD COLUMN IF NOT EXISTS embedding_image float8[]")
            cursor.execute("ALTER TABLE fashion_products ADD COLUMN IF NOT EXISTS embedding_text float8[]")
            cursor.execute("ALTER TABLE fashion_products ADD COLUMN IF NOT EXISTS vlm_keywords text")
            conn.commit()
        except:
            conn.rollback()

        print("Querying items to embed...")
        cursor.execute("SELECT id, local_image_path FROM fashion_products WHERE local_image_path IS NOT NULL AND embedding_image IS NULL LIMIT 20")
        rows = cursor.fetchall()

        for row in rows:
            uid, path = row
            print(f"Processing ID {uid}: {path}")
            
            # 1. Image Embedding
            img_vec = self.get_image_embedding(path)
            
            # 2. VLM Keywords
            keywords = self.generate_keywords_llava(path)
            print(f"   Keywords: {keywords}")
            
            # 3. Text Embedding (Keywords)
            text_vec = self.get_text_embedding(keywords) if keywords else None
            
            # 4. Update DB
            update_sql = """
                UPDATE fashion_products 
                SET embedding_image = %s,
                    vlm_keywords = %s,
                    embedding_text = %s
                WHERE id = %s
            """
            cursor.execute(update_sql, (img_vec, keywords, text_vec, uid))
            conn.commit()
            print("   ✅ Updated DB.")

        conn.close()

if __name__ == "__main__":
    embedder = UnifiedEmbedder()
    embedder.process_items()
