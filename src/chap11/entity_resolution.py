#chap11/entity_resolution.py
import os
import json
from neo4j import GraphDatabase
from openai import OpenAI  # xAI SDK는 OpenAI 클라이언트와 호환됩니다.
from dotenv import load_dotenv

# .env 파일 로드 (환경변수 설정)
load_dotenv()
class EntityResolutionAgent:
    def __init__(self):
        # 1. Neo4j 연결 설정
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        
        # 2. Grok (xAI) 클라이언트 설정
        self.client = OpenAI(
            api_key=os.getenv("XAI_API_KEY"),
            base_url="https://api.x.ai/v1"
        )

    def close(self):
        self.driver.close()

    def find_candidates(self, name):
        """
        Neo4j에서 이름이 같은 기존 노드들을 모두 찾아 후보군으로 반환합니다.
        """
        query = """
        MATCH (p:Person {name: $name})
        RETURN p.id AS id, p.name AS name, p.affiliation AS affiliation, 
               p.birth_year AS birth_year, p.keywords AS keywords
        """
        with self.driver.session() as session:
            result = session.run(query, name=name)
            return [record.data() for record in result]

    def _ask_grok_similarity(self, new_data, existing_data):
        """
        Grok에게 두 인물의 프로필을 비교하여 동일인 확률(0~100)을 묻습니다.
        """
        system_prompt = """
        당신은 데이터베이스의 'Entity Resolution' 전문가입니다.
        두 인물 정보(Profile A, Profile B)가 주어지면, 동일인일 확률을 0에서 100 사이의 점수로 판단하세요.
        
        [판단 기준]
        1. 소속(Affiliation)이 일치하거나 연관성이 높으면 높은 점수.
        2. 함께 언급된 키워드(Keywords)의 맥락이 비슷하면 높은 점수.
        3. 단순히 이름만 같고 배경이 다르면 낮은 점수.
        
        반드시 JSON 형식으로만 응답하세요: {"score": 85, "reason": "이유 요약"}
        """
        
        user_prompt = f"""
        [Profile A (New Input)]
        - Name: {new_data.get('name')}
        - Affiliation: {new_data.get('affiliation')}
        - Keywords: {new_data.get('keywords')}

        [Profile B (Existing DB Node)]
        - Name: {existing_data.get('name')}
        - Affiliation: {existing_data.get('affiliation')}
        - Keywords: {existing_data.get('keywords')}
        
        이 두 사람은 동일인입니까?
        """

        response = self.client.chat.completions.create(
            model="grok-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1  # 분석의 일관성을 위해 낮은 온도 설정
        )
        
        try:
            return json.loads(response.choices[0].message.content)
        except:
            return {"score": 0, "reason": "Error parsing LLM response"}

    def resolve_entity(self, new_person_data):
        """
        메인 로직: 후보군 검색 -> Grok 비교 -> 병합 또는 생성
        """
        name = new_person_data['name']
        print(f"🔍 '{name}'에 대한 엔티티 리졸루션을 시작합니다...")
        
        # 1. DB에서 후보군 조회
        candidates = self.find_candidates(name)
        
        if not candidates:
            print(f"   ➡ 기존 데이터 없음. 신규 노드로 생성합니다.")
            self._create_new_node(new_person_data)
            return

        # 2. 후보군과 하나씩 비교 (유사도 평가)
        best_match = None
        highest_score = 0

        for candidate in candidates:
            result = self._ask_grok_similarity(new_person_data, candidate)
            score = result['score']
            print(f"   [비교] ID({candidate['id']}) vs 입력데이터: 점수 {score}점 ({result['reason']})")
            
            if score > highest_score:
                highest_score = score
                best_match = candidate

        # 3. 임계값(Threshold)에 따른 결정
        THRESHOLD = 90  # 90점 이상이면 동일인으로 간주
        
        if highest_score >= THRESHOLD:
            print(f"   ✅ 동일인 확인 (점수: {highest_score}). 기존 노드(ID: {best_match['id']})를 업데이트합니다.")
            self._merge_node(best_match['id'], new_person_data)
        else:
            print(f"   🆕 유사한 인물이 있지만 동일인이 아님 (최고점: {highest_score}). 별도 노드로 생성합니다.")
            self._create_new_node(new_person_data)

    def _create_new_node(self, data):
        # (실제 구현 시에는 Cypher CREATE 문 사용)
        query = """
        CREATE (p:Person {
            id: randomUUID(), 
            name: $name, 
            affiliation: $affiliation, 
            keywords: $keywords,
            updated_at: datetime()
        })
        """
        with self.driver.session() as session:
            session.run(query, **data)
        print("      -> 신규 노드 생성 완료")

    def _merge_node(self, existing_id, new_data):
        # (실제 구현 시에는 Cypher SET 문 사용하여 정보 병합)
        query = """
        MATCH (p:Person {id: $id})
        SET p.affiliation = $affiliation, 
            p.keywords = p.keywords + $keywords, // 키워드 리스트 병합
            p.last_seen = datetime()
        """
        with self.driver.session() as session:
            session.run(query, id=existing_id, affiliation=new_data['affiliation'], keywords=new_data['keywords'])
        print("      -> 기존 노드 병합(업데이트) 완료")

# --- 실행 예시 ---
if __name__ == "__main__":
    resolver = EntityResolutionAgent()
    
    # 예시 1: '김범수'가 카카오 의장인 경우
    new_input = {
        "name": "김범수",
        "affiliation": "Kakao Corp",
        "keywords": ["IT", "Platform", "Stock", "Donation"]
    }
    
    try:
        resolver.resolve_entity(new_input)
    finally:
        resolver.close()