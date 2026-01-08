#chap11/detect_circular_ownership.py
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

class CircularOwnershipDetector:
    def __init__(self):
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def prepare_sample_data(self):
        """
        [중요] 테스트 데이터를 생성하는 단계
        """
        print("🏗️ 테스트 데이터(순환 출자 그룹) 생성을 시도합니다...")
        
        query = """
        // 1. 기존 데이터 정리
        MATCH (n:Company {group_name: 'Ouroboros_Group'}) DETACH DELETE n;
        """
        
        # 데이터 생성 쿼리 (두 개의 순환 고리 생성)
        create_query = """
        CREATE (a:Company {name: 'Alpha Corp', group_name: 'Ouroboros_Group'})
        CREATE (b:Company {name: 'Beta Ind', group_name: 'Ouroboros_Group'})
        CREATE (c:Company {name: 'Gamma Tech', group_name: 'Ouroboros_Group'})
        
        CREATE (a)-[:OWNS {stake: 30.0}]->(b)
        CREATE (b)-[:OWNS {stake: 40.0}]->(c)
        CREATE (c)-[:OWNS {stake: 15.0}]->(a)
        
        CREATE (d:Company {name: 'Delta Co', group_name: 'Ouroboros_Group'})
        CREATE (e:Company {name: 'Echo Ltd', group_name: 'Ouroboros_Group'})
        CREATE (f:Company {name: 'Foxtrot Inc', group_name: 'Ouroboros_Group'})
        CREATE (g:Company {name: 'Golf Biz', group_name: 'Ouroboros_Group'})
        
        CREATE (d)-[:OWNS]->(e)
        CREATE (e)-[:OWNS]->(f)
        CREATE (f)-[:OWNS]->(g)
        CREATE (g)-[:OWNS]->(d)
        """
        
        with self.driver.session() as session:
            # 기존 데이터 삭제 후 새로 생성
            session.run(query)
            session.run(create_query)
            print("✅ 데이터 생성 완료: Neo4j에 노드와 관계가 저장되었습니다.")

    def find_circular_loops(self):
        print("\n🔍 순환 출자 고리 탐색을 시작합니다...")
        
        # [수정됨] id() -> elementId() 로 변경하여 Deprecation Warning 제거
        query = """
        MATCH path = (c:Company)-[:OWNS*]->(c)
        WHERE c.group_name = 'Ouroboros_Group'
        
        // [수정됨] 최신 Neo4j 버전에 맞게 elementId() 사용
        // 경로상의 모든 노드 ID와 비교하여 시작 노드 ID가 가장 작은 경우만 출력 (중복 제거)
        AND ALL(n IN nodes(path) WHERE elementId(c) <= elementId(n))
        
        RETURN length(path) as loop_length, 
               [n in nodes(path) | n.name] as companies
        ORDER BY loop_length ASC
        """
        
        with self.driver.session() as session:
            results = session.run(query)
            
            # 리스트로 변환하여 데이터가 있는지 확인
            records = list(results)
            
            print("-" * 60)
            print(f"{'순서':<5} | {'길이':<5} | {'순환 구조 (Circular Chain)':<40}")
            print("-" * 60)
            
            if not records:
                print("⚠️ 결과 없음: 데이터가 생성되지 않았거나 조건에 맞는 고리가 없습니다.")
                print("   -> prepare_sample_data()가 정상 실행되었는지 확인하세요.")
            
            for i, record in enumerate(records, 1):
                length = record["loop_length"]
                chain = " ➔ ".join(record["companies"])
                print(f"{i:<5} | {length:<5} | {chain}")
            
            print("-" * 60)

if __name__ == "__main__":
    detector = CircularOwnershipDetector()
    try:
        # [중요] 이 함수가 반드시 먼저 실행되어야 데이터가 들어갑니다!
        detector.prepare_sample_data()
        
        # 그 다음 탐색 실행
        detector.find_circular_loops()
    except Exception as e:
        print(f"오류 발생: {e}")
    finally:
        detector.close()