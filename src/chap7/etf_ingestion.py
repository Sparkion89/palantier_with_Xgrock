#chap7/etf_ingestion.py
import os
import json
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# xAI SDK 적용 (GrokClient 대체)
# Reference: narrative_scout.py pattern
from xai_sdk import Client
from xai_sdk.chat import user, system
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

class ETFScoutAgent:
    def __init__(self):
        # xAI 클라이언트 초기화
        # 실제 환경에서는 환경변수 XAI_API_KEY가 설정되어 있어야 합니다.
        api_key = os.getenv("XAI_API_KEY")
        self.client = Client(api_key=api_key)
        
        # FIXED: Added a list of tickers (inferred from your leverage_map)
        self.etf_list = ['SOXL', 'TQQQ', 'SOXS', 'SQQQ'] # 감시 대상 ETF

    def estimate_daily_flow(self, ticker: str) -> float:
        """
       
        AUM 변화와 수익률을 이용해 순자금 유출입(Net Flow)을 역산합니다.
        Formula: Flow = AUM_t - (AUM_{t-1} * (1 + Return_t))
        참고: 
        """
        try:
            etf = yf.Ticker(ticker)
            hist = etf.history(period="2d")
            
            if len(hist) < 2:
                return 0.0
                
            # 전일 대비 주가 수익률
            price_return = (hist['Close'].iloc[-1] - hist['Close'].iloc[-0]) / hist['Close'].iloc[-0]
            
            # 실제 AUM 데이터는 yfinance에서 실시간 제공이 안 될 수 있으므로,
            # 발행 주식 수(Shares Outstanding) 변화를 추적하는 것이 더 정확합니다.
            # Flow ≈ ΔShares * NAV
        
            shares_today = etf.info.get('sharesOutstanding', 0)
            # 전일 발행 주식 수는 별도 DB나 캐시에서 가져와야 함 (여기서는 가정)
            shares_prev = self.get_cached_shares(ticker) 
            
            nav = hist['Close'].iloc[-1] # 근사치로 종가 사용
            
            # Prevent calculation if shares data is missing
            if shares_today == 0 or shares_prev == 0:
                return 0.0

            flow = (shares_today - shares_prev) * nav
            
            return flow
        except Exception as e:
            print(f"Flow calculation failed for {ticker}: {e}")
            return 0.0

    def get_cached_shares(self, ticker):
        """
        Mock method to retrieve previous day's shares outstanding.
        In production, this would query a database.
        """
        # Placeholder logic: return current shares (assuming no change) or a fixed number for testing
        try:
             etf = yf.Ticker(ticker)
             return etf.info.get('sharesOutstanding', 0)
        except:
             return 0

    def parse_holdings_with_llm(self, file_path: str):
        """
        운용사 홈페이지에서 다운로드한 난해한 PCF(PDF/Excel) 파일을
        Grok에게 주어 구조화된 JSON으로 변환합니다.
        """
        system_prompt = """
        당신은 금융 데이터 엔지니어입니다. 
        제공된 ETF 포트폴리오 데이터에서 'Ticker', 'Share Amount', 'Weight' 컬럼을 식별하여
        JSON 리스트 포맷으로 추출하십시오.
        알 수 없는 티커는 'UNKNOWN'으로 표기하고, 비중은 소수점(0.05) 형태로 변환하십시오.
        결과는 오직 JSON 포맷으로만 반환하십시오.
        """
        
        try:
            # Grok-4 모델 사용 (vision 기능이 필요하다면 모델 변경 및 이미지/파일 처리 로직 추가 필요)
            # 여기서는 파일 경로를 텍스트로 전달하거나, 파일 내용을 읽어서 전달한다고 가정합니다.
            chat = self.client.chat.create(model="grok-4")
            
            chat.append(system(system_prompt))
            # 실제로는 여기서 파일을 읽어들이거나 Vision API에 맞게 데이터를 인코딩해야 합니다.
            # 예시를 위해 파일 경로를 텍스트로 넘깁니다.
            chat.append(user(f"다음 파일을 처리해 주세요: {file_path}"))
            
            # 응답 생성
            response = chat.sample()
            
            if hasattr(response, 'content'):
                return self._parse_json_response(response.content)
            else:
                print("⚠️ 응답에 내용이 없습니다.")
                return []
                
        except Exception as e:
            print(f"❌ Grok 문서 처리 실패: {e}")
            return []

    def _parse_json_response(self, content: str):
        """
        LLM의 응답 텍스트에서 JSON 블록을 찾아 파싱하고 오류를 처리합니다.
        (Reference: narrative_scout.py)
        """
        try:
            # 마크다운 코드 블록(```json... ```) 제거 등 전처리 수행
            clean_content = content.replace("```json", "").replace("```", "").strip()
            return json.loads(clean_content)
        except json.JSONDecodeError as e:
            print(f"⚠️ JSON 파싱 오류: {e}")
            return []

    def get_etf_data_package(self, ticker):
        """
        전체 데이터 패키징
        """
        flow = self.estimate_daily_flow(ticker)
        # 실제로는 여기서 운용사 사이트 크롤링 -> 다운로드 -> LLM 파싱 과정이 들어갑니다.
        # 데모를 위해 yfinance의 top holdings 사용
        etf = yf.Ticker(ticker)
        
        # FIXED: Completed the assignment line. 
        # yfinance typically doesn't give full holdings easily, using empty list as placeholder
        holdings = [] 
        
        # yfinance는 상위 10개만 제공하는 한계가 있음 -> 실제 구현 시 PCF 파싱 필수
        # 여기서는 데이터 구조 예시만 보여줌
        return {
            "ticker": ticker,
            "flow": flow,
            "holdings": holdings,
            "leverage": self.get_leverage_ratio(ticker) # 별도 메타데이터 관리 필요
        }

    def get_leverage_ratio(self, ticker):
        # 레버리지 ETF 딕셔너리 (실제로는 DB 관리)
        leverage_map = {'SOXL': 3, 'TQQQ': 3, 'SOXS': -3, 'SQQQ': -3}
        return leverage_map.get(ticker, 1)

# 실행 예시
if __name__ == "__main__":
    scout = ETFScoutAgent()
    data = scout.get_etf_data_package('SOXL')
    print(f"Estimated Flow for SOXL: ${data['flow']:,.2f}")