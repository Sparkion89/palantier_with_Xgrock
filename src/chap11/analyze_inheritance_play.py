#chap11/analyze_inheritance_play.py
import pandas as pd

# -----------------------------------------------------------
# 1. 가상 데이터 및 환경 설정 (Mocking Graph Database & Market Data)
# -----------------------------------------------------------

# 가상의 재벌 그룹 데이터 (그래프 DB에서 가져왔다고 가정)
# 시나리오: K-그룹 총수 일가의 상속 이슈 발생
mock_graph_data = {
    "family_members": ["Chairman_Kim", "Son_Kim", "Daughter_Kim"],
    "holdings": {
        "Chairman_Kim": [
            # Case 1: 지분율 높고 현금 많음 (Target: 지주사 격인 물산)
            {"ticker": "028260", "name": "K-물산", "stake": 0.31, "cash_reserves": 2_500_000_000, "current_price": 120000},
            # Case 2: 지분율은 높으나 현금이 부족함
            {"ticker": "005930", "name": "K-전자", "stake": 0.04, "cash_reserves": 50_000_000_000, "current_price": 70000},
            # Case 3: 현금은 많으나 지분율이 낮음 (배당 효율 떨어짐)
            {"ticker": "035420", "name": "K-생명", "stake": 0.15, "cash_reserves": 1_200_000_000, "current_price": 65000}
        ]
    }
}

# -----------------------------------------------------------
# 2. 헬퍼 함수 구현 (원본 코드에서 정의되지 않은 함수들 구현)
# -----------------------------------------------------------

def get_holdings_from_graph(person_name):
    """
    그래프 DB에서 특정 인물이 보유한 주식 목록을 가져오는 함수 시뮬레이션
    """
    return mock_graph_data["holdings"].get(person_name, [])

def calculate_required_dividend(inheritance_tax_est, stake):
    """
    상속세를 납부하기 위해 필요한 배당수익률 역산
    (단순화: 5년 연부연납 가정, 연간 필요 세액을 지분율로 나누어 필요 총 배당금 산출)
    """
    annual_tax_payment = inheritance_tax_est / 5  # 5년 분할 납부
    
    # 대주주가 받아야 할 연간 배당금 = 연간 세금 (다른 소득 제외 가정)
    # 기업 전체 필요 배당 총액 = 대주주 필요 배당금 / 지분율
    required_total_payout = annual_tax_payment / stake
    
    # (시뮬레이션용 단순화) 예상 배당수익률(%) 리턴 (3% ~ 10% 사이로 가정)
    # 실제로는 시가총액 대비 계산해야 하지만, 로직 흐름을 위해 stake에 따른 가중치로 모의 계산
    estimated_yield = round((required_total_payout / 1_000_000_000) * 0.5, 2) 
    
    # 현실적인 범위로 조정 (최소 3%, 최대 15% 캡)
    return max(3.0, min(estimated_yield, 15.0))

def calculate_target_price_by_dividend_model(expected_yield_percent):
    """
    배당할인모형(DDM) 등을 활용한 목표주가 산출 시뮬레이션
    단순화: 예상 배당수익률이 높을수록 목표가 상향 (현재가의 1.2배 ~ 1.5배)
    """
    upside_potential = 1.0 + (expected_yield_percent / 20.0) # 배당률의 5%당 10% 상승 여력 가정
    return f"현재가 대비 {round((upside_potential - 1)*100, 1)}% 상향"

# -----------------------------------------------------------
# 3. 메인 로직 (제공해주신 코드)
# -----------------------------------------------------------

def analyze_inheritance_play(family_nodes, inheritance_tax_est):
    """
    상속세 재원 마련을 위한 고배당 가능성 종목 발굴
    """
    candidates = []
    
    print(f"[*] 분석 시작: 예상 상속세 {inheritance_tax_est/1_000_000_000}억 달러 (약 {inheritance_tax_est/1_000_000_000 * 1300}조 원)")
    print("-" * 60)

    for person in family_nodes:
        # 대주주가 보유한 기업들 조회 (Graph Traversal)
        holdings = get_holdings_from_graph(person)
        
        for company in holdings:
            print(f"검토 중: {company['name']} (지분율: {company['stake']*100}%, 현금: ${company['cash_reserves']/1_000_000:,.0f}M)")
            
            # 필터링 조건:
            # 1. 대주주 지분율이 높아 배당의 수혜가 집중되는가? (20% 이상)
            # 2. 기업이 배당을 줄 만큼 현금이 충분한가? (10억 달러 이상 -> 약 1.3조 원)
            if company['stake'] >= 0.20 and company['cash_reserves'] > 1_000_000_000:
                
                expected_dividend = calculate_required_dividend(inheritance_tax_est, company['stake'])
                
                candidates.append({
                    'Company': company['name'],
                    'Ticker': company['ticker'],
                    'Stake': f"{company['stake']*100}%",
                    'Rationale': f"상속세 재원 마련을 위한 배당 성향 상향 예상 (예상 배당수익률 {expected_dividend}%)",
                    'Target_Upside': calculate_target_price_by_dividend_model(expected_dividend)
                })
            else:
                print(f"   -> 탈락: 조건 불충족 (지분율 부족 또는 현금 부족)")
        print("-" * 60)
                
    return candidates

# -----------------------------------------------------------
# 4. 실행 (Execution)
# -----------------------------------------------------------

# 시나리오 설정
# 총수 일가: 김회장
# 예상 상속세: 100억 달러 (약 13조 원 가정)
simulation_result = analyze_inheritance_play(
    family_nodes=["Chairman_Kim"], 
    inheritance_tax_est=10_000_000_000  # 100억 달러
)

# 결과 출력
if simulation_result:
    print("\n[!!!] 알파 사냥 포착 종목 (Alpha Candidates):")
    df = pd.DataFrame(simulation_result)
    # 가독성을 위해 출력 조정
    print(df.to_markdown(index=False))
else:
    print("조건에 맞는 종목이 없습니다.")