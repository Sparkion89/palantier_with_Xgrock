
import os
from typing import TypedDict, List, Annotated, Literal
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from neo4j import GraphDatabase
from xai_sdk import Client  # Grok API Client

# 1. 환경 설정 및 도구 초기화
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_AUTH = (os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASSWORD"))
XAI_API_KEY = os.getenv("XAI_API_KEY")

# Reasoning용 메인 LLM (복잡한 추론을 위해 GPT-4 Turbo 사용)
llm = ChatOpenAI(model="gpt-4-turbo", temperature=0) 
# Web Search용 Grok 클라이언트
grok_client = Client(api_key=XAI_API_KEY) 

# Neo4j 도구 정의 (GraphRAG)
def query_graph_db(query: str):
    """
    Neo4j 그래프 데이터베이스에서 Cypher 쿼리를 실행하여 관계 데이터를 조회합니다.
    """
    driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)
    try:
        with driver.session() as session:
            # 실제 구현 시에는 LLM을 통해 자연어를 Cypher로 변환하는 'Text2Cypher' 로직이 포함되어야 함
            # 여기서는 예시를 위해 직접 실행한다고 가정
            result = session.run(query) 
            return [record.data() for record in result]
    except Exception as e:
        return f"Graph Query Error: {str(e)}"
    finally:
        driver.close()

# Grok 도구 정의 (Web Search)
def query_grok_web(query: str):
    """
    xAI Grok API를 사용하여 실시간 웹 검색을 수행합니다.
    """
    try:
        # Grok의 실시간 검색 기능 활용 (x_search tool)
        # 실제 SDK 사용법에 맞춰 tools 파라미터 구성 필요
        response = grok_client.chat.create(
            model="grok-beta", 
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
    "context":,
    "iterations": 0,
    "needs_more_info": False
}

# invoke를 통해 그래프 실행
result = app.invoke(initial_state)
print("\n=== FINAL REPORT ===\n")
print(result["answer"])
