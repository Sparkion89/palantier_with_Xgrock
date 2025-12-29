#ingestion_agent.py
import os
import asyncio
from typing import List, Dict
from dotenv import load_dotenv
from xai_sdk import AsyncClient
import aiohttp

# 환경 변수 로드
load_dotenv()

class DartIngestionAgent:
    def __init__(self):
        self.api_key = os.getenv("XAI_API_KEY")
        self.client = AsyncClient(api_key=self.api_key)
        self.collection_id = None # 초기화 시 또는 생성 후 설정

    async def create_daily_collection(self, date_str: str):
        """
        매일 발생하는 공시를 관리하기 위해 날짜별 컬렉션을 생성합니다.
        메타데이터 스키마를 정의하여 검색 정밀도를 높입니다.
        """
        try:
            collection = await self.client.collections.create(
                name=f"DART_Filings_{date_str}",
                description=f"Korean corporate filings for {date_str}",
                metadata_schema={
                    "corp_code": "string",
                    "report_type": "string", # 예: "Annual", "Quarterly"
                    "sector": "string"
                }
            )
            self.collection_id = collection.collection_id
            print(f"✅ 컬렉션 생성 완료: {collection.name} ({self.collection_id})")
            return self.collection_id
        except Exception as e:
            print(f"❌ 컬렉션 생성 실패: {e}")
            raise

    async def upload_filing(self, file_path: str, metadata: Dict):
        """
        파일을 비동기로 업로드하고 컬렉션에 연결합니다.
        대량 업로드 시 Rate Limit을 고려하여 세마포어(Semaphore)를 사용해야 합니다.
        """
        if not os.path.exists(file_path):
            print(f"⚠️ 파일 없음: {file_path}")
            return

        print(f"📤 업로드 시작: {file_path}...")
        try:
            # 1. 파일 업로드 (Files API)
            with open(file_path, "rb") as f:
                uploaded_file = await self.client.files.upload(
                    file=f,
                    purpose="retrieval" # RAG 용도 명시
                )
            
            # 2. 컬렉션에 추가 및 메타데이터 태깅
            await self.client.collections.add_file(
                collection_id=self.collection_id,
                file_id=uploaded_file.id,
                metadata=metadata
            )
            print(f"✅ 인덱싱 완료: {metadata['corp_code']} - {metadata['report_type']}")
            
        except Exception as e:
            print(f"❌ 업로드 실패 ({file_path}): {e}")

    async def extract_supply_chain_data(self, corp_name: str, query: str):
        """
        컬렉션에 자연어 질의를 던져 구조화된 데이터를 추출합니다.
        Grok의 추론 능력을 활용하여 비정형 텍스트를 JSON으로 변환합니다.
        """
        system_prompt = """
        당신은 금융 데이터 추출 전문가입니다. 
        제공된 문서를 바탕으로 공급망 관계, 주요 계약, 소송 리스크를 식별하십시오.
        결과는 반드시 아래 JSON 스키마를 따라야 합니다.
        {
            "relationships":
        }
        """
        
        try:
            # Agentic Tool Use (Collections Search)
            response = await self.client.chat.create(
                model="grok-beta", 
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"{corp_name}의 {query}"}
                ],
                tools=[{
                    "type": "collection_tool",
                    "collection_id": self.collection_id
                }]
            )
            # 응답 파싱 로직 (생략)
            return response.choices.message.content
        except Exception as e:
            print(f"❌ 추출 실패: {e}")
            return None

# 실행 예시 (Event Loop)
async def main():
    agent = DartIngestionAgent()
    # 1. 컬렉션 생성
    cid = await agent.create_daily_collection("2024-03-21")
    
    # 2. 파일 업로드 (예시)
    await agent.upload_filing(
        "data/downloads/samsung_elec_2024.pdf", 
        {"corp_code": "005930", "report_type": "Annual", "sector": "Electronics"}
    )
    
    # 3. 데이터 추출
    data = await agent.extract_supply_chain_data(
        "삼성전자", 
        "HBM 공급 계약 및 관련 장비 매입 내역을 추출해줘."
    )
    print(data)

if __name__ == "__main__":
    import nest_asyncio
    nest_asyncio.apply()
    asyncio.run(main())
