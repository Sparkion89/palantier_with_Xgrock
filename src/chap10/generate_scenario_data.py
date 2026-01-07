#chap10/generate_scenario_data.py
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

class SupplyChainScenarioGenerator:
    def __init__(self):
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def generate_renesas_shock_scenario(self):
        """
        [시나리오 설명]
        2021년 차량용 반도체 대란을 모티프로 한 시나리오입니다.
        'Naka Factory'의 화재가 전 세계 자동차 및 IT 공급망에 어떻게 확산되는지 보여줍니다.
        
        - Renesas (진원지)
        - Tier 1: Bosch (자동차 부품), Foxconn (전자 제조)
        - OEM: Tesla (치명적 타격), Apple (중간 타격), Toyota (상대적 방어)
        """
        print("🏗️ 'Renesas Shock' 시나리오 데이터 생성을 시작합니다...")

        # 기존 데이터 초기화 (깨끗한 환경에서 시작)
        clear_query = "MATCH (n) DETACH DELETE n"
        
        # 데이터 생성 쿼리
        create_query = """
        // 1. 핵심 시설 및 소유주 생성
        CREATE (renesas:Company {name: 'Renesas', sector: 'Semiconductor', ticker: '6723.T'})
        CREATE (naka:Facility {name: 'Naka Factory', location: 'Ibaraki, Japan'})
        CREATE (renesas)-[:OWNS]->(naka)

        // 2. Tier 1 공급사 (중간 전달자)
        CREATE (bosch:Company {name: 'Bosch', sector: 'Auto Parts'})
        CREATE (foxconn:Company {name: 'Foxconn', sector: 'Electronics'})
        CREATE (denso:Company {name: 'Denso', sector: 'Auto Parts'})
        CREATE (continental:Company {name: 'Continental', sector: 'Auto Parts'})

        // 3. 최종 OEM (피해 기업)
        CREATE (tesla:Company {name: 'Tesla', sector: 'Automotive', ticker: 'TSLA'})
        CREATE (apple:Company {name: 'Apple', sector: 'Technology', ticker: 'AAPL'})
        CREATE (toyota:Company {name: 'Toyota', sector: 'Automotive', ticker: 'TM'})
        CREATE (vw:Company {name: 'Volkswagen', sector: 'Automotive', ticker: 'VWAGY'})

        // ---------------------------------------------------------
        // 4. 공급망 연결 (핵심 로직: Criticality & Dependency)
        // ---------------------------------------------------------

        // [경로 A] Renesas -> Bosch -> Tesla (죽음의 경로: 대체 불가 & 고의존)
        // Renesas가 Bosch에게 'MCU' 공급 (매우 중요)
        CREATE (renesas)-[:SUPPLIES {
            item: 'MCU', 
            dependency: 0.9, 
            criticality: 'High'  // 증폭 계수 1.5배
        }]->(bosch)

        // Bosch가 Tesla에게 'ECU' 공급 (매우 중요)
        CREATE (bosch)-[:SUPPLIES {
            item: 'ECU', 
            dependency: 0.8, 
            criticality: 'High' 
        }]->(tesla)


        // [경로 B] Renesas -> Foxconn -> Apple (중간 타격)
        // Foxconn은 Renesas 외에도 대안이 조금 있음 (dependency 0.5)
        CREATE (renesas)-[:SUPPLIES {
            item: 'PMIC', 
            dependency: 0.5, 
            criticality: 'Medium' // 증폭 계수 0.8배 (완화)
        }]->(foxconn)

        // 하지만 Apple은 Foxconn 의존도가 높음
        CREATE (foxconn)-[:SUPPLIES {
            item: 'Logic Board', 
            dependency: 0.9, 
            criticality: 'High'
        }]->(apple)


        // [경로 C] Renesas -> Denso -> Toyota (잘 방어된 경로)
        // Toyota는 재고 관리를 잘해서 충격이 덜함
        CREATE (renesas)-[:SUPPLIES {
            item: 'MCU', 
            dependency: 0.6, 
            criticality: 'Medium'
        }]->(denso)

        CREATE (denso)-[:SUPPLIES {
            item: 'Module', 
            dependency: 0.7, 
            criticality: 'Low' // 일반 부품 취급
        }]->(toyota)
        
        
        // [경로 D] 복잡한 연쇄 (나비효과 테스트용: 4단계)
        // Renesas -> Continental -> VW
        CREATE (renesas)-[:SUPPLIES {dependency: 0.8, criticality: 'High'}]->(continental)
        CREATE (continental)-[:SUPPLIES {dependency: 0.8, criticality: 'High'}]->(vw)

        // 5. 경쟁 관계 (Hedge 전략용)
        CREATE (tesla)-[:COMPETES_WITH]->(toyota)
        CREATE (apple)-[:COMPETES_WITH]->(samsung:Company {name: 'Samsung', ticker: '005930.KS'})
        """

        with self.driver.session() as session:
            # 1. 초기화
            session.run(clear_query)
            print("🧹 기존 데이터베이스를 초기화했습니다.")
            
            # 2. 데이터 주입
            session.run(create_query)
            print("✅ 'Renesas Shock' 시나리오 데이터 주입 완료!")
            print("   - Nodes: Renesas, Bosch, Tesla, Apple, Toyota 등")
            print("   - Relationships: SUPPLIES (Criticality/Dependency 설정됨)")

if __name__ == "__main__":
    generator = SupplyChainScenarioGenerator()
    try:
        generator.generate_renesas_shock_scenario()
        print("\n🚀 이제 'blast_radius_analyzer.py'를 실행하여 결과를 확인해보세요!")
    finally:
        generator.close()