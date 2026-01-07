# chap10/execute_supply_chain_strategy.py
import pandas as pd

# 1. 포트폴리오 매니저 (가상 클래스)
class PortfolioManager:
    def __init__(self, cash):
        self.cash = cash

    def get_available_cash(self):
        return self.cash

# 2. 경쟁사 찾기 함수 (Graph DB 쿼리 시뮬레이션)
def get_competitor(ticker):
    """
    실제 환경에서는 Neo4j에 'MATCH (c:Company)-[:COMPETES_WITH]->(competitor)' 쿼리를 날립니다.
    여기서는 간단한 매핑 딕셔너리로 대체합니다.
    """
    competitor_map = {
        "TSLA": "RIVN",   # 테슬라 -> 리비안 (또는 도요타)
        "AAPL": "005930", # 애플 -> 삼성전자
        "NVDA": "AMD"     # 엔비디아 -> AMD
    }
    return competitor_map.get(ticker)

# 3. 핵심 전략 실행 함수
def execute_supply_chain_strategy(risk_report, portfolio_manager):
    orders = []
    base_capital = portfolio_manager.get_available_cash()
    
    print(f"💰 운용 가능 자본: ${base_capital:,.2f}")
    print("-" * 60)

    for item in risk_report:
        ticker = item['ticker']
        score = item['risk_score']
        path = item['path']
        
        # ---------------------------------------------------------
        # [Step 1] 확신도(RiskScore)에 따른 동적 포지션 사이징
        # ---------------------------------------------------------
        # 그래프 연결성이 확실할수록(Score가 높을수록) 더 많은 자본 투입
        # 예: Score 0.85 -> 자본의 4.25% 투입
        position_size = base_capital * score * 0.05 
        
        # ---------------------------------------------------------
        # [Step 2] 숏(Short) 시그널 생성 - 피해 기업 매도
        # ---------------------------------------------------------
        if score > 0.6: # 진입 임계값
            print(f"📉 [SHORT] {ticker} (RiskScore: {score:.2f}) - 공급망 충격 감지")
            orders.append({
                "action": "SELL_SHORT",
                "ticker": ticker,
                "amount": position_size,
                "reason": f"Supply Chain Shock: {path[-1]} Disruption"
            })
            
            # -----------------------------------------------------
            # [Step 3] 헷지(Hedge) - 경쟁사 매수 로직 (Pair Trading)
            # -----------------------------------------------------
            # 논리: 피해 기업(Victim)이 멈추면, 경쟁사(Substitute)가 반사이익을 얻음
            competitor = get_competitor(ticker)
            
            if competitor:
                # 헷지 비율은 숏 금액의 50%로 설정 (안정성 추구)
                hedge_amount = position_size * 0.5
                print(f"   ↳ 🛡️ [HEDGE/LONG] {competitor} (Amount: ${hedge_amount:,.2f})")
                
                orders.append({
                    "action": "BUY_LONG",
                    "ticker": competitor,
                    "amount": hedge_amount,
                    "reason": f"Hedge against {ticker} shock"
                })
            else:
                print(f"   ↳ ⚠️ 적절한 경쟁사를 찾지 못해 헷지 생략")

    return orders

# ---------------------------------------------------------
# [실행부] 독자가 직접 돌려볼 수 있는 영역
# ---------------------------------------------------------
if __name__ == "__main__":
    # 상황 가정: 르네사스 공장 화재로 인해 테슬라와 애플의 공급망 위험도가 치솟음
    mock_risk_report = [
        {
            "ticker": "TSLA", 
            "risk_score": 0.88, 
            "path": ["Renesas", "Bosch", "Tesla"]
        },
        {
            "ticker": "AAPL", 
            "risk_score": 0.75, 
            "path": ["Renesas", "Foxconn", "Apple"]
        },
        {
            "ticker": "MSFT", 
            "risk_score": 0.15, # 위험도 낮음 -> 거래 안 함
            "path": [] 
        }
    ]

    # 자산 관리자 생성 (현금 100만 달러)
    pm = PortfolioManager(cash=1000000)

    # 전략 실행
    final_orders = execute_supply_chain_strategy(mock_risk_report, pm)

    # 결과 출력
    print("-" * 60)
    print(f"📋 최종 주문 생성 결과 ({len(final_orders)}건):")
    df_orders = pd.DataFrame(final_orders)
    if not df_orders.empty:
        print(df_orders[['action', 'ticker', 'amount', 'reason']])
    else:
        print("주문 없음")