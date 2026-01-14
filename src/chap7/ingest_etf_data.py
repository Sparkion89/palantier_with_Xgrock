import os
import logging
import yfinance as yf
from datetime import datetime
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# [수정 1] 불필요한 Neo4j 경고 메시지 숨김 (로그 레벨 조정)
logging.getLogger("neo4j").setLevel(logging.ERROR)

# Neo4j 드라이버 임포트
try:
    from neo4j import GraphDatabase
except ImportError:
    print("⚠️ Neo4j 라이브러리가 설치되지 않았습니다. 'pip install neo4j'를 실행하세요.")
    exit(1)

# 데이터 수집 모듈 임포트
try:
    from etf_ingestion import ETFScoutAgent
except ImportError:
    print("⚠️ etf_ingestion.py 파일을 찾을 수 없습니다.")
    exit(1)

# Neo4j 연결 설정
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

class GraphManager:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    # ---------------------------------------------------------
    # 7.6.1. 그래프 적재 (Graph Ingestion)
    # ---------------------------------------------------------
    def ingest_etf_data(self, tx, data):
        """
        수집된 데이터를 그래프에 적재합니다.
        """
        print(f"📥 [Ingestion] {data['ticker']} 노드 및 관계 데이터 적재 중...")

        # 1. ETF 노드 생성
        tx.run("""
            MERGE (e:ETF {ticker: $ticker})
            SET e.aum = $aum, 
                e.last_flow = $flow, 
                e.leverage = $leverage,
                e.updated_at = datetime()
        """, **data)
        
        # 2. 보유 종목 관계 연결 및 [수정 2] 기초 데이터 보정
        # 분석 쿼리에서 last_price와 avg_daily_volume을 필요로 하므로,
        # 해당 속성이 없으면 데모용 기본값을 넣어주어 경고를 방지합니다.
        holdings = data.get('holdings', [])
        if holdings:
            tx.run("""
                MATCH (e:ETF {ticker: $ticker})
                UNWIND $holdings as h
                MERGE (c:Company {ticker: h.symbol})
                
                // [보정] 분석 시뮬레이션을 위해 가격/거래량 정보가 없으면 기본값 설정
                ON CREATE SET 
                    c.name = h.symbol,
                    c.last_price = 150.0,         // 데모용 가상 주가 ($150)
                    c.avg_daily_volume = 5000000  // 데모용 가상 거래량 (5M)
                
                MERGE (e)-[r:HOLDS]->(c)
                SET r.weight = h.weight,
                    r.last_updated = datetime()
            """, ticker=data['ticker'], holdings=holdings)
            print(f"   ㄴ 보유 종목 {len(holdings)}개 관계 연결 및 기초 데이터 보정 완료")
        else:
            print("   ㄴ ⚠️ 보유 종목(Holdings) 데이터가 없습니다. 관계 생성을 건너뜁니다.")

    # ---------------------------------------------------------
    # 7.6.2. 수급 압력 전파 (Propagation Query)
    # ---------------------------------------------------------
    def run_impact_analysis(self, tx):
        """
        ETF Flow Pressure 시뮬레이션
        """
        print("\n🌊 [Analysis] 자금 흐름 압력(Flow Pressure) 시뮬레이션 실행...")
        
        # [수정 3] 데이터가 없어도 쿼리가 죽지 않도록 안전장치(coalesce) 강화
        query = """
        MATCH (e:ETF)-[r:HOLDS]->(c:Company)
        WHERE e.last_flow IS NOT NULL AND e.last_flow <> 0
        WITH c, e, 
             e.last_flow * r.weight * coalesce(e.leverage, 1.0) AS impact_amount
        
        WITH c, sum(impact_amount) AS total_flow_pressure, collect(e.ticker) as contributing_etfs
        // 시뮬레이션 결과 확인을 위해 필터링 조건을 약간 완화 (100,000 -> 10,000)
        WHERE abs(total_flow_pressure) > 10000 
        
        RETURN c.ticker AS Ticker, 
               coalesce(c.name, c.ticker) AS Name, 
               total_flow_pressure AS Net_Implied_Flow,
               CASE WHEN c.avg_daily_volume IS NOT NULL AND c.last_price IS NOT NULL 
                    THEN (total_flow_pressure / (c.avg_daily_volume * c.last_price)) * 100 
                    ELSE 0.0 END AS Pressure_Intensity,
               contributing_etfs AS Source_ETFs
        ORDER BY abs(total_flow_pressure) DESC
        LIMIT 20
        """
        
        result = tx.run(query)
        records = list(result)
        
        if not records:
            print("   ㄴ ⚠️ 감지된 유의미한 수급 압력이 없습니다.")
            print("      (ETF의 Flow가 0이거나, 종목별 데이터가 부족할 수 있습니다)")
            return

        print(f"\n   📊 상위 {len(records)}개 수급 충격 감지 종목:")
        print(f"   {'Ticker':<8} | {'Net Flow Impact ($)':<22} | {'Intensity':<10} | {'Src ETFs'}")
        print("-" * 65)
        for record in records:
            ticker = record["Ticker"]
            flow = record["Net_Implied_Flow"]
            intensity = record["Pressure_Intensity"]
            sources = record["Source_ETFs"]
            
            # 보기 좋게 포맷팅
            flow_str = f"${flow:,.0f}"
            intensity_str = f"{intensity:.4f}%"
            
            print(f"   {ticker:<8} | {flow_str:<22} | {intensity_str:<10} | {sources}")

# ---------------------------------------------------------
# 메인 실행부
# ---------------------------------------------------------
if __name__ == "__main__":
    agent = ETFScoutAgent()
    target_ticker = 'SOXL'
    
    # 터미널 구분선 추가
    print("\n" + "="*60)
    print(f"🚀 [{target_ticker}] 데이터 수집 및 그래프 적재 시작")
    print("="*60)
    
    data_package = agent.get_etf_data_package(target_ticker)
    
    if 'holdings' not in data_package:
        data_package['holdings'] = []

    # [보정] AUM 및 Flow 계산
    try:
        ticker_obj = yf.Ticker(target_ticker)
        
        shares = getattr(ticker_obj, 'fast_info', {}).get('shares_outstanding', 0)
        if shares == 0:
            shares = ticker_obj.info.get('sharesOutstanding', 0)
        
        current_price = data_package.get('nav')
        if not current_price:
            hist = ticker_obj.history(period='1d')
            if not hist.empty:
                current_price = hist['Close'].iloc[-1]
            else:
                current_price = 10.0 # 기본값
        
        data_package['aum'] = shares * current_price
        
        # [중요] 시뮬레이션을 위해 강제로 Flow(자금 유입) 발생 시킴
        if not data_package.get('flow'):
            print("💡 테스트를 위해 강제 자금 유입(Flow) 데이터를 생성합니다: +$50,000,000")
            data_package['flow'] = 50000000.0 # 5천만 달러 유입 가정

        if not data_package['holdings']:
            print("⚠️ Holdings 데이터가 비어있어 테스트용 가상 데이터를 주입합니다.")
            data_package['holdings'] = [
                {'symbol': 'NVDA', 'weight': 0.15}, 
                {'symbol': 'AMD', 'weight': 0.10}, 
                {'symbol': 'AVGO', 'weight': 0.08}, 
                {'symbol': 'INTC', 'weight': 0.05} 
            ]
            
    except Exception as e:
        print(f"❌ 데이터 보정 중 오류 발생: {e}")
        data_package['aum'] = data_package.get('aum', 0)

    # 3. Neo4j 적재 및 분석 실행
    graph_mgr = GraphManager(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    
    try:
        with graph_mgr.driver.session() as session:
            session.execute_write(graph_mgr.ingest_etf_data, data_package)
            session.execute_read(graph_mgr.run_impact_analysis)
            
    except Exception as e:
        print(f"\n❌ Neo4j 실행 오류: {e}")
    finally:
        graph_mgr.close()
        print("\n✅ 작업 완료.\n")