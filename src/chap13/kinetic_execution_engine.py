# chap13/kinetic_execution_engine.py

import os
import sys
import json
import time
import logging
import functools
from datetime import datetime
from typing import Dict, List, Optional
from neo4j import GraphDatabase
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()
# 모듈 경로 설정 (같은 프로젝트 폴더 내 다른 챕터 파일 로드용)
sys.path.append(os.path.dirname(os.path.abspath(__file__)) + "/../")

# Chapter 10의 모듈들 임포트
from chap10.generate_scenario_data import SupplyChainScenarioGenerator
from chap10.blast_radius_analyzer import BlastRadiusAnalyzer

# 로깅 설정: 트레이딩 시스템에서 로깅은 블랙박스와 같습니다.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("kinetic_execution.log"),  # 로그를 파일에 기록 (블랙박스)
        logging.StreamHandler()                       # 로그를 콘솔에 출력 (실시간 모니터링)
    ]
)
logger = logging.getLogger("KineticEngine")

# ---------------------------------------------------------
# 킬 스위치 (Kill Switch) 데코레이터
# ---------------------------------------------------------
def kill_switch_protected(func):
    """
    함수 실행 전 물리적/논리적 킬 스위치를 확인하는 데코레이터.
    비상 상황 시 파일 시스템에 'EMERGENCY_STOP' 파일을 생성하면 즉시 중단됨.
    """
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        # 1. 하드 킬 스위치 (Hard Kill Switch): 파일 시스템 확인
        if os.path.exists("EMERGENCY_STOP"):
            logger.critical("HARD KILL SWITCH DETECTED (File Found). Operation Aborted.")
            raise SystemExit("Emergency Stop Triggered by User")
        
        # 2. 소프트 킬 스위치 (Soft Kill Switch): 내부 상태 확인
        if self.risk_manager.kill_switch_active:
            logger.warning("Soft Kill Switch is active. Skipping execution.")
            return None
            
        return func(self, *args, **kwargs)
    return wrapper

class RiskManager:
    """
    모든 주문을 검증하고 필터링하는 문지기
    - 자산 배분 원칙 준수 여부 확인
    - 킬 스위치(Kill Switch) 상태 관리
    """
    def __init__(self, max_position_size=0.1, daily_loss_limit=0.05):
        self.max_position_size = max_position_size # 종목당 최대 비중 (10%)
        self.daily_loss_limit = daily_loss_limit   # 일일 손실 한도 (5%)
        self.kill_switch_active = False

    def activate_kill_switch(self, reason: str):
        """ 비상 상황 시 모든 거래 중단 (Soft Kill) """
        logger.critical(f" KILL SWITCH ACTIVATED: {reason}")
        self.kill_switch_active = True

    def validate_order(self, order: Dict, portfolio_value: float) -> bool:
        """ 주문의 적절성을 검증 """
        if self.kill_switch_active:
            logger.warning(f"Order rejected: Kill switch is active.")
            return False
        
        # 1. 주문 금액이 포트폴리오의 허용 비중을 초과하는지 검사
        order_amount = order['price'] * order['quantity']
        if order_amount > portfolio_value * self.max_position_size:
            logger.warning(f"Order rejected: Size {order_amount:,.2f} exceeds limit ({self.max_position_size*100}%).")
            return False

        # 2. 매수/매도 시그널의 신뢰도(Confidence) 검사 (그래프 분석 결과)
        if order.get('confidence', 0) < 0.7:
            logger.info(f"Order skipped: Low confidence score ({order.get('confidence')}).")
            return False

        return True

class BrokerAdapter:
    """
    [Interface Layer] 증권사 API와의 통신을 담당하는 어댑터
    - 실제 API 호출을 추상화하여 브로커 변경 시 유연성 확보 (Adapter Pattern)
    """
    def __init__(self, broker_name="MockBroker"):
        self.name = broker_name
    
    def get_market_price(self, ticker: str) -> float:
        # 실제 구현에서는 API 호출 (예: kis.fetch_price(ticker))
        logger.info(f"Fetching price for {ticker}...")
        return 150.0 # Mock price (예: Tesla)

    def place_order(self, ticker: str, side: str, qty: int, price: float, order_type="LIMIT"):
        """ 실제 주문 전송 """
        logger.info(f"Sending Order to {self.name}: {side} {qty} {ticker} @ {price}")
        # API 호출 시뮬레이션 (Latency 고려)
        time.sleep(0.5) 
        return {
            "order_id": f"ORD-{int(time.time())}",
            "status": "FILLED",
            "filled_qty": qty,
            "filled_price": price,
            "timestamp": datetime.now().isoformat()
        }

    def get_portfolio_value(self) -> float:
        return 1_000_000.0 # Mock Asset ($1M)

class KineticExecutionEngine:
    """
    [Core Logic] 분석 결과(Signal)를 행동(Action/Order)으로 변환하고 그래프에 기록
    """
    def __init__(self):
        # Neo4j 연결
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.auth = (os.getenv("NEO4J_USERNAME", "neo4j"), os.getenv("NEO4J_PASSWORD", "password"))
        self.driver = GraphDatabase.driver(self.uri, auth=self.auth)
        
        # 컴포넌트 초기화
        self.risk_manager = RiskManager()
        self.broker = BrokerAdapter()
        
    def close(self):
        self.driver.close()

    @kill_switch_protected
    def process_signals(self, signals: List):
        """
        분석 엔진(Part 4)에서 넘어온 시그널 리스트를 처리
        Input Example:
        """
        logger.info(f"Received {len(signals)} signals. Starting execution cycle...")
        
        portfolio_value = self.broker.get_portfolio_value()

        for signal in signals:
            try:
                ticker = signal['ticker']
                action = signal['action'] # BUY / SELL
                confidence = signal.get('score', 0.5)
                
                # 1. 현재가 조회
                current_price = self.broker.get_market_price(ticker)
                
                # 2. 수량 계산 (Kelly Criterion 등 적용 가능, 여기선 단순화)
                # confidence가 높을수록 더 많이 매수하는 가변 포지션 사이징
                target_amount = portfolio_value * 0.05 * confidence 
                quantity = int(target_amount / current_price)
                
                if quantity == 0:
                    continue

                order_candidate = {
                    'ticker': ticker,
                    'side': action,
                    'quantity': quantity,
                    'price': current_price,
                    'confidence': confidence
                }

                # 3. 리스크 매니저 검증 (Gatekeeping)
                if self.risk_manager.validate_order(order_candidate, portfolio_value):
                    # 4. 주문 실행 (Action)
                    execution_result = self.broker.place_order(
                        ticker, action, quantity, current_price
                    )
                    
                    # 5. 그래프에 기록 (Kinetic Memory / Write-back)
                    self._log_action_to_graph(signal, execution_result)
                    
            except Exception as e:
                logger.error(f"Failed to process signal for {signal.get('ticker')}: {e}")

    def _log_action_to_graph(self, signal: Dict, result: Dict):
            """
            실행된 행동을 Neo4j 온톨로지에 'Action' 노드로 기록하고
            분석의 근거(Signal)와 연결함. (Audit Trail 확보)
            """
            query = """
            // 1. 기업 노드 매칭
            MATCH (c:Company {ticker: $ticker})
            
            // 2. Action 노드 생성 (매매 행위)
            CREATE (a:Action:Trade {
                id: $order_id,
                type: $side,
                price: $price,
                quantity: $qty,
                timestamp: datetime($timestamp),
                status: $status
            })
            
            // 3. 인과관계 연결: 기업 --> 액션
            // [수정] MERGE는 관계 생성을 위해 반드시 관계 타입(예: :TARGETS)을 명시해야 함
            MERGE (a)-[:TARGETS]->(c)
            
            // 4. 전략/이유 연결 (추적성 확보)
            // "이 행동은 이러한 이유로 실행되었다"
            SET a.reason = $reason, a.confidence = $confidence, a.strategy = 'KineticAlpha'
            
            RETURN a.id
            """
            
            with self.driver.session() as session:
                session.run(query, 
                    ticker=signal['ticker'],
                    order_id=result['order_id'],
                    side=signal['action'],
                    price=result['filled_price'],
                    qty=result['filled_qty'],
                    timestamp=result['timestamp'],
                    status=result['status'],
                    reason=signal.get('reason', 'N/A'),
                    confidence=signal.get('score', 0.0)
                )
            logger.info(f"Action logged to Graph: {signal['ticker']} {signal['action']} (Graph Update Complete)")
        
def generate_signals_from_analysis():
    """
    [Integration Layer]
    Chapter 10의 분석 결과(Risk Score)를 Chapter 13의 행동(Signal)으로 변환하는 함수
    """
    signals = []
    
    # 1. [Scenario] 데이터 준비 (Renesas 공장 화재 시나리오 로드)
    print("\n[Step 1] 🏗️ Initializing Scenario Data in Neo4j...")
    generator = SupplyChainScenarioGenerator()
    generator.generate_renesas_shock_scenario()
    generator.close()

    # 2. [Reasoning] 파급력 분석 (GraphRAG 수행)
    print("\n[Step 2] 🌪️ Analyzing Blast Radius (Event: Naka Factory Fire)...")
    analyzer = BlastRadiusAnalyzer()
    # 심각도 1.0의 화재 발생 가정
    impact_report = analyzer.calculate_impact("Naka Factory", 1.0)
    analyzer.close()

    # 3. [Strategy] 분석 결과를 매매 신호로 변환
    print(f"\n[Step 3] 🧠 Generating Trading Signals from {len(impact_report)} risks...")
    
    # 경쟁사 매핑 (Hedge 전략용 - 실제로는 Graph DB에서 [:COMPETES_WITH]로 조회)
    competitor_map = {
        'Apple': {'ticker': '005930.KS', 'name': 'Samsung Elec'}, # 애플 위기 -> 삼성 매수
        'Tesla': {'ticker': '005380.KS', 'name': 'Hyundai Motor'} # 테슬라 위기 -> 현대차 매수 (예시)
    }

    for impact in impact_report:
        ticker = impact['Ticker']      # 예: 'AAPL', 'TSLA'
        risk_score = impact['RiskScore'] # 예: 0.72
        path = " -> ".join(impact['SupplyChainPath']) # 예: Renesas -> Foxconn -> Apple

        # 전략 로직: 리스크 점수가 0.5 이상이면 매도(Short)
        if risk_score > 0.5:
            # (1) 피해 기업 매도 신호
            signals.append({
                'ticker': ticker, 
                'action': 'SELL',  # 리스크 발생 시 매도
                'score': risk_score,
                'reason': f"Supply Chain Shock: {path} (Risk: {risk_score:.2f})"
            })

            # (2) 헷지(Hedge) 전략: 경쟁사 매수
            # 애플이 타격을 입으면 -> 경쟁사인 삼성전자(005930.KS)를 매수하여 반사이익 노림
            # generate_scenario_data.py에 Apple-Samsung 경쟁관계가 정의되어 있음
            target_name = impact['Sector'] # 혹은 impact['Ticker']로 이름 유추
            
            # impact 데이터에 회사 이름(Name)이 없다면 Ticker로 매핑
            # 시나리오 데이터상: AAPL(Apple), TSLA(Tesla)
            comp_info = None
            if 'AAPL' in ticker: comp_info = competitor_map['Apple']
            elif 'TSLA' in ticker: comp_info = competitor_map['Tesla']

            if comp_info:
                signals.append({
                    'ticker': comp_info['ticker'],
                    'action': 'BUY',
                    'score': risk_score * 0.8, # 헷지 확신도는 약간 낮게 설정
                    'reason': f"Hedge Strategy: Long {comp_info['name']} vs Short {ticker}"
                })

    return signals

# ---------------------------------------------------------
# 통합 실행 (Main Integration)
# ---------------------------------------------------------
if __name__ == "__main__":
    engine = KineticExecutionEngine()
    
    try:
        # 1. 분석 모듈을 통해 동적으로 시그널 생성
        live_signals = generate_signals_from_analysis()
        
        if not live_signals:
            print("⚠️ No significant risks detected. No signals generated.")
        else:
            print("\n" + "="*60)
            print(f"📡 Generated {len(live_signals)} Live Signals from Graph Analysis")
            print("="*60)
            for s in live_signals:
                print(f"[{s['action']}] {s['ticker']} (Conf: {s['score']:.2f}) | {s['reason'][:50]}...")
            print("="*60 + "\n")

            # 2. 실행 엔진 가동
            print("🚀 [Kinetic Engine] Executing Orders based on Analysis...")
            engine.process_signals(live_signals)
            print("✅ [Kinetic Engine] Execution Cycle Completed.")

    except Exception as e:
        print(f"\n⚠️ System Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        engine.close()