#chap11/governance_scout.py
import os
import json
from xai_sdk import Client
from xai_sdk.chat import system, user

class GovernanceScout:
    def __init__(self):
        self.client = Client(api_key=os.getenv("XAI_API_KEY"))
    
    def extract_relations(self, text_content):
        """
        뉴스 텍스트에서 인물, 기업, 그리고 그들 간의 관계(혈연, 학연, 지분)를 추출합니다.
        Grok의 추론 능력을 활용하여 명시되지 않은 관계(예: '오너 일가')도 구체화합니다.
        """
        prompt = """
        당신은 기업 지배구조 및 인맥 분석 전문 AI입니다. 아래 텍스트를 분석하여 다음 정보를 추출하고 JSON으로 반환하세요.
        
        1. Entities: 
           - Person(이름, 나이, 출신학교, 주요경력)
           - Company(회사명, 티커가 있다면 티커)
           - Organization(단체명, 유형)
        2. Relationships: 
           - OWNS (주체, 대상, 지분율%, 변동일자)
           - SERVES_ON (인물, 회사, 직책, 임기)
           - RELATED_TO (인물A, 인물B, 관계유형: 가족/동문/지인/적대적, 상세내용)
        
        * 추론 가이드:
          - '모친', '장남' 등의 단어는 Family 관계(RELATED_TO)로 변환하세요.
          - 지분율은 소수로 변환하세요 (예: 1.96% -> 0.0196).
          - 정보의 신뢰도를 confidence score (0.0~1.0)로 표시하세요.
        """
        
        try:
            chat = self.client.chat.create(
                model="grok-4",
                messages=[
                    system(prompt),
                    user(text_content)
                ]
            )
            response = chat.sample()
            return self._parse_json(response.content)
        except Exception as e:
            print(f"Extraction Error: {e}")
            return None

    def _parse_json(self, content):
        # LLM 응답에서 JSON 블록만 안전하게 추출하는 로직
        try:
            clean_content = content.replace("```json", "").replace("```", "").strip()
            return json.loads(clean_content)
        except json.JSONDecodeError:
            return None

# 실행 예시: 상속 관련 뉴스 분석
if __name__ == "__main__":
    scout = GovernanceScout()
    news_text = "이재용 삼성전자 회장은 최근 모친인 홍라희 여사와 함께 미술관을 방문했다. 홍 여사는 상속세 납부를 위해 삼성전자 지분 1.96%를 블록딜로 매각할 예정이다."
    data = scout.extract_relations(news_text)
    print(json.dumps(data, indent=2, ensure_ascii=False))

