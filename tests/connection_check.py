import os
from xai_sdk import Client
from neo4j import GraphDatabase
import ollama
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

def main():
    # 기본값 설정
    sentiment = "Neutral" 

    print("--- Cloud Cortex: xAI Grok Query ---")
    try:
        xai_client = Client(api_key=os.getenv("XAI_API_KEY"))
        prompt = "Based on the most recent news and tweets, what is the sentiment for Tesla (TSLA)? Answer with a single word: Positive, Negative, or Neutral."
        
        # [수정 1] xAI SDK 전용 메시지 구조로 복구 (이전 오류 해결)
        messages = [{"content": [{"text": prompt}]}]
        
        # [수정 2] model 파라미터가 필요한지 확인 (SDK 버전에 따라 다를 수 있음, 일단 유지)
        try:
            response = xai_client.chat.create(model="grok-beta", messages=messages)
        except TypeError:
            # 만약 model 인자를 안 받는 구버전 SDK라면 아래처럼 시도
            response = xai_client.chat.create(messages=messages)

        # [수정 3] 응답 객체 파싱 (첫 번째 로그 분석 결과 반영)
        # 구조: response -> messages(list) -> content(list) -> text
        try:
            if hasattr(response, 'messages') and len(response.messages) > 0:
                first_msg = response.messages[0]
                # content가 리스트인지 객체인지 확인하며 접근
                if hasattr(first_msg, 'content'):
                    content = first_msg.content
                    # content가 리스트인 경우 (일반적인 경우)
                    if isinstance(content, list) and len(content) > 0:
                        sentiment = content[0].text.strip()
                    # content가 객체인 경우 (단일 텍스트)
                    elif hasattr(content, 'text'):
                        sentiment = content.text.strip()
            else:
                # 예상치 못한 구조일 경우 문자열 변환
                sentiment = str(response).strip()
                
        except Exception as parse_error:
            print(f"Parsing Error: {parse_error}")
            sentiment = str(response).strip()
        
        print(f"Grok Analysis Result: {sentiment}")
        
    except Exception as e:
        print(f"xAI Error: {e}")
        # 에러 발생 시 "Neutral" 유지


    print("\n--- Knowledge Graph: Neo4j Storage ---")
    neo4j_uri = os.getenv("NEO4J_URI")
    neo4j_auth = (os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
    
    cypher_query = """
    MERGE (c:Company {ticker: 'TSLA', name: 'Tesla'})
    MERGE (s:Sentiment {value: $sentiment})
    MERGE (c)-[r:HAS_SENTIMENT]->(s)
    SET r.updated_at = datetime()
    RETURN c.name, s.value
    """
    
    try:
        with GraphDatabase.driver(neo4j_uri, auth=neo4j_auth) as driver:
            driver.verify_connectivity()
            with driver.session() as session:
                result = session.run(cypher_query, sentiment=sentiment)
                record = result.single()
                if record:
                    print(f"Graph Stored: ({record['c.name']})--[HAS_SENTIMENT]-->({record['s.value']})")
                else:
                    print("Graph Stored: (Query executed)")
    except Exception as e:
        print(f"Neo4j Error: {e}")
        return

    print("\n--- Local Fortress: Ollama Reasoning ---")
    ollama_host = os.getenv("OLLAMA_HOST")
    model_name = os.getenv("LOCAL_MODEL")
    
    context = f"The current market sentiment for Tesla stored in our knowledge graph is '{sentiment}'."
    query = "Based on this sentiment, provide a brief buy/sell recommendation logic for a conservative investor."
    
    try:
        # 호스트가 지정되지 않았을 때의 예외처리 강화
        if not ollama_host:
            ollama_host = "http://localhost:11434"
            
        client_ollama = ollama.Client(host=ollama_host)
        
        response = client_ollama.chat(model=model_name, messages=[
            {'role': 'system', 'content': context},
            {'role': 'user', 'content': query},
        ])
        
        if 'message' in response:
            print(f"Ollama Recommendation:\n{response['message']['content']}")
        else:
            print(f"Ollama Response: {response}")
        
    except Exception as e:
        print(f"Ollama Error: {e}")
        print(">> [필수] 터미널에서 'docker compose -f docker-compose-ollama.yml up -d'를 실행했는지 확인해주세요.")

if __name__ == "__main__":
    main()