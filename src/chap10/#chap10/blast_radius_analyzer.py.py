#chap10/blast_radius_analyzer.py
import os
import pandas as pd
from neo4j import GraphDatabase
from dotenv import load_dotenv

# 환경 변수 로드 (.env)
load_dotenv()

class BlastRadiusAnalyzer:
    def __init__(self):
        # Neo4j 연결 설정
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def calculate_impact(self, facility_name: str, event_severity: float):
            """
            특정 시설(Facility)의 장애가 공급망 하류로 미치는 파급력(Blast Radius)을 계산합니다.
            """
            cypher_query = """
            // 1. 이벤트 진원지 식별
            MATCH (source:Facility {name: $facility_name})<--(supplier:Company)

            // 2. 이벤트 노드 생성 (시각화용, 이미 존재하면 무시)
            MERGE (e:Event {id: 'simulated-event', type: 'Disruption'})
            ON CREATE SET e.severity = $event_severity
            
            // [수정됨] MERGE 시에는 반드시 관계 타입 [:HAS_EVENT] 등을 명시해야 함
            MERGE (source)-[:HAS_EVENT]->(e)

            // 3. 충격 전파 경로 추적 (최대 5단계, 중요 관계만)
            WITH supplier, $event_severity AS initial_shock
            MATCH path = (supplier)-[*1..5]->(downstream:Company)
            WHERE ALL(r IN relationships(path) WHERE r.criticality IN ['High', 'Medium'])

            // 4. 리스크 점수 누적 계산 (Reduce 함수)
            WITH downstream, path, initial_shock,
                reduce(score = initial_shock, r IN relationships(path) | 
                        score * r.dependency * (CASE r.criticality WHEN 'High' THEN 1.5 ELSE 0.8 END)) AS raw_impact

            // 5. 유의미한 충격 필터링
            WHERE raw_impact > 0.1

            // 6. 결과 반환
            RETURN downstream.name AS Ticker,
                downstream.sector AS Sector,
                length(path) AS Distance,
                raw_impact AS RiskScore,
                [n IN nodes(path) | n.name] AS SupplyChainPath
            ORDER BY raw_impact DESC
            LIMIT 20
            """
            
            # (이하 코드 동일)
            print(f"🌪️ 분석 시작: {facility_name} (Severity: {event_severity})")
            
            with self.driver.session() as session:
                result = session.run(cypher_query, 
                                    facility_name=facility_name, 
                                    event_severity=event_severity)
                
                data = [record.data() for record in result]
                return data
        
if __name__ == "__main__":
    analyzer = BlastRadiusAnalyzer()
    
    try:
        # 시나리오: 'Naka Factory'에서 심각도 1.0(화재) 발생 시
        impact_data = analyzer.calculate_impact(
            facility_name="Naka Factory", 
            event_severity=1.0
        )
        
        if impact_data:
            # Pandas를 사용하여 표 형태로 깔끔하게 출력
            df = pd.DataFrame(impact_data)
            
            # 가독성을 위해 RiskScore 소수점 정리
            df['RiskScore'] = df['RiskScore'].round(2)
            
            print("\n📊 [Supply Chain Blast Radius Report]")
            print("=" * 80)
            # 전체 컬럼이 잘리지 않도록 설정
            pd.set_option('display.max_columns', None)
            pd.set_option('display.width', 1000)
            pd.set_option('display.max_colwidth', 50)
            
            print(df)
            print("=" * 80)
            print(f"🚨 총 {len(df)}개 기업이 잠재적 위험군으로 식별되었습니다.")
        else:
            print("✅ 전파되는 위험이 감지되지 않았거나, 진원지 시설명을 확인해주세요.")
            
    finally:
        analyzer.close()