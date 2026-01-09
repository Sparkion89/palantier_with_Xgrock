#chap11/analyze_director_factions.py
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

class FactionAnalyzer:
    def __init__(self):
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.graph_name = 'director_social_graph'

    def close(self):
        self.driver.close()

    def prepare_sample_data(self):
        """
        [1단계] 사외이사들의 학연/지연 관계 데이터 생성
        - 파벌 A: 'KS대' 출신 (경제학과 선후배)
        - 파벌 B: 'TK지역' 고교 동문
        - 파벌 C: '재무부' 관료 출신 모임
        """
        print("🏗️ 사외이사 인맥 데이터(학연/지연)를 생성합니다...")
        
        # 데이터 초기화
        clean_query = "MATCH (p:Person) DETACH DELETE p"
        
        create_query = """
        // 1. 파벌 A (KS대 경제학과 라인: 김의장, 이교수, 박대표)
        CREATE (kim:Person {name: 'Board_Chair_Kim'})
        CREATE (lee:Person {name: 'Prof_Lee'})
        CREATE (park:Person {name: 'CEO_Park'})
        
        CREATE (kim)-[:RELATED_TO {type: 'Alumni'}]->(lee)
        CREATE (lee)-[:RELATED_TO {type: 'Alumni'}]->(park)
        CREATE (park)-[:RELATED_TO {type: 'Alumni'}]->(kim)

        // 2. 파벌 B (TK지역 고교 동창: 최장관, 정차관)
        CREATE (choi:Person {name: 'Minister_Choi'})
        CREATE (jung:Person {name: 'Vice_Minister_Jung'})
        
        CREATE (choi)-[:RELATED_TO {type: 'HighSchool'}]->(jung)

        // 3. 파벌 C (사법고시 동기: 강변호사, 조검사 - 독자 세력)
        CREATE (kang:Person {name: 'Lawyer_Kang'})
        CREATE (cho:Person {name: 'Prosecutor_Cho'})
        
        CREATE (kang)-[:RELATED_TO {type: 'Exam_Mate'}]->(cho)
        
        // 4. 연결고리 (브로커 역할): 이교수가 최장관과도 친분이 있음 (파벌 간 연결)
        CREATE (lee)-[:RELATED_TO {type: 'Social'}]->(choi)
        """
        
        with self.driver.session() as session:
            session.run(clean_query)
            session.run(create_query)
            print("✅ 데이터 생성 완료: 3개의 잠재적 파벌이 형성되었습니다.")

    def project_graph(self):
        """
        [2단계] 분석을 위해 데이터를 인메모리 그래프로 투영
        """
        print(f"📥 그래프 '{self.graph_name}'를 메모리에 투영합니다...")
        with self.driver.session() as session:
            # 기존 그래프가 있다면 삭제
            session.run(f"CALL gds.graph.drop('{self.graph_name}', false)")
            
            # 그래프 투영 (Person 노드와 RELATED_TO 관계)
            session.run(f"""
            CALL gds.graph.project(
                '{self.graph_name}',
                'Person',
                {{
                    RELATED_TO: {{
                        orientation: 'UNDIRECTED' // 인맥은 상호적인 것이므로 무방향으로 설정
                    }}
                }}
            )
            """)
            print("✅ 그래프 투영 완료.")

    def detect_factions(self):
        """
        [3단계] Louvain 알고리즘으로 응집력이 강한 커뮤니티(파벌) 식별
        """
        print("\n🕵️‍♂️ 사외이사 파벌 분석 (Louvain Community Detection) 실행 중...")
        
        query = f"""
        CALL gds.louvain.stream('{self.graph_name}')
        YIELD nodeId, communityId
        
        // 결과 집계: 같은 커뮤니티 ID를 가진 사람들을 묶어서 출력
        RETURN communityId, 
               collect(gds.util.asNode(nodeId).name) AS Members, 
               count(*) as Size
        ORDER BY Size DESC
        """
        
        with self.driver.session() as session:
            results = session.run(query)
            
            print("-" * 70)
            print(f"{'파벌 ID':<10} | {'규모':<5} | {'구성원 (Members)':<40}")
            print("-" * 70)
            
            for record in results:
                comm_id = record["communityId"]
                size = record["Size"]
                members = ", ".join(record["Members"])
                print(f"{comm_id:<10} | {size:<5} | {members}")
            
            print("-" * 70)

    def cleanup(self):
        """메모리 정리"""
        with self.driver.session() as session:
            session.run(f"CALL gds.graph.drop('{self.graph_name}', false)")
            print("🧹 메모리 정리 완료.")

if __name__ == "__main__":
    analyzer = FactionAnalyzer()
    try:
        # 1. 데이터 생성
        analyzer.prepare_sample_data()
        
        # 2. 그래프 투영
        analyzer.project_graph()
        
        # 3. 파벌 탐지 실행
        analyzer.detect_factions()
        
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")
        print("💡 GDS 라이브러리가 설치되어 있는지 확인해주세요.")
    finally:
        analyzer.cleanup()
        analyzer.close()