import os
from xai_sdk import Client
from neo4j import GraphDatabase
import ollama
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

def main():
    #[수정 1] xAI API를 안 쓸 때를 대비해 기본값 설정 (이 줄을 추가하세요)
    sentiment = "Neutral" 

    print("--- Cloud Cortex: xAI Grok Query ---")
    try:
        xai_client = Client(api_key=os.getenv("XAI_API_KEY"))
        prompt = "Based on the most recent news and tweets, what is the sentiment for Tesla (TSLA)? Answer with a single word: Positive, Negative, or Neutral."
        messages = [{"content": [{"text": prompt}]}]
        response = xai_client.chat.create(model="grok-beta", messages=messages)
          
        #  API 호출 성공 시 값을 덮어씌움
        if hasattr(response, 'message') and response.message:
            msg_content = response.message.content
            sentiment = msg_content[0]["text"].strip() if isinstance(msg_content, list) and len(msg_content) > 0 and "text" in msg_content[0] else str(msg_content).strip()
        elif hasattr(response, 'content'):
            content = response.content
            sentiment = content[0]["text"].strip() if isinstance(content, list) and "text" in content[0] else str(content).strip()
        else:
            sentiment = str(response).strip()
        
        print(f"Grok Analysis Result: {sentiment}")
        
    except Exception as e:
        print(f"xAI Error: {e}")
        # 에러 나도 기본값 "Neutral" 유지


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
                # [확인] 이제 위에서 정의한 sentiment 변수가 들어갑니다.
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

if __name__ == "__main__":
    main()