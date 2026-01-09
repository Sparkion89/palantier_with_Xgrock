#/chap12/macro_ontology_engine.py
import os
import pandas as pd
from datetime import datetime
from neo4j import GraphDatabase
from fredapi import Fred
from dotenv import load_dotenv

# 환경 변수 로드 (API 키 및 DB 접속 정보)
load_dotenv()

class MacroOntologyEngine:
    """
    매크로 변수를 수집하고 그래프 상의 기업들에게 미치는 비대칭적 충격을 계산하는 엔진.
    하이브리드 소버린 AI 아키텍처의 'Reasoning Core' 역할을 수행한다.
    """
    def __init__(self):
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.auth = (os.getenv("NEO4J_USERNAME", "neo4j"), os.getenv("NEO4J_PASSWORD"))
        self.driver = GraphDatabase.driver(self.uri, auth=self.auth)
        self.fred = Fred(api_key=os.getenv("FRED_API_KEY"))
        
        self.macro_map = {
            'DGS10': 'US_10Y_Treasury',
            'DCOILWTICO': 'WTI_Crude_Oil',
            'DEXKOUS': 'USD_KRW_Exchange',
            'T10Y2Y': 'Yield_Curve_Spread',
            'CPIAUCSL': 'US_CPI'
        }

    def close(self):
        self.driver.close()

    def ingest_macro_data(self):
        print("📡 Fetching Macro Data from FRED...")
        with self.driver.session() as session:
            for series_id, node_name in self.macro_map.items():
                try:
                    data = self.fred.get_series(series_id, limit=1).sort_index(ascending=False)
                    if data.empty:
                        print(f"   ⚠️ No data found for {node_name}")
                        continue
                        
                    current_value = float(data.iloc[0]) # .iloc[0]으로 수정 (값 추출)
                    date_str = data.index[0].strftime('%Y-%m-%d')
                    
                    print(f"   -> {node_name}: {current_value} ({date_str})")
                    
                    query = """
                    MERGE (m:MacroFactor {name: $name})
                    SET m.current_value = $value, 
                        m.last_updated = $date,
                        m.source = 'FRED'
                    MERGE (v:DailyValue {value: $value, date: $date, macro_name: $name})
                    MERGE (m)-[:HAS_HISTORY]->(v) 
                    """
                    # 관계명을 [:HAS_HISTORY]로 명시
                    session.run(query, name=node_name, value=current_value, date=date_str)
                    
                except Exception as e:
                    print(f"   ⚠️ Error fetching {node_name}: {e}")

    def simulate_impact(self, macro_name, change_percent):
        print(f"\n🌪️ Simulating Impact: {macro_name} rises by {change_percent*100}%")
        
        cypher_query = """
        MATCH (m:MacroFactor {name: $macro_name})
        
        // 1. 산업(Sector) 레벨의 충격 전파 탐색
        MATCH (m)-[r]->(s:Sector)
        // [수정] 관계 타입 리스트를 명시적으로 지정
        WHERE type(r) IN ['INCREASES_COST', 'INCREASES_MARGIN', 'DECREASES_DEMAND']
        
        // 2. 기업(Company) 레벨의 노출도 확인
        MATCH (s)<-[:BELONGS_TO]-(c:Company)
        
        // 3. 기업의 헤지(Hedge) 상태 확인
        OPTIONAL MATCH (c)-[h:HEDGES]->(m)
        
        // 4. 충격 계수 계산
        WITH c, s, type(r) as channel, r.sensitivity as sensitivity, 
             coalesce(h.ratio, 0.0) as hedge_ratio, $change_pct as delta
        
        WITH c, s, channel, hedge_ratio,
             (CASE 
                WHEN channel = 'INCREASES_COST' THEN -1 
                WHEN channel = 'DECREASES_DEMAND' THEN -1
                ELSE 1 
              END) * (delta * sensitivity * (1 - hedge_ratio)) * 100 as impact_score
             
        WHERE abs(impact_score) > 0.5
        RETURN c.name as Company, s.name as Sector, channel as Channel, 
               hedge_ratio as Hedge, impact_score as Score
        ORDER BY impact_score ASC
        """
        
        with self.driver.session() as session:
            result = session.run(cypher_query, macro_name=macro_name, change_pct=change_percent)
            
            print(f"\n| {'Company':<20} | {'Sector':<15} | {'Channel':<15} | {'Hedge':<5} | {'Score':<5} |")
            print("|" + "-"*22 + "|" + "-"*17 + "|" + "-"*17 + "|" + "-"*7 + "|" + "-"*7 + "|")
            for record in result:
                print(f"| {record['Company']:<20} | {record['Sector']:<15} | {record['Channel']:<15} | {record['Hedge']:<5.1f} | {record['Score']:>5.2f} |")

    def add_ontology_relationship(self):
        """
        [수정됨] MERGE 문에 구체적인 관계 타입(Relationship Type)과 속성(Property)을 부여함
        """
        with self.driver.session() as session:
            print("⚙️ Configuring Macro Ontology Schema...")
            
            setup_query = """
            MERGE (oil:MacroFactor {name: 'WTI_Crude_Oil'})
            MERGE (rates:MacroFactor {name: 'US_10Y_Treasury'})
            
            MERGE (air:Sector {name: 'Airlines'})
            MERGE (ref:Sector {name: 'Refinery'})
            MERGE (tech:Sector {name: 'Technology'})
            
            // 1. 산업별 민감도 설정 (관계명: INCREASES_COST, INCREASES_MARGIN 등)
            // 유가 -> 항공: 비용 증가 (민감도 0.4)
            MERGE (oil)-[:INCREASES_COST {sensitivity: 0.4}]->(air)
            
            // 유가 -> 정유: 마진 증가 (민감도 0.6)
            MERGE (oil)-[:INCREASES_MARGIN {sensitivity: 0.6}]->(ref)
            
            // 금리 -> 기술주: 비용 증가/수요 감소 (민감도 0.5)
            MERGE (rates)-[:INCREASES_COST {sensitivity: 0.5}]->(tech)
            
            // 2. 기업 소속 정보 설정 (관계명: BELONGS_TO)
            MERGE (korean_air:Company {name: 'Korean Air'})-[:BELONGS_TO]->(air)
            MERGE (s_oil:Company {name: 'S-Oil'})-[:BELONGS_TO]->(ref)
            MERGE (samsung:Company {name: 'Samsung Elec'})-[:BELONGS_TO]->(tech)
            
            // 3. 헤지 정보 설정 (관계명: HEDGES)
            // 대한항공 -> 유가: 30% 헤지
            MERGE (korean_air)-[:HEDGES {ratio: 0.3}]->(oil)
            """
            session.run(setup_query)
            print("   -> Ontology relationships established.")

if __name__ == "__main__":
    engine = MacroOntologyEngine()
    try:
        engine.add_ontology_relationship()
        engine.ingest_macro_data()
        engine.simulate_impact('WTI_Crude_Oil', 0.20)
    finally:
        engine.close()