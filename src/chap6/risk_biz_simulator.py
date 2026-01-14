#chap6/risk_biz_simulator.py
# import os
import networkx as nx
import matplotlib.pyplot as plt
from dotenv import load_dotenv
from neo4j import GraphDatabase

# 환경 변수 로드
load_dotenv()

class RiskVizSimulator:
    """
    Bloom 시각화를 위한 가상의 공급망 및 리스크 시나리오 데이터 생성기
    + Matplotlib을 이용한 결과 이미지 저장 기능 추가
    """
    def __init__(self, uri, auth):
        self.driver = GraphDatabase.driver(uri, auth=auth)
        
    def setup_scenario(self):
        """
        기본 공급망 시나리오 데이터를 Neo4j에 생성합니다.
        (시각화 효과를 위해 Narrative 노드도 함께 생성하도록 수정)
        """
        # 기존 데이터 클리어
        self.driver.execute_query("MATCH (n) DETACH DELETE n")

        # 공급망 및 리스크 발원지(Narrative) 생성
        query = """
            CREATE (samsung:Company {name: 'Samsung Electronics', ticker: '005930', risk_exposure: 0.0})
            CREATE (supplier_a:Company {name: 'Supplier A', role: 'Tier 1', risk_exposure: 0.0})
            CREATE (supplier_b:Company {name: 'Supplier B', role: 'Tier 2', risk_exposure: 0.0})
            
            // 공급망 관계 (B -> A -> Samsung)
            CREATE (supplier_b)-[:SUPPLIES]->(supplier_a)
            CREATE (supplier_a)-[:SUPPLIES]->(samsung)
            
            // 리스크 시나리오: 특정 내러티브가 Supplier B를 타격
            CREATE (n:Narrative {id: 'risk_event_01', k_factor: 6.5, topic: 'Raw Material Shortage'})
            CREATE (n)-[:HITS]->(supplier_b)
        """
        self.driver.execute_query(query)
        print("✅ 시나리오 데이터 생성 완료 (Narrative -> Supplier B -> Supplier A -> Samsung)")
        

    def run_propagation_algo(self):
        """
        리스크 전파 시뮬레이션 실행
        """
        print("🌊 리스크 전파 알고리즘 실행 중...")
        
        # Narrative에서 시작하여 SUPPLIES 관계를 따라 상류로 리스크 전파
        query = """
        MATCH path = (n:Narrative)-[:HITS]->(source)-[:SUPPLIES*]->(target)
        WHERE n.k_factor > 5.0
        
        // 경로상의 모든 회사 노드에 대해 리스크 점수 업데이트
        FOREACH (node IN nodes(path) | 
            SET node.risk_exposure = CASE 
                WHEN node:Narrative THEN 0 
                WHEN node.name = 'Supplier B' THEN 0.9  // 직접 타격
                WHEN node.name = 'Supplier A' THEN 0.7  // 1차 전이
                WHEN node.name = 'Samsung Electronics' THEN 0.4 // 2차 전이
                ELSE node.risk_exposure END
        )
        RETURN count(path)
        """
        with self.driver.session() as session:
            session.run(query)
            print("⚠️ 리스크 전파 완료: Samsung Electronics 노드까지 Risk Exposure 업데이트됨.")

    def save_visualization(self, filename="risk_simulation_result.png"):
        """
        Neo4j 데이터를 가져와서 시각화 이미지를 저장합니다.
        """
        print(f"🎨 결과 시각화 생성 중... ({filename})")
        
        # 1. 그래프 데이터(노드/관계) 가져오기
        fetch_query = """
        MATCH (s)-[r]->(e)
        RETURN s.name as source, s.risk_exposure as s_risk, labels(s) as s_labels,
               e.name as target, e.risk_exposure as e_risk, labels(e) as e_labels,
               type(r) as relationship
        """
        
        G = nx.DiGraph()
        node_risks = {}
        node_labels = {}
        
        with self.driver.session() as session:
            results = session.run(fetch_query)
            for record in results:
                src = record["source"] if record["source"] else "Narrative" # Narrative는 name이 없으므로 처리
                tgt = record["target"] if record["target"] else "Narrative"
                
                # 노드 추가
                G.add_edge(src, tgt, label=record["relationship"])
                
                # 속성 저장 (리스크 점수 등)
                s_risk = record["s_risk"] if record["s_risk"] is not None else 0.0
                e_risk = record["e_risk"] if record["e_risk"] is not None else 0.0
                
                node_risks[src] = s_risk
                node_risks[tgt] = e_risk

        # 2. 시각화 스타일 설정
        plt.figure(figsize=(12, 8))
        pos = nx.spring_layout(G, seed=42)  # 레이아웃 고정
        
        # 노드 색상: 리스크 점수가 높을수록 빨간색, 낮으면 초록색
        # Narrative 노드는 회색으로 표시
        color_map = []
        for node in G.nodes():
            if node == "Narrative":
                color_map.append("lightgray")
            else:
                risk = node_risks.get(node, 0.0)
                # 0.0(Green) ~ 1.0(Red) 보간
                color_map.append((risk, 1.0 - risk, 0.2)) 

        # 3. 그리기
        nx.draw(G, pos, with_labels=True, node_color=color_map, 
                node_size=3000, font_size=10, font_weight="bold", 
                edge_color="gray", arrows=True)
        
        # 엣지 라벨(관계명) 표시
        edge_labels = nx.get_edge_attributes(G, 'label')
        nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels)

        # 타이틀 및 저장
        plt.title("Supply Chain Risk Propagation Simulation")
        plt.savefig(filename)
        print(f"📸 이미지 저장 완료: {os.path.abspath(filename)}")
        plt.close()

if __name__ == "__main__":
    # 로컬 Neo4j 접속 정보 (환경에 맞게 수정)
    simulator = RiskVizSimulator(os.getenv("NEO4J_URI"), (os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD")))
    
    simulator.setup_scenario()
    simulator.run_propagation_algo()
    
    # [추가] 시각화 함수 호출
    simulator.save_visualization()