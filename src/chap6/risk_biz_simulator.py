#chap6/risk_biz_simulator.py
import os
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()
from neo4j import GraphDatabase

class RiskVizSimulator:
    """
    Bloom 시각화를 위한 가상의 공급망 및 리스크 시나리오 데이터 생성기
    """
    def __init__(self, uri, auth):
        self.driver = GraphDatabase.driver(uri, auth=auth)
        
    def setup_scenario(self):
        """
        기본 공급망 시나리오 데이터를 Neo4j에 생성합니다.
        """
        # 기존 데이터 클리어 (선택 사항)
        self.driver.execute_query("MATCH (n) DETACH DELETE n")

        # 관계 타입(:SUPPLIES)을 명시하여 생성
        query = """
            CREATE (samsung:Company {name: 'Samsung Electronics', ticker: '005930', risk_exposure: 0.0})
            CREATE (supplier_a:Company {name: 'Supplier A', role: 'Tier 1', risk_exposure: 0.0})
            CREATE (supplier_b:Company {name: 'Supplier B', role: 'Tier 2', risk_exposure: 0.0})
            
            CREATE (supplier_a)-[:SUPPLIES]->(samsung)
            CREATE (supplier_b)-[:SUPPLIES]->(supplier_a)
        """
        self.driver.execute_query(query)
        print("✅ 시나리오 데이터 생성 완료")
        

    def run_propagation_algo(self):
        """
        간이 리스크 전파 시뮬레이션
        내러티브(K>5)에 연결된 노드부터 상위 공급망으로 리스크 점수 전파
        """
        print("🌊 리스크 전파 알고리즘 실행 중...")
        
        # Cypher를 이용한 리스크 전파 로직
        # Narrative에서 시작하여 SUPPLIES 관계를 따라 상류로 이동
        query = """
        MATCH path = (n:Narrative)-->(source)-->(target)
        WHERE n.k_factor > 5.0
        
        // 경로상의 모든 회사 노드에 대해 리스크 점수 업데이트 (감쇠 적용)
        FOREACH (node IN nodes(path) | 
            SET node.risk_exposure = CASE 
                WHEN node:Narrative THEN 0 
                WHEN node.name = 'Supplier B' THEN 0.9  // 직접 타격 (발원지)
                WHEN node.name = 'Supplier A' THEN 0.7  // 1차 전이 (감쇠)
                WHEN node.name = 'Samsung Electronics' THEN 0.4 // 2차 전이 (추가 감쇠)
                ELSE node.risk_exposure END
        )
        RETURN count(path)
        """
        with self.driver.session() as session:
            session.run(query)
            print("⚠️ 리스크 전파 완료: Samsung Electronics 노드까지 Risk Exposure 업데이트됨.")

if __name__ == "__main__":
    # 로컬 Neo4j 접속 정보 (환경에 맞게 수정)
    simulator = RiskVizSimulator(os.getenv("NEO4J_URI"), (os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD")))
    simulator.setup_scenario()
    simulator.run_propagation_algo()
