# chap10/event_scout_agent.py
import os
import json
import time
from datetime import datetime
from xai_sdk import Client
from xai_sdk.tools import x_search
# [수정 1] 채팅 메시지 헬퍼 함수 임포트
from xai_sdk.chat import system, user 
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

class EventScoutAgent:
    def __init__(self, api_key):
        self.client = Client(api_key=api_key)
        self.risk_keywords = [
            "factory fire", "production halt", "force majeure", 
            "port strike", "cleanroom contamination", "supply chain disruption",
            "chemical spill", "earthquake damage"
        ]

    def scan_for_shocks(self, sector="Semiconductor"):
            """
            X(Twitter)와 뉴스를 스캔하여 특정 섹터의 물리적 공급망 충격을 감지합니다.
            """
            query = f"{sector} ({' OR '.join(self.risk_keywords)}) -is:retweet"
            print(f"🕵️ Scanning Sector: {sector} | Query: {query}")

            try:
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
                
                # [수정됨] x_search 뒤에 ()를 붙여서 함수를 호출해야 Tool 객체가 반환됨
                chat = self.client.chat.create(
                    model="grok-4",
                    messages=[
                        system(system_prompt),
                        user(query)
                    ],
                    tools=[x_search()]  # <--- 여기를 수정했습니다 (괄호 추가)
                )
                
                response = chat.sample()
                
                # 응답 처리
                raw_content = ""
                if hasattr(response, 'choices'):
                    raw_content = response.choices[0].message.content
                elif hasattr(response, 'content'):
                    raw_content = response.content
                else:
                    raw_content = str(response)
                
                return self._parse_json_response(raw_content)

            except Exception as e:
                print(f"❌ Error during scan: {e}")
                return None
        
    def _parse_json_response(self, content):
        try:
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

if __name__ == "__main__":
    scout = EventScoutAgent(api_key=os.getenv("XAI_API_KEY"))
    
    shock = scout.scan_for_shocks("Automotive Semiconductor")
    
    if shock:
        print(f"\n🚨 Supply Chain Shock Detected!")
        print(f"   Type: {shock.get('event_type')}")
        print(f"   Target: {shock.get('target_entity')} ({shock.get('target_facility')})")
        print(json.dumps(shock, indent=2))
    else:
        print("\n✅ No immediate shocks detected.")