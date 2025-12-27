import os
from xai_sdk import Client
from neo4j import GraphDatabase
import ollama
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

def main():
    print("--- Cloud Cortex: xAI Grok Query ---")
    sentiment = "Neutral"
    try:
        xai_client = Client(api_key=os.getenv("XAI_API_KEY"))
        
        prompt = "Based on the most recent news and tweets, what is the sentiment for Tesla (TSLA)? Answer with a single word: Positive, Negative, or Neutral."
        
        # 검증된 구조 (이전 성공 기반)
        messages = [
            {
                "content": [
                    {"text": prompt}
                ]
            }
        ]
        
        response = xai_client.chat.create(
            model="grok-beta",
            messages=messages
        )
        
        # ✅ Chat 객체 파싱 (v1.5.0 표준)
        # 디버그 한 번만 (실행 후 삭제 가능)
        print("Response type:", type(response).__name__)
        # print("Response keys:", list(response.__dict__.keys())[:5])  # 필요 시 주석 해제
        
        # 안전 추출 (Chat.message.content → text)
        if hasattr(response, 'message') and response.message:
            msg_content = response.message.content
            sentiment = msg_content[0]["text"].strip() if isinstance(msg_content, list) and len(msg_content) > 0 and "text" in msg_content[0] else str(msg_content).strip()
        elif hasattr(response, 'content'):
            content = response.content
            sentiment = content[0]["text"].strip() if isinstance(content, list) and "text" in content[0] else str(content).strip()
        else:
            sentiment = str(response).strip()  # 최종 fallback
        
        print(f"Grok Analysis Result: {sentiment}")
        
    except Exception as e:
        print(f"xAI Error: {e}")
        import traceback
        traceback.print_exc()



    print("\n--- Knowledge Graph: Neo4j Storage ---")
    neo4j_uri = os.getenv("NEO4J_URI")
    neo4j_auth = (os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
    
    # 관계 변수 r을 명확히 정의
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
                    print("Graph Stored: (No return value, but query executed)")
    except Exception as e:
        print(f"Neo4j Error: {e}")
        return

    print("\n--- Local Fortress: Ollama Reasoning ---")
    ollama_host = os.getenv("OLLAMA_HOST")
    model_name = os.getenv("LOCAL_MODEL")
    
    context = f"The current market sentiment for Tesla stored in our knowledge graph is '{sentiment}'."
    query = "Based on this sentiment, provide a brief buy/sell recommendation logic for a conservative investor."
    
    try:
        client_ollama = ollama.Client(host=ollama_host)
        # Ollama는 system 역할을 잘 지원하지만, 문제 발생 시 여기도 user로 통일 가능
        response = client_ollama.chat(model=model_name, messages=[
            {'role': 'system', 'content': context},
            {'role': 'user', 'content': query},
        ])
        
        # Ollama 응답 처리
        if 'message' in response:
            print(f"Ollama Recommendation:\n{response['message']['content']}")
        else:
            print(f"Ollama Response: {response}")
        
    except Exception as e:
        print(f"Ollama Error: {e}")

if __name__ == "__main__":
    main()