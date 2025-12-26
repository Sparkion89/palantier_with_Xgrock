import os
import sys
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv  # .env 파일 로드용 라이브러리

# 0. .env 파일 로드 (가장 먼저 실행)
# 현재 디렉토리 또는 상위 디렉토리의 .env 파일을 찾아 환경 변수로 설정합니다.
load_dotenv()

# xai_sdk가 설치되어 있다고 가정합니다.
try:
    from xai_sdk import Client
except ImportError:
    print("오류: 'xai_sdk' 패키지가 설치되지 않았습니다. pip install xai-sdk 등을 통해 설치해주세요.")
    sys.exit(1)

def get_client(api_key: Optional[str] = None) -> Client:
    """
    xAI 클라이언트 인스턴스를 생성하여 반환합니다.
    API 키는 인자로 받거나, .env 파일에서 로드된 환경 변수(XAI_API_KEY)를 사용합니다.
    """
    # 1순위: 인자로 전달된 키, 2순위: .env 또는 환경변수의 키
    key = api_key or os.getenv("XAI_API_KEY")
    
    if not key:
        raise ValueError(
            "API Key가 설정되지 않았습니다. "
            ".env 파일에 'XAI_API_KEY'를 정의하거나 환경 변수를 설정하세요."
        )
    return Client(api_key=key)

def create_collection(client: Client, name: str) -> str:
    """
    새로운 컬렉션을 생성하고 ID를 반환합니다.
    """
    try:
        collection = client.collections.create(name=name)
        print(f"[Info] Collection Created: {name} (ID: {collection.id})")
        return collection.id
    except Exception as e:
        print(f"[Error] 컬렉션 생성 실패: {e}")
        raise

def upload_document(client: Client, collection_id: str, file_path: str, doc_name: Optional[str] = None) -> str:
    """
    지정된 컬렉션에 파일을 업로드합니다.
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {file_path}")

    final_doc_name = doc_name or path.name
    
    try:
        with open(path, "rb") as f:
            document = client.collections.upload_document(
                collection_id=collection_id,
                name=final_doc_name,
                data=f.read(),
                content_type="application/pdf"
            )
        print(f"[Info] Document Uploaded: {final_doc_name} (ID: {document.id})")
        return document.id
    except Exception as e:
        print(f"[Error] 파일 업로드 실패: {e}")
        raise

def setup_collection_workflow(file_path: str, collection_name: str = "Tesla_Analysis_Docs"):
    """
    전체 워크플로우를 실행하는 헬퍼 함수 (생성 -> 업로드)
    """
    client = get_client()
    
    # 1. 컬렉션 생성
    collection_id = create_collection(client, collection_name)
    
    # 2. 파일 업로드
    upload_document(client, collection_id, file_path)
    
    return collection_id

# ---------------------------------------------------------
# 실행 부
# ---------------------------------------------------------
if __name__ == "__main__":
    # 테스트 파일 경로 설정
    TEST_FILE_PATH = "data/raw_documents/tesla_10k.pdf"
    
    # 테스트용 더미 파일 생성 로직 (파일이 없을 경우)
    if not os.path.exists(TEST_FILE_PATH):
        print(f"[Alert] 테스트 파일이 {TEST_FILE_PATH}에 없습니다.")
        os.makedirs(os.path.dirname(TEST_FILE_PATH), exist_ok=True)
        with open(TEST_FILE_PATH, "wb") as f:
            f.write(b"%PDF-1.4 dummy content")
        print(f"[Info] 테스트를 위해 더미 파일을 생성했습니다: {TEST_FILE_PATH}")

    try:
        print("--- 워크플로우 시작 ---")
        # 여기서 .env 파일에 XAI_API_KEY가 올바르게 들어있다면 자동으로 인식됩니다.
        col_id = setup_collection_workflow(
            file_path=TEST_FILE_PATH,
            collection_name="My_Test_Collection_Env"
        )
        print(f"--- 워크플로우 완료. Collection ID: {col_id} ---")

    except ValueError as ve:
        print(f"\n[설정 오류] {ve}")
        print("팁: 프로젝트 루트 디렉토리에 .env 파일을 생성하고 'XAI_API_KEY=your_key'를 입력했는지 확인하세요.")
    except Exception as e:
        print(f"\n[실행 중단] 오류가 발생했습니다: {e}")