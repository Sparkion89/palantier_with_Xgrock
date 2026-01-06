# chap10/schema_init.py
import os
import logging
from neo4j import GraphDatabase, exceptions
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()
logger = logging.getLogger(__name__)

class SchemaInitializer:
    def __init__(self):
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.auth = (os.getenv("NEO4J_USERNAME", "neo4j"), 
                     os.getenv("NEO4J_PASSWORD", "password"))
        self.driver = GraphDatabase.driver(self.uri, auth=self.auth)

    def close(self):
        self.driver.close()

    def init_schema(self):
        # 요청하신 Cypher 쿼리들을 리스트로 정의
        schema_queries = [
            # 1. 고유성 제약 조건 (Uniqueness Constraints)
            "CREATE CONSTRAINT company_id IF NOT EXISTS FOR (c:Company) REQUIRE c.ticker IS UNIQUE",
            "CREATE CONSTRAINT facility_id IF NOT EXISTS FOR (f:Facility) REQUIRE f.uid IS UNIQUE",
            "CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.name IS UNIQUE",
            "CREATE CONSTRAINT transport_id IF NOT EXISTS FOR (t:TransportNode) REQUIRE t.name IS UNIQUE",

            # 2. 공간 인덱스 (Spatial Index)
            "CREATE POINT INDEX facility_location IF NOT EXISTS FOR (f:Facility) ON (f.location)",

            # 3. 관계 속성 인덱스 (Relationship Index) - CONNECTED_TO 관계 명시
            "CREATE INDEX supply_criticality IF NOT EXISTS FOR ()-[r:CONNECTED_TO]-() ON (r.criticality)"
        ]
        
        print("🚀 스키마 초기화를 시작합니다...")
        with self.driver.session() as session:
            for query in schema_queries:
                try:
                    session.run(query)
                    # 쿼리가 길 수 있으므로 앞부분만 출력하거나, 설명 주석을 추가하여 출력 가능
                    print(f"✅ 성공: {query[:50]}...") 
                except exceptions.CypherSyntaxError as e:
                    print(f"❌ 문법 오류: {e}")
                    print(f"   문제 쿼리: {query}")
                except Exception as e:
                    print(f"⚠️ 실행 실패: {e}")

if __name__ == "__main__":
    initializer = SchemaInitializer()
    try:
        initializer.init_schema()
        print("🎉 모든 스키마 설정이 완료되었습니다.")
    finally:
        initializer.close()