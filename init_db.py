import psycopg2

# DB 연결 정보
DB_CONFIG = {
    "dbname": "fashion_db",
    "user": "admin",
    "password": "password",
    "host": "localhost",
    "port": "5432"
}

def init_db():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()

        print(">>> DB 테이블 생성 중...")

        # 테이블이 없으면 생성 (fashion_products)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fashion_products (
                id SERIAL PRIMARY KEY,
                name TEXT,
                model_code TEXT,
                price INTEGER,
                original_image_url TEXT,
                description TEXT,
                brand TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 확인차 테이블 목록 출력
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';")
        tables = cur.fetchall()
        print(f"✅ 현재 생성된 테이블 목록: {tables}")

        conn.commit()
        cur.close()
        conn.close()

    except Exception as e:
        print(f"❌ DB 초기화 실패: {e}")

if __name__ == "__main__":
    init_db()
