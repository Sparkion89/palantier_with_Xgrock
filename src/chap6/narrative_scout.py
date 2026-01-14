#chap5/narrative_scout.py
import os
import json
import uuid
from typing import Dict, Optional
from dotenv import load_dotenv
from neo4j import GraphDatabase
from xai_sdk import Client
from xai_sdk.chat import user, system
from xai_sdk.tools import x_search

# 환경 변수 로드
load_dotenv()

class NarrativeScout:
    """
    금융 시장의 내러티브를 실시간으로 추적하고 구조화하여 Neo4j에 적재하는 AI 정찰병
    """
    def __init__(self):
        # 1. xAI 클라이언트 초기화
        self.xai_client = Client(api_key=os.getenv("XAI_API_KEY"), timeout=60)
        
        # 2. Neo4j 클라이언트 초기화 (데이터 적재용)
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user_name = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD")
        self.driver = GraphDatabase.driver(uri, auth=(user_name, password))
        
        # 3. 시스템 프롬프트 보강
        # viral.py 분석을 위해 'representative_posts'(개별 포스트) 데이터도 요청에 포함
        self.system_prompt = """
        당신은 월스트리트 퀀트 펀드의 '실시간 내러티브 분석가'입니다.
        검색된 X(Twitter) 포스트들을 분석하여 다음 정보를 엄격한 JSON 형식으로 추출하십시오.
        
        [필수 추출 항목]
        1. core_narrative: 핵심 내러티브 요약 (예: "Tesla Cybercab 출시 지연 우려")
        2. sentiment_score: -1.0 (공포) ~ 1.0 (탐욕)
        3. viral_velocity: 확산 속도 (Low/Medium/High/Explosive)
        4. source_credibility: 정보원 신뢰도 (0.0 ~ 1.0)
        5. representative_posts: 분석에 사용된 주요 포스트 3~5개 리스트
           - text: 포스트 내용
           - author_handle: 작성자 ID
           - author_followers: 팔로워 수 (추정치 혹은 검색된 값)
           - engagement: 좋아요+리트윗 합계 (추정치 혹은 검색된 값)
        """

    def scan_and_save(self, query: str, count: int = 15):
        """
        시장 감지 -> 데이터 구조화 -> 지식 그래프 적재의 전체 파이프라인 실행
        """
        # 1. 감지 (Scout)
        narrative_data = self._scan_market_sentiment(query, count)
        
        if narrative_data:
            # 2. 적재 (Load)
            self._save_to_graph(query, narrative_data)
        else:
            print("⚠️ 유효한 내러티브 데이터를 확보하지 못했습니다.")

    def _scan_market_sentiment(self, query: str, count: int) -> Optional[Dict]:
        print(f"📡 Grok이 '{query}'에 대한 신호를 감지 중입니다... (Target: {count})")
        
        try:
            chat = self.xai_client.chat.create(
                model="grok-4", 
                tools=[x_search(enable_image_understanding=False)]
            )
            
            user_msg = f"""
            X(Twitter)에서 '{query}' 관련 최신 포스트 {count}개를 검색해 분석하십시오.
            개인 투자자의 심리, 루머, 주요 인플루언서의 발언에 주목하여 JSON으로 반환하십시오.
            """
            
            chat.append(system(self.system_prompt))
            chat.append(user(user_msg))
            
            response = chat.sample()
            
            if hasattr(response, 'content'):
                return self._parse_json_response(response.content)
            return None

        except Exception as e:
            print(f"❌ [Error] Grok 정찰 실패: {e}")
            return None

    def _save_to_graph(self, query_topic: str, data: Dict):
        """
        추출된 JSON 데이터를 Neo4j 그래프 데이터베이스에 노드와 관계로 저장합니다.
        """
        print("💾 지식 그래프(Neo4j)에 데이터를 적재합니다...")
        
        # Cypher 쿼리: 내러티브 노드 생성 및 포스트 연결
        cypher_query = """
        // 1. Narrative 노드 생성 (또는 갱신)
        MERGE (n:Narrative {topic: $topic})
        SET n.id = $narrative_id,
            n.core_message = $core_narrative,
            n.sentiment_score = $sentiment,
            n.velocity = $velocity,
            n.credibility = $credibility,
            n.last_updated = datetime()
            
        // 2. 관련 Post 노드 생성 및 연결
        WITH n
        UNWIND $posts as p_data
        MERGE (p:Post {content_hash: apoc.util.md5([p_data.text])}) // 중복 방지용 해시(없으면 randomUUID 사용)
        ON CREATE SET 
            p.text = p_data.text,
            p.author = p_data.author_handle,
            p.author_followers = p_data.author_followers,
            p.engagement = p_data.engagement,
            p.created_at = datetime()
            
        // 3. 관계 설정 (포스트가 내러티브를 형성함)
        MERGE (p)-[:FUELS]->(n)
        """
        
        # 고유 ID 생성
        narrative_id = f"narrative_{uuid.uuid4().hex[:8]}"
        
        # 파라미터 매핑
        params = {
            "topic": query_topic,
            "narrative_id": narrative_id,
            "core_narrative": data.get("core_narrative", "N/A"),
            "sentiment": data.get("sentiment_score", 0.0),
            "velocity": data.get("viral_velocity", "Low"),
            "credibility": data.get("source_credibility", 0.5),
            "posts": data.get("representative_posts", [])
        }

        try:
            with self.driver.session() as session:
                # apoc가 없는 경우를 대비해 content_hash 부분을 단순화할 수도 있음
                # 여기서는 기본적인 실행을 위해 try-except 처리 권장
                session.run(cypher_query, **params)
                print(f"✅ 적재 완료: Narrative '{query_topic}' 및 포스트 {len(params['posts'])}개")
                print(f"👉 생성된 Narrative ID: {narrative_id}")
        except Exception as e:
            print(f"❌ DB 적재 실패: {e}")
            print("Tip: APOC 플러그인이 없다면 cypher_query에서 apoc.util.md5 부분을 randomUUID()로 변경하세요.")

    def _parse_json_response(self, content: str) -> Dict:
        try:
            clean_content = content.replace("```json", "").replace("```", "").strip()
            return json.loads(clean_content)
        except json.JSONDecodeError:
            print("⚠️ JSON 파싱 실패, 원문 반환")
            return {}

    def close(self):
        self.driver.close()

# ---------------------------------------------------------
# [실전 테스트]
# ---------------------------------------------------------
if __name__ == "__main__":
    scout = NarrativeScout()
    
    # 1. 검색어 설정 (테스트하고 싶은 주제)
    target_query = "NVDA Blackwell overheating"#"tesla supply chain shortage"# 
    
    # 2. 실행 (검색 -> 분석 -> DB저장)
    scout.scan_and_save(target_query)
    
    scout.close()