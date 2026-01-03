# chap7/ingest_etf_data.py
import os
import yfinance as yf
from datetime import datetime
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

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
    # etf_ingestion 파일이 없거나 클래스 이름이 다를 경우를 대비
    print("⚠️ etf_ingestion.py 파일을 찾을 수 없습니다. 같은 디렉토리에 있는지 확인하세요.")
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
        
        # 2. 보유 종목 관계 연결
        holdings = data.get('holdings', [])
        if holdings:
            tx.run("""
                MATCH (e:ETF {ticker: $ticker})
                UNWIND $holdings as h
                MERGE (c:Company {ticker: h.symbol})
                MERGE (e)-[r:HOLDS]->(c)
                SET r.weight = h.weight,
                    r.last_updated = datetime()
            """, ticker=data['ticker'], holdings=holdings)
            print(f"   ㄴ 보유 종목 {len(holdings)}개 관계 연결 완료")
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
        
        query = """
        MATCH (e:ETF)-[r:HOLDS]->(c:Company)
        WHERE e.last_flow IS NOT NULL AND e.last_flow <> 0
        WITH c, e, 
             e.last_flow * r.weight * coalesce(e.leverage, 1.0) AS impact_amount
        WITH c, sum(impact_amount) AS total_flow_pressure, collect(e.ticker) as contributing_etfs
        WHERE abs(total_flow_pressure) > 100000 
        RETURN c.ticker AS Ticker, 
               coalesce(c.name, c.ticker) AS Name, 
               total_flow_pressure AS Net_Implied_Flow,
               CASE WHEN c.avg_daily_volume IS NOT NULL AND c.last_price IS NOT NULL 
                    THEN (total_flow_pressure / (c.avg_daily_volume * c.last_price)) * 100 
                    ELSE 0 END AS Pressure_Intensity,
               contributing_etfs AS Source_ETFs
        ORDER BY abs(total_flow_pressure) DESC
        LIMIT 20
        """
        
        result = tx.run(query)
        records = list(result)
        
        if not records:
            print("   ㄴ 감지된 유의미한 수급 압력이 없습니다.")
            return

        print(f"\n   📊 상위 {len(records)}개 수급 충격 감지 종목:")
        print(f"   {'Ticker':<8} | {'Net Flow Impact ($)':<20} | {'Src ETFs'}")
        print("-" * 50)
        for record in records:
            ticker = record["Ticker"]
            flow = record["Net_Implied_Flow"]
            sources = record["Source_ETFs"]
            print(f"   {ticker:<8} | ${flow:,.2f}".ljust(31) + f" | {sources}")

# ---------------------------------------------------------
# 메인 실행부
# ---------------------------------------------------------
if __name__ == "__main__":
    agent = ETFScoutAgent()
    target_ticker = 'SOXL'
    
    print(f"🚀 [{target_ticker}] 데이터 수집 및 그래프 적재 시작")
    
    # 2. 데이터 패키지 가져오기
    data_package = agent.get_etf_data_package(target_ticker)
    
    # [수정 1] holdings 키가 없을 경우를 대비해 빈 리스트로 초기화
    if 'holdings' not in data_package:
        data_package['holdings'] = []

    # [보정] AUM 계산 및 가상 데이터 주입
    try:
        ticker_obj = yf.Ticker(target_ticker)
        
        # 주식 수 가져오기 (안전하게 처리)
        shares = getattr(ticker_obj, 'fast_info', {}).get('shares_outstanding', 0)
        if shares == 0:
            shares = ticker_obj.info.get('sharesOutstanding', 0)
        
        # NAV/가격 가져오기
        current_price = data_package.get('nav')
        if not current_price:
            hist = ticker_obj.history(period='1d')
            if not hist.empty:
                current_price = hist['Close'].iloc[-1]
            else:
                current_price = 0
        
        data_package['aum'] = shares * current_price
        
        # [데모용] Holdings가 비어있다면 가상 데이터 주입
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
        # 오류가 나도 실행은 되도록 기본값 설정
        data_package['aum'] = data_package.get('aum', 0)

    # 3. Neo4j 적재 및 분석 실행
    graph_mgr = GraphManager(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    
    try:
        with graph_mgr.driver.session() as session:
            # [수정 2] Neo4j Driver v5 호환성 업데이트
            # write_transaction -> execute_write
            session.execute_write(graph_mgr.ingest_etf_data, data_package)
            
            # read_transaction -> execute_read
            session.execute_read(graph_mgr.run_impact_analysis)
            
    except Exception as e:
        print(f"\n❌ Neo4j 실행 오류: {e}")
        print("   (Neo4j 서버가 켜져 있는지, URI/계정 정보가 정확한지 확인하세요.)")
    finally:
        graph_mgr.close()