# 파일명: check_tags.py
from bs4 import BeautifulSoup
import glob
import os

# 1. temp_data 폴더에서 HTML 파일 아무거나 하나 가져오기
files = glob.glob("./temp_data/*.html")

if not files:
    print("❌ temp_data 폴더에 파일이 없습니다. 크롤러를 먼저 실행했는지 확인하세요.")
else:
    target_file = files[0]
    print(f"🔎 분석할 파일: {target_file}")
    
    with open(target_file, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")
        
        print("\n" + "="*30)
        print("1. 제목(H1) 후보 태그들:")
        # h1 태그 전부 출력
        for tag in soup.find_all("h1"):
            print(f" - {tag}")
            
        print("\n2. 가격(Price) 포함 태그들:")
        # '원' 이라는 글자가 들어간 태그 주변 찾기
        price_candidates = soup.find_all(string=lambda text: text and "원" in text)
        for text in price_candidates[:5]: # 너무 많으면 5개만
            parent = text.parent
            print(f" - 태그: <{parent.name} class='{parent.get('class')}'>{text.strip()}</{parent.name}>")

        print("\n3. 상품코드(Code) 후보:")
        # '상품번호' 라는 텍스트가 있는지 확인
        code_candidates = soup.find_all(string=lambda text: text and "상품번호" in text)
        for text in code_candidates:
             print(f" - 발견된 텍스트: {text.strip()}")
             
        print("="*30 + "\n")