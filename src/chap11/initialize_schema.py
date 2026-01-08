# chap11/initialize_schema.py

import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

# .env 파일 로드 (환경변수 설정)
load_dotenv()

class GraphSchemaInitializer:
    def __init__(self):
        # 환경변수에서 Neo4j 접속 정보 로드
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def apply_schema_constraints(self):
        """
        [스키마 초기화]
        데이터 무결성을 위한 제약 조건(Constraints)과
        검색 성능 향상을 위한 인덱스(Indexes)를 생성합니다.
        """
        print("🏗️ 그래프 스키마(제약조건 및 인덱스) 설정을 시작합니다...")

        with self.driver.session() as session:
            # ---------------------------------------------------------
            # 1. 고유성 제약 조건 (Uniqueness Constraints)
            # ---------------------------------------------------------
            print("   Running: 고유성 제약 조건 생성 (Person ID, Company Ticker)...")
            
            # 인물 ID 중복 방지
            session.run("""
                CREATE CONSTRAINT person_id IF NOT EXISTS 
                FOR (p:Person) REQUIRE p.id IS UNIQUE
            """)
            
            # 기업 티커(Ticker) 중복 방지
            session.run("""
                CREATE CONSTRAINT company_ticker IF NOT EXISTS 
                FOR (c:Company) REQUIRE c.ticker IS UNIQUE
            """)

            # ---------------------------------------------------------
            # 2. 검색 인덱스 (Full-text Search Index)
            # ---------------------------------------------------------
            print("   Running: 전문 검색 인덱스 생성 (Person Name)...")
            
            # 인물 이름 검색 최적화
            # 참고: Full-text 인덱스는 관계형 DB의 Like 검색보다 강력한 기능을 제공합니다.
            session.run("""
                CREATE FULLTEXT INDEX personNameIndex IF NOT EXISTS 
                FOR (p:Person) ON EACH [p.name]
            """)

            # ---------------------------------------------------------
            # 3. 관계 속성 인덱스 (Relationship Property Indexes)
            # ---------------------------------------------------------
            print("   Running: 관계 속성 인덱스 생성 (지분율, 재직기간)...")

            # 주의: Neo4j에서 관계 인덱스는 구체적인 관계 타입(Type)을 명시하는 것이 권장됩니다.
            # 문맥상 '지분율'은 :OWNS, '재직'은 :WORKS_FOR 관계로 가정하여 작성했습니다.
            
            # 지분율(stake) 검색 최적화 (예: 지분 5% 이상 주주 찾기)
            session.run("""
                CREATE INDEX ownership_stake IF NOT EXISTS 
                FOR ()-[r:OWNS]-() ON (r.stake)
            """)

            # 재직 기간(start_date, end_date) 검색 최적화
            session.run("""
                CREATE INDEX service_period IF NOT EXISTS 
                FOR ()-[r:WORKS_FOR]-() ON (r.start_date, r.end_date)
            """)

            print("✅ 모든 스키마 설정이 완료되었습니다!")

if __name__ == "__main__":
    initializer = GraphSchemaInitializer()
    try:
        initializer.apply_schema_constraints()
        print("\n🚀 이제 데이터를 적재(Load)해도 안전합니다.")
    except Exception as e:
        print(f"\n❌ 오류가 발생했습니다: {e}")
    finally:
        initializer.close()