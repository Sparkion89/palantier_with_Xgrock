# src/chap4/loader.py
import os
import json
from dotenv import load_dotenv
from neo4j import GraphDatabase
from schema import KnowledgeGraphData

# 환경 변수 로드
load_dotenv()

class GraphLoader:
    def __init__(self):
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def ingest_data(self, json_file_path: str):
        # 1. JSON 파일 로드 및 Pydantic 검증
        with open(json_file_path, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
        
        try:
            data = KnowledgeGraphData(**raw_data)
            print(f"✅ 데이터 검증 완료: {len(data.entities)}개의 엔티티, {len(data.relationships)}개의 관계")
        except Exception as e:
            print(f"❌ 데이터 검증 실패: {e}")
            return

        # 2. Neo4j 적재 실행
        with self.driver.session() as session:
            # (1) 엔티티(Node) 적재
            for entity in data.entities:
                session.execute_write(self._merge_node, entity)
            
            # (2) 관계(Edge) 적재
            for rel in data.relationships:
                session.execute_write(self._merge_edge, rel)
                
        print("🎉 지식 그래프 적재가 완료되었습니다.")

    @staticmethod
    def _merge_node(tx, entity):
        """노드 생성 또는 갱신 (MERGE)"""
        query = (
            f"MERGE (e:{entity.type} {{name: $name}}) "
            "ON CREATE SET e.description = $desc, e.created_at = datetime() "
            "ON MATCH SET e.last_seen = datetime()"
        )
        tx.run(query, name=entity.name, desc=entity.description)

    @staticmethod
    def _merge_edge(tx, rel):
        """관계 연결 (MERGE)"""
        # 관계 타입(예: SUPPLIES_TO)은 파라미터($)로 쓸 수 없으므로 f-string 처리
        # 보안: 공백 제거 및 대문자 변환
        safe_type = rel.relation_type.strip().upper().replace(" ", "_")
        
        query = (
            "MATCH (src {name: $source}) "
            "MATCH (tgt {name: $target}) "
            f"MERGE (src)-[r:{safe_type}]->(tgt) "
            "SET r += $props, r.updated_at = datetime()"
        )
        tx.run(
            query, 
            source=rel.source, 
            target=rel.target, 
            props=rel.properties
        )

if __name__ == "__main__":
    loader = GraphLoader()
    try:
        loader.ingest_data("./data/json/extracted_knowledge.json")
    finally:
        loader.close()
