#chap11/analyze_power_rank.py
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

class PowerRankAnalyzer:
    def __init__(self):
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.graph_name = 'governance_graph'

    def close(self):
        self.driver.close()

    def prepare_sample_data(self):
        """
        [1단계] 분석을 위한 가상의 기업 지배구조 데이터 생성
        - 회장님(Chairman)이 지주사를 통해 그룹 전체를 지배하는 구조
        """
        print("🏗️ 샘플 데이터(기업 지배구조)를 생성합니다...")
        
        # 데이터 초기화 및 생성
        query = """
        // 기존 데이터 삭제
        MATCH (n) WHERE n.group = 'Power_Group' DETACH DELETE n;
        """
        
        create_query = """
        // 1. 인물 및 기업 생성
        CREATE (chairman:Person {name: 'Chairman Lee', group: 'Power_Group'})
        CREATE (holdings:Company {name: 'Alpha Holdings', group: 'Power_Group'})
        CREATE (elec:Company {name: 'Beta Electronics', group: 'Power_Group'})
        CREATE (chem:Company {name: 'Gamma Chem', group: 'Power_Group'})
        CREATE (life:Company {name: 'Delta Insurance', group: 'Power_Group'})

        // 2. 지분 소유 관계 설정 (가중치: stake)
        // 회장이 지주사를 강력하게 소유 (30%)
        CREATE (chairman)-[:OWNS {stake: 30.0}]->(holdings)
        
        // 지주사가 핵심 계열사들을 소유
        CREATE (holdings)-[:OWNS {stake: 40.0}]->(elec)
        CREATE (holdings)-[:OWNS {stake: 35.0}]->(chem)
        
        // 순환 출자 및 계열사 간 소유 (복잡성 추가)
        CREATE (elec)-[:OWNS {stake: 15.0}]->(life)
        CREATE (life)-[:OWNS {stake: 5.0}]->(holdings) // 순환 고리
        CREATE (chem)-[:OWNS {stake: 10.0}]->(elec)
        """
        
        with self.driver.session() as session:
            session.run(query)
            session.run(create_query)
            print("✅ 데이터 생성 완료: 노드와 지분 관계(stake)가 설정되었습니다.")

    def project_graph(self):
        """
        [2단계] GDS 분석을 위해 데이터를 인메모리 그래프로 투영(Projection)
        """
        print(f"📥 그래프 '{self.graph_name}'를 메모리에 투영합니다...")
        
        with self.driver.session() as session:
            # 이미 존재하는 그래프가 있다면 삭제 (초기화)
            session.run(f"""
            CALL gds.graph.drop('{self.graph_name}', false) YIELD graphName;
            """)
            
            # 그래프 투영 (Node: Person, Company / Rel: OWNS / Property: stake)
            session.run(f"""
            CALL gds.graph.project(
                '{self.graph_name}',
                ['Person', 'Company'],
                {{
                    OWNS: {{
                        properties: 'stake',
                        orientation: 'NATURAL'
                    }}
                }}
            )
            """)
            print("✅ 그래프 투영 완료. 이제 알고리즘을 실행할 수 있습니다.")

    def calculate_power_rank(self):
        """
        [3단계] PageRank 알고리즘을 실행하여 지배력(영향력) 순위 계산
        """
        print("\n📊 인물/기업 영향력 분석 (Weighted PageRank) 실행 중...")
        
        query = f"""
        CALL gds.pageRank.stream('{self.graph_name}', {{
            maxIterations: 20,
            dampingFactor: 0.85,
            relationshipWeightProperty: 'stake'  // 지분율을 가중치로 사용
        }})
        YIELD nodeId, score
        
        // 결과 조회
        RETURN gds.util.asNode(nodeId).name AS Name, 
               gds.util.asNode(nodeId).group AS Group,
               score AS PowerScore
        ORDER BY score DESC
        LIMIT 10
        """
        
        with self.driver.session() as session:
            result = session.run(query)
            
            print("-" * 60)
            print(f"{'순위':<5} | {'이름 (Name)':<20} | {'영향력 점수 (Power Score)':<20}")
            print("-" * 60)
            
            for rank, record in enumerate(result, 1):
                name = record['Name']
                score = record['PowerScore']
                print(f"{rank:<5} | {name:<20} | {score:.4f}")
            
            print("-" * 60)

    def cleanup(self):
        """메모리 정리를 위해 투영된 그래프 삭제"""
        with self.driver.session() as session:
            session.run(f"CALL gds.graph.drop('{self.graph_name}', false)")
            print("🧹 메모리 정리 완료 (Graph Dropped).")

if __name__ == "__main__":
    analyzer = PowerRankAnalyzer()
    try:
        # 1. 데이터 준비
        analyzer.prepare_sample_data()
        
        # 2. 그래프 투영 (GDS 필수 과정)
        analyzer.project_graph()
        
        # 3. 알고리즘 실행
        analyzer.calculate_power_rank()
        
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")
        print("💡 힌트: Neo4j에 'Graph Data Science Library' 플러그인이 설치되어 있어야 합니다.")
    finally:
        analyzer.cleanup()
        analyzer.close()