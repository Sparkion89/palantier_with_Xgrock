#chap7/ingest_etf_data.py
import os
import yfinance as yf
from datetime import datetime
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# Neo4j 드라이버 임포트 (설치 필요: pip install neo4j)
try:
    from neo4j import GraphDatabase
except ImportError:
    print("⚠️ Neo4j 라이브러리가 설치되지 않았습니다. 'pip install neo4j'를 실행하세요.")
    exit(1)

# 앞서 작성한 데이터 수집 모듈 임포트
try:
    from etf_ingestion import ETFScoutAgent
except ImportError:
    print("⚠️ etf_ingestion.py 파일을 찾을 수 없습니다. 같은 디렉토리에 있는지 확인하세요.")
    exit(1)

# Neo4j 연결 설정 (환경 변수 또는 하드코딩)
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
        수집된 데이터를 그래프에 적재합니다. MERGE 구문을 사용하여 멱등성을 보장합니다.
        """
        print(f"📥 [Ingestion] {data['ticker']} 노드 및 관계 데이터 적재 중...")

        # 1. ETF 노드 생성 및 Flow 속성 업데이트
        #    (aum 속성이 data 딕셔너리에 있어야 함)
        tx.run("""
            MERGE (e:ETF {ticker: $ticker})
            SET e.aum = $aum, 
                e.last_flow = $flow, 
                e.leverage = $leverage,
                e.updated_at = datetime()
        """, **data)
        
        # 2. 보유 종목 관계 연결 (UNWIND로 일괄 처리)
        #    보유 종목 리스트가 비어있으면 이 부분은 실행되어도 효과가 없음
        if data['holdings']:
            tx.run("""
                MATCH (e:ETF {ticker: $ticker})
                UNWIND $holdings as h
                MERGE (c:Company {ticker: h.symbol})
                MERGE (e)-[r:HOLDS]->(c)
                SET r.weight = h.weight,
                    r.last_updated = datetime()
            """, ticker=data['ticker'], holdings=data['holdings'])
            print(f"   ㄴ 보유 종목 {len(data['holdings'])}개 관계 연결 완료")
        else:
            print("   ㄴ ⚠️ 보유 종목(Holdings) 데이터가 없습니다. 관계 생성을 건너뜁니다.")

    # ---------------------------------------------------------
    # 7.6.2. 수급 압력 전파 (Propagation Query)
    # ---------------------------------------------------------
    def run_impact_analysis(self, tx):
        """
        ETF의 수문을 열었을 때, 각 수로(Stock)로 자금이 얼마나 흘러가는지 시뮬레이션합니다.
        """
        print("\n🌊 [Analysis] 자금 흐름 압력(Flow Pressure) 시뮬레이션 실행...")
        
        query = """
        // 1. 자금 유출입이 있는 모든 ETF를 찾고, 그들이 보유한 기업을 찾습니다.
        MATCH (e:ETF)-[r:HOLDS]->(c:Company)
        WHERE e.last_flow IS NOT NULL AND e.last_flow <> 0

        // 2. 각 연결선(Edge)을 통해 전달되는 충격량(Impact)을 계산합니다.
        // 공식: ETF Flow * 비중 * 레버리지
        WITH c, e, 
             e.last_flow * r.weight * coalesce(e.leverage, 1.0) AS impact_amount

        // 3. 기업별로 모든 ETF로부터 오는 충격량을 합산(Aggregation)합니다.
        // '중첩 효과(Overlapping Effect)'의 정량화
        WITH c, sum(impact_amount) AS total_flow_pressure, collect(e.ticker) as contributing_etfs

        // 4. 노이즈 제거: 충격량이 미미한($1M 미만) 경우는 제외합니다.
        // (데모를 위해 임계값을 낮추거나 주석 처리 가능)
        WHERE abs(total_flow_pressure) > 100000  // $100k for demo purpose

        // 5. 상대적 강도 계산 및 결과 반환
        // (주의: c.avg_daily_volume 등이 DB에 있어야 정확한 % 계산 가능. 없으면 0 처리)
        RETURN c.ticker AS Ticker, 
               coalesce(c.name, c.ticker) AS Name, 
               total_flow_pressure AS Net_Implied_Flow,
               // 일평균 거래대금(ADV) 대비 충격 강도 (%)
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
    # 1. 데이터 수집 에이전트 초기화
    agent = ETFScoutAgent()
    target_ticker = 'SOXL'
    
    print(f"🚀 [{target_ticker}] 데이터 수집 및 그래프 적재 시작")
    
    # 2. 데이터 패키지 가져오기 (API 호출)
    data_package = agent.get_etf_data_package(target_ticker)
    
    # [보정] 그래프 DB에 넣기 위해 AUM 정보 등 추가 계산
    try:
        ticker_obj = yf.Ticker(target_ticker)
        # fast_info 사용 권장
        shares = getattr(ticker_obj, 'fast_info', {}).get('shares_outstanding', 0)
        if shares == 0: shares = ticker_obj.info.get('sharesOutstanding', 0)
        
        price = data_package.get('nav', 
                    ticker_obj.history(period='1d')['Close'].iloc[-1] if 'nav' not in data_package else data_package['nav']
                )
        
        data_package['aum'] = shares * price
        
        # [데모용] Holdings가 비어있다면 가상 데이터 주입 (그래프 테스트용)
        if not data_package['holdings']:
            print("⚠️ Holdings 데이터가 비어있어 테스트용 가상 데이터를 주입합니다.")
            data_package['holdings'] = [
                {'symbol': 'NVDA', 'weight': 0.15}, # 엔비디아
                {'symbol': 'AMD', 'weight': 0.10},  # AMD
                {'symbol': 'AVGO', 'weight': 0.08}, # 브로드컴
                {'symbol': 'INTC', 'weight': 0.05}  # 인텔
            ]
            
    except Exception as e:
        print(f"❌ 데이터 보정 중 오류 발생: {e}")
        data_package['aum'] = 0

    # 3. Neo4j 적재 및 분석 실행
    graph_mgr = GraphManager(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    
    try:
        with graph_mgr.driver.session() as session:
            # 3.1 적재 (Write)
            session.write_transaction(graph_mgr.ingest_etf_data, data_package)
            
            # 3.2 분석 (Read)
            session.read_transaction(graph_mgr.run_impact_analysis)
    except Exception as e:
        print(f"\n❌ Neo4j 실행 오류: {e}")
        print("   (Neo4j 서버가 켜져 있는지, URI/계정 정보가 정확한지 확인하세요.)")
    finally:
        graph_mgr.close()