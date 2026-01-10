# chap13/kinetic_execution_engine.py

import os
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

# 로깅 설정: 트레이딩 시스템에서 로깅은 블랙박스와 같습니다.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=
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
        // "이 행동은 이 기업을 대상으로 했다"
        MERGE (a)-->(c)
        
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

# 실행 예시
if __name__ == "__main__":
    engine = KineticExecutionEngine()
    # Chapter 10 & 12에서 생성된 가상의 시그널 예시 (통합 시나리오)
    mock_signals = []
    
    try:
        engine.process_signals(mock_signals)
    finally:
        engine.close()
    
