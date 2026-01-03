# chap7/research_agent.h
import os
from typing import TypedDict, List, Annotated, Literal
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from neo4j import GraphDatabase
from xai_sdk import Client  # Grok API Client
from langchain_community.graphs import Neo4jGraph  # 추가: 그래프 스키마 로드 및 쿼리 실행용
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# 1. 환경 설정 및 도구 초기화
NEO4J_URI = os.getenv("NEO4J_URI")
XAI_API_KEY = os.getenv("XAI_API_KEY")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
# Reasoning용 메인 LLM (복잡한 추론을 위해 GPT-4 Turbo 사용)
llm = ChatOpenAI(model="gpt-4-turbo", temperature=0) 
# Web Search용 Grok 클라이언트
grok_client = Client(api_key=XAI_API_KEY) 
# Neo4j 연결 초기화 (스키마 정보를 가져오기 위해 Neo4jGraph 사용)
# refresh_schema=False로 설정하여 매번 스키마를 다시 읽는 오버헤드 방지 (필요시 True)
graph = Neo4jGraph(
    url=NEO4J_URI, 
    username=NEO4J_USER, 
    password=NEO4J_PASSWORD
)
# Neo4j 도구 정의 (Text2Cypher 구현)
def query_graph_db(natural_language_query: str):
    """
    자연어 질문을 입력받아 LLM을 통해 Cypher 쿼리로 변환하고, 
    Neo4j 그래프 데이터베이스에서 실행하여 결과를 반환합니다.
    """
    try:
        # 1. 그래프 스키마 가져오기 (LLM이 올바른 쿼리를 짜기 위해 필수)
        graph.refresh_schema()
        schema = graph.get_schema()

        # 2. Text2Cypher 프롬프트 구성
        # 스키마 정보와 사용자 질문을 결합하여 정확한 Cypher 쿼리 생성을 유도
        prompt = f"""
        Task: Generate a Cypher statement to query a Neo4j graph database.
        Instructions:
        - Use only the provided relationship types and properties in the schema.
        - Do not include any explanations or apologies in your responses.
        - Do not include any markdown formatting (like ```cypher).
        - The query should be optimized for information retrieval.
        
        Schema:
        {schema}
        
        Question:
        {natural_language_query}
        
        Cypher Query:
        """
        
        # 3. LLM을 통해 Cypher 쿼리 생성
        response = llm.invoke(prompt)
        generated_cypher = response.content.replace("```cypher", "").replace("```", "").strip()
        
        print(f"   [Generated Cypher]: {generated_cypher}") # 디버깅용 출력

        # 4. 쿼리 실행 (Neo4jGraph 객체 활용)
        # 쿼리 오류 발생 시 에러 메시지 반환
        result = graph.query(generated_cypher)
        
        # 결과가 비어있을 경우 처리
        if not result:
            return "No relevant relationships found in the knowledge graph."
            
        return result

    except Exception as e:
        return f"Graph Query Error: {str(e)}"

# Grok 도구 정의 (Web Search)
def query_grok_web(query: str):
    """
    xAI Grok API를 사용하여 실시간 웹 검색을 수행합니다.
    """
    try:
        # Grok의 실시간 검색 기능 활용 (x_search tool)
        # 실제 SDK 사용법에 맞춰 tools 파라미터 구성 필요
        response = grok_client.chat.create(
            model="grok-4", 
            messages=[{"role": "user", "content": query}],
            tools=["web_search"] # 가상의 도구 설정, 실제 SDK 문서 참조
        )
        return response.choices.message.content
    except Exception as e:
        return f"Grok Search Error: {str(e)}"

# 2. 상태(State) 정의
class ResearchState(TypedDict):
    question: str               # 사용자 질문
    context: List[str]          # 수집된 정보 저장소
    answer: str                 # 최종 답변
    iterations: int             # 반복 횟수
    needs_more_info: bool       # 추가 정보 필요 여부

# 3. 노드 함수 정의 (에이전트의 두뇌)

def research_node(state: ResearchState):
    """
    트라이브리드 전략을 사용하여 정보를 수집합니다.
    """
    print(f"--- RESEARCHING (Iteration: {state['iterations']}) ---")
    question = state["question"]
    iteration = state["iterations"]
    
    # 쿼리 라우팅 로직 (간소화됨)
    # 실제로는 Router Agent가 판단해야 함
    
    new_context = ""
    
    # 1. 구조적 관계 질문 -> Graph DB
    if any(keyword in question for keyword in ["관계", "공급망", "지분", "영향"]):
        cypher_query = f"MATCH (n)-[r]-(m) WHERE n.name CONTAINS '{question.split()}' RETURN n, r, m LIMIT 5"
        graph_data = query_graph_db(cypher_query)
        new_context += f"\n: {graph_data}"
        
    # 2. 최신/시의성 질문 -> Web Search (Grok)
    if any(keyword in question for keyword in ["최근", "뉴스", "이슈", "현재"]):
        web_data = query_grok_web(question)
        new_context += f"\n: {web_data}"
    
    # 3. 기본 -> 하이브리드
    if not new_context:
        new_context = f"\n[Hybrid]: {query_grok_web(question)}"

    current_context = state["context"] + [new_context]
        
    return {
        "context": current_context, 
        "iterations": iteration + 1
    }

def analyst_node(state: ResearchState):
    """
    [Analyst Node] 수집된 정보를 바탕으로 분석 리포트를 작성합니다.
    """
    print("--- ANALYZING ---")
    context_str = "\n".join(state["context"])
    
    prompt = f"""
    당신은 월스트리트의 수석 금융 분석가입니다. 
    아래 수집된 [Information]을 바탕으로 사용자의 [Question]에 대한 심층 리포트를 작성하십시오.
    
    [Question]: {state['question']}
    
    [Information]:
    {context_str}
    
    리포트는 다음 구조를 따라야 합니다:
    1. Executive Summary (핵심 요약)
    2. Market Dynamics (시장 동향 - Web Data 기반)
    3. Structural Analysis (구조적 분석 - Graph Data 기반)
    4. Conclusion & Forecast (결론 및 전망)
    """
    
    response = llm.invoke(prompt)
    return {"answer": response.content}

def reviewer_node(state: ResearchState):
    """
    작성된 리포트의 품질을 검증하고 추가 조사가 필요한지 결정합니다.
    """
    print("--- REVIEWING ---")
    answer = state["answer"]
    
    # 검증 프롬프트
    validation_prompt = f"""
    아래 리포트를 비판적으로 검토하십시오.
    데이터가 충분한지, 논리가 명확한지 확인하십시오.
    만약 정보가 부족하거나 논리적 비약이 있다면 "NEEDS_REVISION"이라고 응답하고,
    충분하다면 "APPROVED"라고 응답하십시오.
    
   :
    {answer}
    """
    
    review = llm.invoke(validation_prompt).content
    
    if "NEEDS_REVISION" in review and state["iterations"] < 3:
        print(">>> Reviewer: Revision needed. Back to Research.")
        return {"needs_more_info": True}
    else:
        print(">>> Reviewer: Report Approved.")
        return {"needs_more_info": False}

# 4. 그래프 구성 (Workflow Construction)
workflow = StateGraph(ResearchState)

# 노드 추가
workflow.add_node("researcher", research_node)
workflow.add_node("analyst", analyst_node)
workflow.add_node("reviewer", reviewer_node)

# 엔트리 포인트 설정
workflow.set_entry_point("researcher")

# 엣지 연결 (Linear Flow)
workflow.add_edge("researcher", "analyst")
workflow.add_edge("analyst", "reviewer")

# 조건부 엣지 (Conditional Edge based on Review)
def should_continue(state):
    if state["needs_more_info"]:
        return "researcher" # 다시 리서치로 (Loop)
    return END # 종료

workflow.add_conditional_edges(
    "reviewer",
    should_continue,
    {
        "researcher": "researcher",
        END: END
    }
)

# 5. 컴파일 및 실행
app = workflow.compile()

# 실행 예시
initial_state = {
    "question": "최근 엔비디아의 HBM 공급망 이슈와 SK하이닉스 주가의 상관관계 및 리스크 요인 분석",
    "context":[],
    "iterations": 0,
    "needs_more_info": False
}

# invoke를 통해 그래프 실행
result = app.invoke(initial_state)
print("\n=== FINAL REPORT ===\n")
print(result["answer"])
