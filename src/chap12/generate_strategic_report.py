#chap12/generate_strategic_report.py
import os
import json
from neo4j import GraphDatabase
from openai import OpenAI # xAI SDK는 OpenAI 클라이언트와 호환됩니다.
from dotenv import load_dotenv

# .env 파일 로드 (환경변수 설정)
load_dotenv()

class StrategicNarrativeGenerator:
    def __init__(self):
        # 1. Neo4j 연결 설정
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        
        # 2. Grok (xAI) 클라이언트 설정 (참조 코드 방식 적용)
        # 실제 API 호출을 위해 API 키가 필요합니다.
        self.client = OpenAI(
            api_key=os.getenv("XAI_API_KEY"),
            base_url="https://api.x.ai/v1"
        )

    def close(self):
        self.driver.close()

    def prepare_sample_data(self):
        """[1단계] 지식 그래프 구축 (이전과 동일)"""
        print("🏗️ 매크로-기업 리스크 온톨로지 데이터를 생성합니다...")
        create_query = """
        MERGE (oil:MacroFactor {name: 'WTI_Crude_Oil', value: '85.0 USD'})
        MERGE (usd:MacroFactor {name: 'USD_KRW_Exchange', value: '1400 KRW'})
        MERGE (kal:Company {name: 'Korean Air'})
        MERGE (airline:Sector {name: 'Airlines'})
        MERGE (kal)-[:BELONGS_TO]->(airline)

        // 영향 경로 및 숨겨진 재무 구조
        MERGE (oil)-[:INCREASES_COST]->(airline)
        MERGE (kal)-[:HEDGES {ratio: 0.30, instrument: 'Options'}]->(oil)
        MERGE (usd)-[:INCREASES_DEBT_BURDEN {currency: 'USD'}]->(kal)
        """
        with self.driver.session() as session:
            session.run(create_query)
            print("✅ 데이터 생성 완료.")

    def retrieve_graph_knowledge(self, target_company):
        """[2단계] Graph Retrieval (이전과 동일)"""
        print(f"\n🔍 '{target_company}'에 대한 그래프 구조적 지식 검색...")
        query = """
        MATCH (c:Company {name: $company})
        OPTIONAL MATCH (m:MacroFactor)-[r]->(target)
        WHERE target = c OR (target:Sector)<-[:BELONGS_TO]-(c)
        OPTIONAL MATCH (c)-[h:HEDGES]->(m_hedge:MacroFactor)
        RETURN collect(DISTINCT {Factor: m.name, Channel: type(r), Detail: properties(r)}) as Risks,
               collect(DISTINCT {Factor: m_hedge.name, Action: 'Hedge', Ratio: h.ratio}) as Strategies
        """
        with self.driver.session() as session:
            result = session.run(query, company=target_company).single()
            return result.data()

    def inject_news_context(self):
        """[3단계] Context Injection"""
        return [
            "[News] 대한항공, 화물 운임 하락으로 이중고... 3분기 전망 흐림",
            "[News] 유류할증료 인상 계획 발표, 여객 수요 방어 나선다"
        ]

    def generate_narrative(self, user_query, graph_data, news_context):
        """
        [4단계] Generation (실제 Grok API 호출)
        - 시뮬레이션 대신 실제 LLM에게 프롬프트를 보내 리포트를 생성합니다.
        """
        print("\n🧠 LLM(Grok)에게 프롬프트 전송 중...")
        
        # 시스템 프롬프트: 페르소나 정의
        system_prompt = """
        You are a generic Macro-Economic Strategy Analyst. 
        Your goal is to write a 'Strategic Narrative Report' by synthesizing Structured Graph Data and Unstructured News.
        
        Guidelines:
        1. Use 'Graph Facts' to verify or quantify the risks mentioned in 'News Trends'.
        2. Specifically highlight 'Hedge Ratios' and 'Debt Structure' if available in the graph data.
        3. Conclude with a clear Risk Rating (e.g., Neutral, Caution, Critical).
        4. Write in Korean (한국어).
        """
        
        # 사용자 프롬프트: 데이터 주입
        user_prompt = f"""
        User Query: {user_query}
        
        [Source 1: Graph Facts (Structured)]
        {json.dumps(graph_data, indent=2, ensure_ascii=False)}
        
        [Source 2: News Trends (Unstructured)]
        {json.dumps(news_context, indent=2, ensure_ascii=False)}
        
        Task: Please generate the Strategic Narrative Report.
        """

        # 실제 Grok API 호출
        try:
            response = self.client.chat.completions.create(
                model="grok-4", 
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3  # 분석 리포트이므로 창의성보다는 정확성 중시
            )
            
            report = response.choices[0].message.content
            print("\n🤖 [Grok Output - The Strategic Narrative Report]")
            print("-" * 60)
            print(report)
            print("-" * 60)
            
        except Exception as e:
            print(f"❌ API 호출 중 오류 발생: {e}")
            print("💡 .env 파일에 XAI_API_KEY가 올바르게 설정되었는지 확인해주세요.")

if __name__ == "__main__":
    generator = StrategicNarrativeGenerator()
    try:
        # 0. 데이터 준비
        generator.prepare_sample_data()
        
        # 1. 사용자 질문
        user_query = "현재 고유가와 강달러 상황이 대한항공의 3분기 영업이익에 미칠 복합적인 영향을 분석해 줘."
        
        # 2. 지식 검색 (Graph RAG)
        graph_knowledge = generator.retrieve_graph_knowledge("Korean Air")
        
        # 3. 문맥 주입
        news_context = generator.inject_news_context()
        
        # 4. 내러티브 리포트 생성 (Real Grok API)
        generator.generate_narrative(user_query, graph_knowledge, news_context)
        
    finally:
        generator.close()