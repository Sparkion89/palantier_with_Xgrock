#chap7/flow_impact_analyzer.py
import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

# 환경 변수 로드 (.env 파일 필요)
load_dotenv()

class FlowImpactAnalyzer:
    """
    ETF 자금 흐름이 개별 종목에 미치는 수급 압력(Flow Pressure)을 분석하는 엔진
    """
    def __init__(self):
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD")
        
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def run_propagation_analysis(self, min_pressure_threshold=100000):
        """
        [핵심 기능] 수급 압력 전파 시뮬레이션
        ETF Flow -> Stock Impact로 이어지는 낙수 효과를 계산합니다.
        
        Args:
            min_pressure_threshold (int): 노이즈 제거를 위한 최소 충격량 금액 ($100k)
        """
        print(f"\n🌊 [Simulation] ETF 수급 압력 전파 분석 시작 (최소 임계값: ${min_pressure_threshold:,})")

        # ---------------------------------------------------------
        # Cypher Query: ETF Flow Propagation & Impact Analysis
        # ---------------------------------------------------------
        query = """
        // 1. 자금 유출입이 있는 모든 ETF와 그들이 보유한 기업(수로) 탐색
        MATCH (e:ETF)-[r:HOLDS]->(c:Company)
        WHERE e.last_flow IS NOT NULL AND e.last_flow <> 0

        // 2. 각 연결선(Edge)을 통해 전달되는 충격량(Impact) 계산
        // 공식: ETF Flow * 비중 * 레버리지 (레버리지 미기재 시 1배 적용)
        WITH c, e, 
             e.last_flow * r.weight * coalesce(e.leverage, 1.0) AS impact_amount

        // 3. 기업별로 모든 ETF로부터 오는 충격량을 합산 (중첩 효과 정량화)
        WITH c, sum(impact_amount) AS total_flow_pressure, collect(e.ticker) as contributing_etfs

        // 4. 노이즈 제거: 충격량이 미미한 경우는 제외
        WHERE abs(total_flow_pressure) > $threshold

        // 5. 상대적 강도(Pressure Intensity) 계산 및 결과 반환
        RETURN c.ticker AS Ticker, 
               coalesce(c.name, c.ticker) AS Name, 
               total_flow_pressure AS Net_Implied_Flow,
               
               // 일평균 거래대금(ADV) 대비 충격 강도 (%) - 데이터 존재 시 계산
               CASE WHEN c.avg_daily_volume IS NOT NULL AND c.last_price IS NOT NULL 
                    THEN (total_flow_pressure / (c.avg_daily_volume * c.last_price)) * 100 
                    ELSE 0.0 END AS Pressure_Intensity,
               
               contributing_etfs AS Source_ETFs
               
        ORDER BY abs(total_flow_pressure) DESC
        LIMIT 20
        """

        try:
            with self.driver.session() as session:
                result = session.run(query, threshold=min_pressure_threshold)
                records = list(result)
                
                self._print_analysis_results(records)

        except Exception as e:
            print(f"❌ 쿼리 실행 중 오류 발생: {e}")

    def _print_analysis_results(self, records):
        """
        분석 결과를 가독성 있게 출력하는 헬퍼 함수
        """
        if not records:
            print("   ㄴ ⚠️ 유의미한 수급 압력이 감지되지 않았습니다. (데이터가 부족하거나 Flow가 0일 수 있음)")
            return

        print("\n📊 [Top 20] ETF 수급 충격 상위 종목")
        print("=" * 100)
        # 헤더 출력
        print(f"{'Ticker':<8} | {'Name':<15} | {'Net Impact ($)':<18} | {'Intensity':<10} | {'Source ETFs (Major)'}")
        print("-" * 100)

        for record in records:
            ticker = record["Ticker"]
            name = record["Name"][:14] # 이름이 길면 자름
            net_flow = record["Net_Implied_Flow"]
            intensity = record["Pressure_Intensity"]
            sources = record["Source_ETFs"]

            # 포맷팅
            flow_str = f"${net_flow:,.0f}"
            intensity_str = f"{intensity:.2f}%"
            
            # 긍정적(매수) / 부정적(매도) 흐름에 따른 화살표 표시
            direction = "🔺" if net_flow > 0 else "🔻"
            
            # 소스 ETF가 너무 많으면 일부만 표시
            sources_str = str(sources[:5]) + ("..." if len(sources) > 5 else "")

            print(f"{ticker:<8} | {name:<15} | {direction} {flow_str:<15} | {intensity_str:<10} | {sources_str}")
        
        print("=" * 100)
        print("💡 Insight: 'Intensity'가 높을수록(예: >10%) 주가 변동성이 커질 확률이 높습니다.")

# ---------------------------------------------------------
# 실행부
# ---------------------------------------------------------
if __name__ == "__main__":
    analyzer = FlowImpactAnalyzer()
    
    # 분석 실행 (임계값 $100k 설정)
    analyzer.run_propagation_analysis(min_pressure_threshold=100000)
    
    analyzer.close()