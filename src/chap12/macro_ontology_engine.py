#chap12/macro_ontology_engine.py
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
        # 1. Neo4j 연결 (The Fortress: 로컬 지식 저장소)
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.auth = (os.getenv("NEO4J_USERNAME", "neo4j"), os.getenv("NEO4J_PASSWORD"))
        self.driver = GraphDatabase.driver(self.uri, auth=self.auth)
        
        # 2. 데이터 소스 연결 (The Scout: 외부 데이터 수집)
        # FRED API를 통해 공신력 있는 매크로 정형 데이터를 수집한다.
        self.fred = Fred(api_key=os.getenv("FRED_API_KEY"))
        
        # 3. 매크로 변수 매핑 (FRED Series ID -> Ontology Node Name)
        # 엑셀과 달리, 여기서는 변수의 ID를 명시적인 의미를 가진 이름으로 매핑한다.
        self.macro_map = {
            'DGS10': 'US_10Y_Treasury',      # 금리 (Valuation Channel의 핵심)
            'DCOILWTICO': 'WTI_Crude_Oil',   # 유가 (Cost Channel의 핵심)
            'DEXKOUS': 'USD_KRW_Exchange',   # 환율 (Balance Sheet Channel의 핵심)
            'T10Y2Y': 'Yield_Curve_Spread',  # 경기 선행 지표 (Recession Predictor)
            'CPIAUCSL': 'US_CPI'             # 인플레이션 지표
        }

    def close(self):
        self.driver.close()

    def ingest_macro_data(self):
        """
        외부(FRED)에서 최신 매크로 데이터를 수집하여 그래프에 업데이트한다.
        단순한 값의 업데이트가 아니라, 시계열(Time-Tree) 구조를 형성하여 과거의 추세를 보존한다.
        """
        print("📡 Fetching Macro Data from FRED...")
        
        with self.driver.session() as session:
            for series_id, node_name in self.macro_map.items():
                try:
                    # 최신 데이터 1건 조회
                    data = self.fred.get_series(series_id, limit=1).sort_index(ascending=False)
                    if data.empty:
                        print(f"   ⚠️ No data found for {node_name}")
                        continue
                        
                    current_value = float(data.iloc)
                    date_str = data.index.strftime('%Y-%m-%d')
                    
                    print(f"   -> {node_name}: {current_value} ({date_str})")
                    
                    # 그래프에 MacroFactor 노드 업데이트 (MERGE)
                    # 시계열 기록을 위해 (:DailyValue) 노드를 별도로 연결하는 패턴 사용
                    query = """
                    MERGE (m:MacroFactor {name: $name})
                    SET m.current_value = $value, 
                        m.last_updated = $date,
                        m.source = 'FRED'
                    
                    // 시계열 히스토리 노드 생성 (Time-Tree 패턴)
                    // 과거 데이터는 별도의 노드로 분리하여 메인 노드의 가벼움을 유지한다.
                    MERGE (v:DailyValue {value: $value, date: $date, macro_name: $name})
                    MERGE (m)-->(v)
                    """
                    session.run(query, name=node_name, value=current_value, date=date_str)
                    
                except Exception as e:
                    print(f"   ⚠️ Error fetching {node_name}: {e}")

    def simulate_impact(self, macro_name, change_percent):
        """
        특정 매크로 변수의 변화가 기업에 미치는 충격 시뮬레이션
        이것이 바로 '매크로 온톨로지'의 핵심 기능이다. 
        단순 상관관계가 아닌, 비용/마진/헤지/탄력성 속성을 복합적으로 계산한다.
        
        Args:
            macro_name (str): 시뮬레이션 대상 변수 (예: 'WTI_Crude_Oil')
            change_percent (float): 변화율 (예: 0.10은 10% 상승)
        """
        print(f"\n🌪️ Simulating Impact: {macro_name} rises by {change_percent*100}%")
        
        # Cypher 쿼리: 전파 경로(Propagation Path) 탐색 및 충격 계산
        # 이 쿼리는 '매크로 -> 산업 -> 기업'으로 이어지는 충격을 계산하며,
        # 기업의 개별적인 헤지 포지션(Hedge Position)을 반영하여 최종 리스크를 산출한다.
        cypher_query = """
        MATCH (m:MacroFactor {name: $macro_name})
        
        // 1. 산업(Sector) 레벨의 충격 전파 탐색
        // 
        // - INCREASES_COST: 비용 증가 요인 (Negative Impact)
        // - INCREASES_MARGIN: 이익 증가 요인 (Positive Impact)
        // - DECREASES_DEMAND: 수요 감소 요인 (Negative Impact)
        MATCH (m)-[r]->(s:Sector)
        WHERE type(r) IN
        
        // 2. 기업(Company) 레벨의 노출도 확인
        MATCH (s)<--(c:Company)
        
        // 3. 기업의 헤지(Hedge) 상태 확인 (옵션 매칭)
        // 기업이 해당 매크로 변수에 대해 헤지 포지션을 가지고 있다면 충격 완화
        OPTIONAL MATCH (c)-->(m)
        
        // 4. 충격 계수 계산 (Impact Score Calculation)
        // r.sensitivity: 산업의 매크로 민감도 (0.0 ~ 1.0)
        // h.ratio: 기업의 헤지 비율 (0.0 ~ 1.0, 없으면 0)
        WITH c, s, type(r) as channel, r.sensitivity as sensitivity, 
             coalesce(h.ratio, 0.0) as hedge_ratio, $change_pct as delta
        
        // 순수 충격량 계산 로직:
        // Impact = Delta * Sensitivity * (1 - Hedge Ratio)
        // 비용/수요감소 채널이면 (-), 마진증가 채널이면 (+)
        WITH c, s, channel, hedge_ratio,
             (CASE 
                WHEN channel = 'INCREASES_COST' THEN -1 
                WHEN channel = 'DECREASES_DEMAND' THEN -1
                ELSE 1 
              END) * 
             (delta * sensitivity * (1 - hedge_ratio)) * 100 as impact_score
             
        // 5. 결과 필터링 및 정렬
        // 의미 있는 충격(절대값 0.5 이상)만 필터링하여 노이즈 제거
        WHERE abs(impact_score) > 0.5
        RETURN c.name as Company, s.name as Sector, channel as Channel, 
               hedge_ratio as Hedge, impact_score as Score
        ORDER BY impact_score ASC
        """
        
        with self.driver.session() as session:
            result = session.run(cypher_query, macro_name=macro_name, change_pct=change_percent)
            
            # 결과 출력 (Markdown Table 형식으로 리포트 생성)
            print(f"\n| {'Company':<20} | {'Sector':<15} | {'Channel':<15} | {'Hedge':<5} | {'Score':<5} |")
            print("|" + "-"*22 + "|" + "-"*17 + "|" + "-"*17 + "|" + "-"*7 + "|" + "-"*7 + "|")
            for record in result:
                print(f"| {record['Company']:<20} | {record:<15} | {record['Channel']:<15} | {record['Hedge']:<5.1f} | {record:>5.2f} |")

    def add_ontology_relationship(self):
        """
        데모를 위한 온톨로지 관계 설정 (Schema Injection)
        실제 시스템에서는 Grok이 뉴스를 읽고 이 관계를 자동으로 구축하거나,
        전문가가 사전에 정의한 지식 베이스를 로드한다.
        """
        with self.driver.session() as session:
            print("⚙️ Configuring Macro Ontology Schema...")
            
            # 예시: 유가(WTI) -> 항공(비용 증가), 정유(마진 증가)
            setup_query = """
            MERGE (oil:MacroFactor {name: 'WTI_Crude_Oil'})
            MERGE (rates:MacroFactor {name: 'US_10Y_Treasury'})
            
            MERGE (air:Sector {name: 'Airlines'})
            MERGE (ref:Sector {name: 'Refinery'})
            MERGE (tech:Sector {name: 'Technology'})
            
            // 산업별 민감도 설정 (Econometric models 기반)
            MERGE (oil)-->(air)
            MERGE (oil)-->(ref)
            MERGE (rates)-->(tech) // 기술주는 금리에 민감
            
            // 기업 및 헤지 정보 설정
            MERGE (korean_air:Company {name: 'Korean Air'})-->(air)
            MERGE (s_oil:Company {name: 'S-Oil'})-->(ref)
            MERGE (samsung:Company {name: 'Samsung Elec'})-->(tech)
            
            // 대한항공은 유가 헤지를 30% 하고 있다고 가정 (DART 주석사항 반영)
            MERGE (korean_air)-->(oil)
            """
            session.run(setup_query)
            print("   -> Ontology relationships established.")

if __name__ == "__main__":
    engine = MacroOntologyEngine()
    try:
        # 0. 초기 설정 (데모용 스키마 및 데이터 주입)
        engine.add_ontology_relationship()
        
        # 1. 데이터 수집 (Scout)
        engine.ingest_macro_data()
        
        # 2. 시뮬레이션 (Reasoning)
        # 시나리오 A: 유가가 20% 급등한다면? (공급망 충격)
        engine.simulate_impact('WTI_Crude_Oil', 0.20)
        
        # 시나리오 B: 금리가 50bp(0.5%) 상승한다면? (긴축 충격)
        # 금리의 경우 change_percent는 bp 단위가 아닌 절대값 변화율로 해석할 수도 있으나,
        # 여기서는 모델의 단순화를 위해 상대적 변화율로 가정한다.
        # 실제로는 basis point 로직을 적용해야 한다.
        # engine.simulate_impact('US_10Y_Treasury', 0.05) 
        
    finally:
        engine.close()
