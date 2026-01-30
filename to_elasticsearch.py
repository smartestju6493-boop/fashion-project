from elasticsearch import Elasticsearch, helpers
import psycopg2

# 1. 연결 설정
es = Elasticsearch(["http://localhost:9200"])
conn = psycopg2.connect(host="localhost", dbname="fashion_db", user="admin", password="password")
cur = conn.cursor()

def sync_to_es():
    # PostgreSQL에서 데이터 가져오기 (ID, 벡터, 카테고리 등)
    cur.execute("SELECT id, fashion_vector, category, vlm_keywords FROM items_table")
    rows = cur.fetchall()

    actions = []
    for row in rows:
        # ES 인덱스 구조에 맞게 변환
        doc = {
            "_index": "fashion_items",
            "_id": row[0],
            "_source": {
                "item_vector": row[1], # 리스트 형태의 벡터 [0.1, 0.2, ...]
                "category": row[2],
                "vlm_keywords": row[3]
            }
        }
        actions.append(doc)

    # Bulk API를 사용하여 고속 색인
    helpers.bulk(es, actions)
    print(f"{len(actions)}건의 데이터가 Elasticsearch로 동기화되었습니다.")

# sync_to_es() # 실행

def search_by_image(query_vector, category_filter=None):
    """
    query_vector: FashionCLIP을 통해 생성된 사용자의 이미지 벡터
    category_filter: 특정 카테고리(예: '상의') 내에서만 찾고 싶을 때 사용
    """
    
    # Elasticsearch KNN 쿼리
    search_query = {
        "field": "item_vector",
        "query_vector": query_vector,
        "k": 5,                 # 상위 5개 결과
        "num_candidates": 100   # 정확도를 위해 검토할 후보군 수
    }

    # 카테고리 필터가 있다면 추가
    filter_query = []
    if category_filter:
        filter_query.append({"term": {"category": category_filter}})

    # 최종 검색 수행
    response = es.search(
        index="fashion_items",
        knn=search_query,
        query={"bool": {"filter": filter_query}} if filter_query else None,
        source=["_id", "category", "vlm_keywords"] # 필요한 정보만 가져오기
    )

    return response['hits']['hits']

# 실행 예시:
# results = search_by_image(user_image_vector, category_filter="pants")