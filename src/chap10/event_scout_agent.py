#chap10/event_scout_agent.py
import os
import json
import time
from datetime import datetime
from xai_sdk import Client
from xai_sdk.tools import x_search  # 실시간 검색 도구
from dotenv import load_dotenv  # [필수] pip install python-dotenv

# 환경 변수 로드 (.env 파일이 같은 경로에 있어야 함)
load_dotenv()

class EventScoutAgent:
    def __init__(self, api_key):
        self.client = Client(api_key=api_key)
        # 물리적 충격 감지를 위한 핵심 키워드 세트
        self.risk_keywords = [
            "factory fire", "production halt", "force majeure", 
            "port strike", "cleanroom contamination", "supply chain disruption",
            "chemical spill", "earthquake damage"
        ]

    def scan_for_shocks(self, sector="Semiconductor"):
        """
        X(Twitter)와 뉴스를 스캔하여 특정 섹터의 물리적 공급망 충격을 감지합니다.
        """
        # 리트윗 제외, 원본 소스 위주 검색
        query = f"{sector} ({' OR '.join(self.risk_keywords)}) -is:retweet"
        print(f"🕵️ Scanning Sector: {sector} | Query: {query}")

        try:
            # Grok에게 구조화된 JSON 출력을 강제하는 시스템 프롬프트
            system_prompt = """
            You are a Supply Chain Risk Intelligence Agent. 
            Analyze the real-time search results for physical disruptions.
            Ignore financial news (earnings, stock prices). Focus on physical events.
            Return a JSON object with the following fields:
            - event_type: (Fire, Earthquake, Strike, etc.)
            - target_entity: (Company Name)
            - target_facility: (Specific Factory/Location name if available)
            - severity: (0.0 to 1.0, where 1.0 is catastrophic)
            - summary: (Brief description of the event)
            - estimated_location: {"lat": float, "long": float} (Estimate based on city/region)
            """
            
            # 도구(x_search)를 활성화하여 실시간 웹 데이터 접근
            chat = self.client.chat.create(
                model="grok-beta",
                messages=,
                tools=[x_search] 
            )
            
            response = chat.sample()
            raw_content = response.choices.message.content
            
            # 응답에서 JSON 추출 및 파싱 (에러 처리 포함)
            return self._parse_json_response(raw_content)

        except Exception as e:
            print(f"❌ Error during scan: {e}")
            return None

    def _parse_json_response(self, content):
        try:
            # 마크다운 코드 블록 제거 및 JSON 파싱
            start = content.find('{')
            end = content.rfind('}') + 1
            if start == -1 or end == 0: return None
            
            json_str = content[start:end]
            event_data = json.loads(json_str)
            event_data['timestamp'] = datetime.now().isoformat()
            return event_data
        except json.JSONDecodeError:
            print("⚠️ Failed to parse structured data from Grok.")
            return None

# 실행 예시
if __name__ == "__main__":
    # 환경 변수에서 API 키 로드
    scout = EventScoutAgent(api_key=os.getenv("XAI_API_KEY"))
    
    # 자동차 반도체 섹터 스캔
    shock = scout.scan_for_shocks("Automotive Semiconductor")
    
    if shock:
        print(f"\n🚨 Supply Chain Shock Detected!")
        print(f"   Type: {shock['event_type']}")
        print(f"   Target: {shock['target_entity']} ({shock['target_facility']})")
        print(f"   Severity: {shock['severity']}")
        print(json.dumps(shock, indent=2))
    else:
        print("\n✅ No immediate shocks detected.")
