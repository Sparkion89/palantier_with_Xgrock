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
        schema_queries =-() ON (r.criticality)"
        ]
        
        print("🚀 스키마 초기화를 시작합니다...")
        with self.driver.session() as session:
            for query in schema_queries:
                try:
                    session.run(query)
                    print(f"✅ 성공: {query}")
                except exceptions.CypherSyntaxError as e:
                    print(f"❌ 문법 오류: {e}")
                except Exception as e:
                    print(f"⚠️ 실행 실패: {e}")

if __name__ == "__main__":
    initializer = SchemaInitializer()
    try:
        initializer.init_schema()
        print("🎉 모든 스키마 설정이 완료되었습니다.")
    finally:
        initializer.close()

