#chap7/etf_ingestion.py
import os
import json
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# xAI SDK 적용 (GrokClient 대체)
try:
    from xai_sdk import Client
    from xai_sdk.chat import user, system
except ImportError:
    # SDK가 없는 경우를 대비한 Mock 클래스
    class Client:
        def __init__(self, api_key=None): pass
        class chat:
            @staticmethod
            def create(model): return MockChat()
    class MockChat:
        def append(self, x): pass
        def sample(self): return type('obj', (object,), {'content': '[]'})
    def user(x): return x
    def system(x): return x

class ETFScoutAgent:
    def __init__(self):
        # xAI 클라이언트 초기화
        api_key = os.getenv("XAI_API_KEY", "")
        self.client = Client(api_key=api_key)
        
        self.etf_list = ['SOXL', 'TQQQ', 'SOXS', 'SQQQ'] 
        
        # 캐시 파일 설정
        self.cache_file = "etf_shares_history.json"
        print(f"📂 ETF 데이터 캐시 파일 위치: {os.path.abspath(self.cache_file)}")

    def set_manual_shares_history(self, ticker: str, shares: float):
        """
        테스트용: 사용자가 직접 과거 주식 수를 설정
        """
        self._update_shares_cache(ticker, shares)
        print(f"✅ [{ticker}] 초기 주식 수가 수동으로 설정되었습니다: {shares:,.0f}")

    def _fetch_shares_outstanding(self, etf_ticker_obj) -> float:
        """
        [강화됨] 발행 주식 수를 가져오기 위해 4단계 전략을 사용합니다.
        """
        ticker_symbol = etf_ticker_obj.ticker
        print(f"🔍 [{ticker_symbol}] 주식 수 조회 시도 중...")

        # ---------------------------------------------------------
        # [전략 1] get_shares_full() 히스토리 데이터 조회 (가장 강력함)
        # ---------------------------------------------------------
        try:
            # 최근 1개월 간의 주식 수 변동 내역을 가져옴
            shares_history = etf_ticker_obj.get_shares_full(start=(datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'))
            if shares_history is not None and not shares_history.empty:
                latest_shares = shares_history.iloc[-1] # 가장 최근 값
                if latest_shares > 0:
                    print(f"   Found via get_shares_full() history: {latest_shares:,.0f}")
                    return float(latest_shares)
        except Exception as e:
            print(f"   DEBUG: get_shares_full failed: {e}")

        # ---------------------------------------------------------
        # [전략 2] fast_info 직접 조회
        # ---------------------------------------------------------
        try:
            if hasattr(etf_ticker_obj, 'fast_info'):
                fast_info = etf_ticker_obj.fast_info
                val = getattr(fast_info, 'shares_outstanding', 0)
                if val and val > 0:
                    print(f"   Found in fast_info['shares_outstanding']: {val:,.0f}")
                    return float(val)
        except Exception:
            pass

        # ---------------------------------------------------------
        # [전략 3] 시가총액(Market Cap) / 현재가 역산
        # ---------------------------------------------------------
        try:
            mkt_cap = 0
            last_price = 0
            
            # fast_info 우선 확인
            if hasattr(etf_ticker_obj, 'fast_info'):
                mkt_cap = getattr(etf_ticker_obj.fast_info, 'market_cap', 0) or 0
                last_price = getattr(etf_ticker_obj.fast_info, 'last_price', 0) or 0

            # 없으면 일반 info 확인
            if mkt_cap == 0:
                info = etf_ticker_obj.info
                mkt_cap = info.get('marketCap', 0)
                last_price = info.get('regularMarketPrice', 0) or info.get('previousClose', 0)

            if mkt_cap > 0 and last_price > 0:
                shares = mkt_cap / last_price
                print(f"   💡 Calculated from MarketCap ({mkt_cap:,.0f} / {last_price}): {shares:,.0f}")
                return float(shares)
        except Exception:
            pass

        # ---------------------------------------------------------
        # [전략 4] 순자산(Total Assets) / NAV 역산 (ETF 특화)
        # ---------------------------------------------------------
        try:
            info = etf_ticker_obj.info
            total_assets = info.get('totalAssets', 0)
            nav_price = info.get('navPrice', 0) or info.get('regularMarketPrice', 0)

            if total_assets > 0 and nav_price > 0:
                shares = total_assets / nav_price
                print(f"   💡 Calculated from TotalAssets ({total_assets:,.0f} / {nav_price}): {shares:,.0f}")
                return float(shares)
        except Exception:
            pass

        # ---------------------------------------------------------
        # [전략 5] 최후의 수단: info 딕셔너리 직접 탐색
        # ---------------------------------------------------------
        try:
            info = etf_ticker_obj.info
            shares = info.get('sharesOutstanding', 0) or info.get('impliedSharesOutstanding', 0)
            if shares > 0:
                print(f"   Found in info dict: {shares:,.0f}")
                return float(shares)
        except Exception:
            pass

        print(f"   ⚠️ Warning: {ticker_symbol}의 주식 수를 모든 소스에서 찾을 수 없습니다.")
        return 0.0

    def estimate_daily_flow(self, ticker: str) -> float:
        """
        AUM 변화와 수익률을 이용해 순자금 유출입(Net Flow)을 역산합니다.
        """
        try:
            etf = yf.Ticker(ticker)
            
            # 주가 데이터 가져오기 (최소 2일치 필요)
            hist = etf.history(period="5d") # 안전하게 5일치 요청
            
            if len(hist) < 2:
                print(f"❌ {ticker}의 최근 가격 데이터를 가져올 수 없습니다.")
                return 0.0
            
            # 현재 주식 수 조회 (개선된 함수 사용)
            shares_today = self._fetch_shares_outstanding(etf)

            # 저장된 전일 발행 주식 수 가져오기
            shares_prev = self.get_cached_shares(ticker) 
            
            # 현재 가격 (종가 기준)
            nav = hist['Close'].iloc[-1]
            
            # 현재 데이터를 못 가져오면 0 리턴
            if shares_today == 0:
                return 0.0

            # [최초 실행 처리] 이전 데이터가 없는 경우
            if shares_prev == 0:
                print(f"⚠️ [{ticker}] 최초 실행 감지: 비교할 과거 데이터가 없습니다.")
                print(f"   현재 주식 수({shares_today:,.0f})를 기준점으로 저장합니다.")
                self._update_shares_cache(ticker, shares_today)
                return 0.0

            # [Flow 계산]
            # (오늘 주식 수 - 어제 주식 수) * 오늘 가격
            diff_shares = shares_today - shares_prev
            flow = diff_shares * nav
            
            if diff_shares != 0:
                 print(f"   📉 주식 수 변동 감지: {diff_shares:+,.0f}주 (Flow: ${flow:,.2f})")
            
            # [최신 상태 업데이트]
            self._update_shares_cache(ticker, shares_today)
            
            return flow
        except Exception as e:
            print(f"Flow calculation failed for {ticker}: {e}")
            return 0.0

    def get_cached_shares(self, ticker):
        if not os.path.exists(self.cache_file):
            return 0  
        try:
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get(ticker, {}).get('shares', 0)
        except Exception as e:
            print(f"캐시 읽기 실패: {e}")
            return 0

    def _update_shares_cache(self, ticker, shares):
        data = {}
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except:
                pass 

        data[ticker] = {
            'shares': shares,
            'updated_at': datetime.now().isoformat()
        }

        with open(self.cache_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)            

    def get_etf_data_package(self, ticker):
        flow = self.estimate_daily_flow(ticker)
        return {
            "ticker": ticker,
            "flow": flow,
            "leverage": self.get_leverage_ratio(ticker)
        }

    def get_leverage_ratio(self, ticker):
        leverage_map = {'SOXL': 3, 'TQQQ': 3, 'SOXS': -3, 'SQQQ': -3}
        return leverage_map.get(ticker, 1)

# 실행 예시
if __name__ == "__main__":
    scout = ETFScoutAgent()
    target_ticker = 'SOXL'
    
    print(f"\n--- [{target_ticker}] 데이터 수집 시작 ---")
    
    # 1. 일반적인 데이터 조회 시도
    data = scout.get_etf_data_package(target_ticker)
    
    # 2. Flow가 0이라면 (최초 실행이거나 에러) 테스트 모드 진입
    if data['flow'] == 0.0:
        print("\n[INFO] Flow가 0입니다. (최초 실행이거나 변동 없음)")
        
        # 캐시된 값(방금 저장된 값) 확인
        current_cached = scout.get_cached_shares(target_ticker)
        
        if current_cached > 0:
            # 시뮬레이션: 어제 주식 수가 오늘보다 50만 주 적었다고 가정
            fake_prev_shares = current_cached - 500000 
            
            print(f"\n🧪 [TEST SCENARIO] Flow 계산 테스트를 위해 과거 데이터를 조작합니다.")
            scout.set_manual_shares_history(target_ticker, fake_prev_shares)
            
            # 다시 계산 시도
            print("\n🔄 재계산 중 (가상 데이터 적용)...")
            data = scout.get_etf_data_package(target_ticker)

    print(f"\n최종 결과 - Estimated Flow for {target_ticker}: ${data['flow']:,.2f}")