#chap11/screen_activist_targets.py
import pandas as pd

# -----------------------------------------------------------
# 1. 가상 데이터 생성 (Market & Governance Data)
# -----------------------------------------------------------
# 시나리오: 5개의 기업 데이터. 
# 행동주의 펀드는 '싸고(Low PBR)', '자산 많고(High Asset)', '지배력 약한(Low Stake)' 곳을 노립니다.

mock_market_data = [
    {
        "ticker": "001230",
        "name": "대한섬유", 
        "market_cap": 2000,           # 시가총액 (2천억)
        "controlling_stake": 0.25,    # 최대주주 지분율 (25% -> 취약)
        "pbr": 0.35,                  # PBR (0.35 -> 극저평가)
        "real_estate_value": 3500,    # 보유 부동산 가치 (3.5천억 -> 시총보다 높음!)
        "board_approval_rate": 0.65   # 과거 이사 선임 찬성률 (65% -> 주주 불만 누적)
    },
    {
        "ticker": "005930",
        "name": "K-반도체",
        "market_cap": 400000,
        "controlling_stake": 0.45,    # 지분율 45% (안정적)
        "pbr": 1.4,                   # PBR 1.4 (적정~고평가)
        "real_estate_value": 10000,
        "board_approval_rate": 0.92   # 이사회 지지율 높음
    },
    {
        "ticker": "023450",
        "name": "성수홀딩스",
        "market_cap": 1500,
        "controlling_stake": 0.28,    # 지분율 28% (공격 가능권)
        "pbr": 0.45,                  # PBR 0.45 (저평가)
        "real_estate_value": 800,     # 자산가치 < 시가총액 (자산매력 낮음)
        "board_approval_rate": 0.88
    },
    {
        "ticker": "099880",
        "name": "강남건설",
        "market_cap": 3000,
        "controlling_stake": 0.18,    # 지분율 18% (매우 취약!)
        "pbr": 0.28,                  # PBR 0.28 (초저평가)
        "real_estate_value": 5000,    # 자산가치(5천억) >> 시가총액(3천억)
        "board_approval_rate": 0.55   # 이사 지지율 최악 (명분 확실)
    },
    {
        "ticker": "010100",
        "name": "판교테크",
        "market_cap": 5000,
        "controlling_stake": 0.15,
        "pbr": 2.5,                   # 고성장주 (PBR 높음 -> 행동주의 타겟 아님)
        "real_estate_value": 100,
        "board_approval_rate": 0.95
    }
]

# -----------------------------------------------------------
# 2. 행동주의 타겟 판별 알고리즘 (Activist Target Scorer)
# -----------------------------------------------------------

def screen_activist_targets(companies):
    """
    기업 리스트를 받아 행동주의 펀드의 공격 가능성을 점수화하고 필터링합니다.
    """
    targets = []
    
    print(f"[*] 행동주의 펀드 타겟 스크리닝 시작 (총 {len(companies)}개 기업 분석)")
    print("-" * 70)

    for company in companies:
        score = 0
        reasons = []
        
        # 조건 1: 경영권 방어 취약성 (지분율 30% 미만)
        if company['controlling_stake'] < 0.33: # 통상 33%를 방어선으로 봄
            score += 30
            reasons.append("지배력 취약")
            if company['controlling_stake'] < 0.20: # 20% 미만이면 가산점
                score += 10
                reasons.append("초약세 지분구조")

        # 조건 2: 자산 가치 괴리 (PBR 0.5 미만 AND 부동산 > 시총)
        # 그래프 데이터의 HAS_ASSET 관계를 시뮬레이션
        if company['pbr'] < 0.5:
            if company['real_estate_value'] > company['market_cap']:
                score += 40
                reasons.append("자산가치 저평가(부동산>시총)")
            else:
                score += 10
                reasons.append("단순 저PBR")
        
        # 조건 3: 이사회의 약점 (주주총회 찬성률 저조)
        if company['board_approval_rate'] < 0.70:
            score += 20
            reasons.append("주주 불만 누적(이사회)")

        # 결과 종합
        # 총점 70점 이상이면 '강력 매수(Strong Target)' 후보
        if score >= 50:
            targets.append({
                "종목명": company['name'],
                "현재가치(시총)": f"{company['market_cap']}억",
                "숨은자산(부동산)": f"{company['real_estate_value']}억",
                "PBR": company['pbr'],
                "대주주지분": f"{company['controlling_stake']*100}%",
                "공격매력도(Score)": score,
                "핵심논리": ", ".join(reasons)
            })
    
    return targets

# -----------------------------------------------------------
# 3. 실행 및 결과 출력
# -----------------------------------------------------------

activist_candidates = screen_activist_targets(mock_market_data)

if activist_candidates:
    print("\n[!!!] 행동주의 펀드 공격 예상 리스트 (Top Picks):")
    df_results = pd.DataFrame(activist_candidates)
    # 점수 높은 순으로 정렬
    df_results = df_results.sort_values(by="공격매력도(Score)", ascending=False)
    print(df_results.to_markdown(index=False))
else:
    print("조건에 부합하는 타겟 기업이 없습니다.")