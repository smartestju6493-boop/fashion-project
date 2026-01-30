from bs4 import BeautifulSoup
import glob
import os

def check_brand(brand_name, folder_path):
    print(f"\n{'='*40}")
    print(f"🕵️‍♂️ [진단 시작] {brand_name.upper()}")
    print(f"{'='*40}")

    files = glob.glob(f"{folder_path}/*.html")
    if not files:
        print("❌ 저장된 파일이 없습니다. 크롤러가 제대로 돌았는지 확인하세요.")
        return

    # 첫 번째 파일만 샘플로 분석
    target_file = files[0]
    print(f"📂 분석 파일: {os.path.basename(target_file)}")
    
    with open(target_file, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")

        # 1. 제목(Name) 후보 찾기
        print("\n🔍 1. 제목(Name) 후보:")
        # og:title 확인
        og_title = soup.select_one('meta[property="og:title"]')
        print(f" - [meta og:title]: {og_title['content'] if og_title else '없음'}")
        # h1, h2, h3 태그 확인
        for tag in ['h1', 'h2', 'h3']:
            found = soup.select_one(tag)
            if found:
                print(f" - [{tag} 태그]: {found.text.strip()[:50]}...")

        # 2. 가격(Price) 후보 찾기
        print("\n💰 2. 가격(Price) 후보:")
        # meta price 확인
        price_meta = soup.select_one('meta[property="product:price:amount"]')
        print(f" - [meta price]: {price_meta['content'] if price_meta else '없음'}")
        
        # '원'이 들어간 텍스트 주변 태그 찾기
        print(" - [텍스트에 '원' 포함된 태그들]:")
        candidates = soup.find_all(string=lambda text: text and "원" in text and len(text) < 20)
        for text in candidates[:5]:
            parent = text.parent
            print(f"   -> <{parent.name} class='{parent.get('class')}'>{text.strip()}</{parent.name}>")

        # 3. 설명(Description) 후보
        print("\n📝 3. 설명(Description) 후보:")
        og_desc = soup.select_one('meta[property="og:description"]')
        print(f" - [meta og:desc]: {og_desc['content'][:50] if og_desc else '없음'}...")

# 8seconds와 Topten 폴더 검사
check_brand("8seconds", "./temp_data_8s")
check_brand("topten", "./temp_data_topten")