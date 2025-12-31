#chap5/narrative_scout.py
import os
import json
import asyncio
from typing import Dict, List, Optional
from xai_sdk import Client
from xai_sdk.chat import user, system
from xai_sdk.tools import x_search  # xAI의 실시간 검색 도구 

# 환경 변수 로드 (API 키 보안 유지)
XAI_API_KEY = os.getenv("XAI_API_KEY")

class NarrativeScout:
    """
    금융 시장의 내러티브를 실시간으로 추적하고 구조화하는 AI 정찰병 클래스
    """
    def __init__(self):
        # xAI 클라이언트 초기화 (Timeout 설정 포함) [10]
        self.client = Client(api_key=XAI_API_KEY, timeout=60)
        
        # 시스템 프롬프트: 금융 데이터 분석가 페르소나 부여
        # 출력 형식을 엄격한 JSON으로 제한하여 파싱 오류 방지
        self.system_prompt = """
        당신은 월스트리트의 퀀트 펀드를 위한 '실시간 내러티브 분석가'입니다.
        입력된 X(Twitter) 포스트들을 분석하여 다음 정보를 JSON 형식으로만 추출하십시오.
        마크다운이나 설명 텍스트를 포함하지 마십시오.

        [필수 추출 항목]
        1. core_narrative: 사람들이 이야기하는 핵심 주장 (한 문장 요약, 예: "리튬 공급 부족 심화")
        2. sentiment_score: -1.0 (매우 부정/공포) ~ 1.0 (매우 긍정/탐욕)
        3. viral_velocity: 확산 속도 추정 (Low/Medium/High/Explosive) - 조회수와 RT 기반
        4. related_tickers: 언급되거나 영향을 받을 기업의 티커 리스트 (예:)
        5. source_credibility: 정보원의 신뢰도 추정 (0.0 ~ 1.0)
        6. key_influencers: 주요 발언자 핸들 (User Handle)
        """

    def scan_market_sentiment(self, query: str, count: int = 15) -> Optional:
        """
        Grok을 사용하여 실시간 X 데이터를 검색하고 내러티브를 추출합니다.
        
        Args:
            query (str): 검색할 키워드 (예: "$TSLA supply chain", "HBM yield")
            count (int): 분석할 포스트 개수
        """
        print(f"📡 '{query}'에 대한 실시간 신호 감지 중... (Target: {count} posts)")
        
        try:
            # Grok-4 모델과 x_search 도구를 결합하여 실시간 데이터 접근 
            # grok-beta 또는 grok-4-1-fast 모델 사용 권장 [7]
            chat = self.client.chat.create(
                model="grok-4", 
                tools=[x_search(
                    # 이미지 이해 기능은 토큰 비용 절감을 위해 비활성화 가능 [12]
                    enable_image_understanding=False 
                )]
            )
            
            # 사용자 질문 구성: 검색 도구를 강제로 사용하도록 유도하는 프롬프트 엔지니어링
            # '최신(Latest)'과 '인기(Popular)' 데이터를 혼합하여 요청
            user_msg = f"""
            지금 즉시 X(Twitter)에서 '{query}'와 관련된 최신 및 인기 포스트 {count}개를 검색하십시오.
            단순한 뉴스 헤드라인보다는 개인 투자자들의 심리나 루머, 내부자 정보를 담은 트윗에 주목하십시오.
            검색된 내용을 바탕으로 공통적인 내러티브를 분석하여 JSON으로 반환하십시오.
            """
            
            chat.append(system(self.system_prompt))
            chat.append(user(user_msg))
            
            # 응답 생성 (Streaming 대신 전체 응답 대기 방식을 사용하여 완전한 JSON 확보) [13]
            response = chat.sample()
            
            # 응답 내의 텍스트 파싱 및 유효성 검증
            if hasattr(response, 'content'):
                narrative_data = self._parse_json_response(response.content)
                return narrative_data
            else:
                print("⚠️ 응답에 내용이 없습니다.")
                return None

        except Exception as e:
            print(f"❌ [Error] Grok 정찰 실패: {e}")
            # 실제 운영 환경에서는 재시도(Retry) 로직이나 알림 전송이 필요함
            return None

    def _parse_json_response(self, content: str) -> Dict:
        """
        LLM의 응답 텍스트에서 JSON 블록을 찾아 파싱하고 오류를 처리합니다.
        """
        try:
            # 마크다운 코드 블록(```json... ```) 제거 등 전처리 수행
            clean_content = content.replace("```json", "").replace("```", "").strip()
            return json.loads(clean_content)
        except json.JSONDecodeError as e:
            print(f"⚠️ JSON 파싱 오류: {e}")
            print(f"원문 데이터: {content[:100]}...") # 디버깅용 원문 일부 출력
            # 파싱 실패 시 원문을 포함한 에러 객체 반환
            return {"error": "parsing_failed", "raw_content": content}

# ---------------------------------------------------------
# [실전 테스트]
# ---------------------------------------------------------
if __name__ == "__main__":
    # 인스턴스 생성
    scout = NarrativeScout()
    
    # 시나리오: 최근 반도체 공급망 이슈 검색
    target_query = "TSLA supply chain"#"HBM supply chain shortage"
    
    result = scout.scan_market_sentiment(target_query)
    
    if result:
        print("\n📊")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        
        # 여기서 추출된 데이터를 Neo4j 적재 모듈(Chapter 4 참조)로 전달하면 파이프라인 완성

