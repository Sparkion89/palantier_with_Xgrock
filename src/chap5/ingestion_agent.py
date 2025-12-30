import os
import asyncio
from typing import Dict
from dotenv import load_dotenv
from xai_sdk import AsyncClient
# 채팅 메시지 형식을 위한 함수 임포트
from xai_sdk.chat import system, user 

# 환경 변수 로드
load_dotenv()

class DartIngestionAgent:
    def __init__(self):
        self.api_key = os.getenv("XAI_API_KEY")
        self.client = AsyncClient(api_key=self.api_key)
        self.collection_id = None 

    async def create_daily_collection(self, date_str: str):
        """
        날짜별 컬렉션을 준비합니다.
        """
        target_name = f"DART_Filings_{date_str}"
        
        try:
            # 1. 컬렉션 목록 조회
            collections_response = await self.client.collections.list()
            
            existing_collection = None
            
            # 응답 구조 유연하게 처리
            collection_list = []
            if hasattr(collections_response, 'collections'):
                collection_list = collections_response.collections
            else:
                collection_list = collections_response

            for c in collection_list:
                # name 속성 확인
                c_name = getattr(c, 'name', getattr(c, 'collection_name', ''))
                if c_name == target_name:
                    existing_collection = c
                    break

            if existing_collection:
                self.collection_id = existing_collection.collection_id
                print(f"♻️ 기존 컬렉션 재사용: {target_name} ({self.collection_id})")
                return self.collection_id

            # 2. 신규 생성
            print(f"🆕 컬렉션 없음. 신규 생성: {target_name}")
            collection = await self.client.collections.create(
                name=target_name
            )
            
            self.collection_id = collection.collection_id
            print(f"✅ 컬렉션 생성 완료: {target_name} ({self.collection_id})")
            return self.collection_id
            
        except Exception as e:
            print(f"❌ 컬렉션 조회/생성 실패: {e}")
            raise

    async def upload_filing(self, file_path: str, metadata: Dict, check_duplicates: bool = True):
            """
            파일을 업로드하고 컬렉션에 추가합니다.
            
            Args:
                file_path (str): 업로드할 파일 경로
                metadata (Dict): 메타데이터
                check_duplicates (bool): 중복 파일 검사 여부 (기본값: True)
            """
            if not os.path.exists(file_path):
                print(f"⚠️ 파일 없음: {file_path}")
                return

            target_filename = os.path.basename(file_path)

            try:
                # ---------------------------------------------------------
                # [Step 1] 중복 검사 (옵션이 True일 때만 실행)
                # ---------------------------------------------------------
                if check_duplicates:
                    docs_response = await self.client.collections.list_documents(
                        collection_id=self.collection_id
                    )

                    # SDK 응답 구조 처리
                    current_docs = []
                    if hasattr(docs_response, 'documents'):
                        current_docs = docs_response.documents
                    elif hasattr(docs_response, 'items'):
                        current_docs = docs_response.items
                    else:
                        current_docs = docs_response

                    # 기존 문서들과 이름 비교
                    for doc in current_docs:
                        # 안전하게 이름 속성 가져오기
                        doc_name = getattr(doc, 'name', getattr(doc, 'filename', ''))
                        
                        if doc_name == target_filename:
                            print(f"♻️ [Skip] 이미 존재하는 파일입니다 (중복 검사 켜짐): {target_filename}")
                            return  # 함수 종료

                # ---------------------------------------------------------
                # [Step 2] 파일 업로드 및 연결
                # ---------------------------------------------------------
                print(f"📤 업로드 시작: {file_path}...")
                
                with open(file_path, "rb") as f:
                    uploaded_file = await self.client.files.upload(
                        file=f,
                        filename=target_filename
                    )
                
                await self.client.collections.add_existing_document(
                    collection_id=self.collection_id,
                    file_id=uploaded_file.id
                )
                
                print(f"✅ 인덱싱 완료: {metadata['corp_code']} - {metadata['report_type']}")
                
            except Exception as e:
                print(f"❌ 업로드/연결 실패 ({file_path}): {e}")

    async def extract_supply_chain_data(self, corp_name: str, query: str):
            """
            [수정됨] xAI SDK의 올바른 사용법 적용
            1. create()는 동기 함수이므로 await 제거
            2. sample() 메서드로 비동기 응답 요청
            """
            print(f"🔍 '{query}' 관련 문서 검색 중...")
            
            try:
                # 1. 컬렉션 검색
                search_results = await self.client.collections.search(
                    query=f"{corp_name} {query}",
                    collection_ids=[self.collection_id],
                    limit=5
                )
                
                # 2. 검색 결과 텍스트 변환
                context_text = ""
                if hasattr(search_results, 'results'):
                    context_text = "\n".join([str(item) for item in search_results.results])
                else:
                    context_text = str(search_results)

                if not context_text.strip():
                    print("⚠️ 검색된 관련 내용이 없습니다.")
                else:
                    print("💡 관련 문서를 찾았습니다. 분석을 시작합니다...")

                # 3. LLM에게 질문
                system_prompt = """
                당신은 금융 데이터 추출 전문가입니다. 
                아래 제공되는 [검색된 문서 내용]을 바탕으로 사용자의 질문에 답하십시오.
                결과는 반드시 JSON 형식이어야 합니다.
                """
                
                user_content = f"""
                [질문]
                {corp_name}의 {query}

                [검색된 문서 내용]
                {context_text}
                """

                # [수정 포인트 1] create에서는 await를 뺍니다. (Chat 세션 생성)
                chat = self.client.chat.create(
                    model="grok-3", 
                    messages=[
                        system(system_prompt),
                        user(user_content)
                    ]
                )
                
                # [수정 포인트 2] sample() 메서드를 await로 호출하여 답변을 받습니다.
                response = await chat.sample()
                
                # [수정 포인트 3] 응답 내용 추출 (SDK 버전에 따라 유연하게 처리)
                if hasattr(response, 'content'):
                    return response.content
                elif hasattr(response, 'choices'):
                    return response.choices[0].message.content
                else:
                    return str(response)

            except Exception as e:
                print(f"❌ 추출 실패: {e}")
                return None
            
# 실행 예시
async def main():
    agent = DartIngestionAgent()
    
    # 1. 컬렉션 준비
    cid = await agent.create_daily_collection("2024-03-21")
    
    # 2. 파일 업로드
    await agent.upload_filing(
        "data/downloads/samsung_elec_2024.pdf", 
        {"corp_code": "005930", "report_type": "Annual", "sector": "Electronics"}
    )
    
    # 3. 데이터 추출
    data = await agent.extract_supply_chain_data(
        "삼성전자", 
        "HBM 공급 계약 및 관련 장비 매입 내역을 추출해줘."
    )
    print("\n[추출 결과]")
    print(data)

if __name__ == "__main__":
    import nest_asyncio
    nest_asyncio.apply()
    asyncio.run(main())