import os
import sys
from pathlib import Path
from typing import Optional, List
from dotenv import load_dotenv

# 0. 환경 변수 로드
load_dotenv()

print("\n" + "="*60)
print(">>> [시스템] xAI 리소스 매니저 (v7.0) <<<")
print(">>> 방식: 파일 업로드 & 컬렉션 생성 (개별 수행)")
print("="*60 + "\n")

try:
    from xai_sdk import Client
except ImportError:
    print("오류: 'xai_sdk' 패키지가 설치되지 않았습니다.")
    sys.exit(1)

def get_client() -> Client:
    """
    xAI 클라이언트 인스턴스 생성 (Dual Key 적용)
    """
    std_key = os.getenv("XAI_API_KEY")         # xai-...
    mgmt_key = os.getenv("XAI_MANAGEMENT_KEY") # xai-token-...

    if not std_key:
        raise ValueError("오류: .env 파일에 'XAI_API_KEY'가 없습니다.")
    
    # 관리자 키가 없으면 경고 후 일반 키 사용
    if not mgmt_key:
        print("[경고] XAI_MANAGEMENT_KEY가 없습니다. 컬렉션 생성 시 권한 오류 가능성이 있습니다.")
        mgmt_key = std_key

    return Client(
        api_key=std_key.strip(),
        management_api_key=mgmt_key.strip()
    )

def upload_file_only(client: Client, file_path: str) -> str:
    """
    [1단계] 파일을 업로드하여 File ID를 확보합니다.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {file_path}")

    try:
        print(f"[1단계] 파일 서버 업로드 시작: {path.name}")
        with open(path, "rb") as f:
            file_obj = client.files.upload(file=f)
        
        print(f"[성공] 파일 업로드 완료 (File ID: {file_obj.id})")
        return file_obj.id
    except Exception as e:
        print(f"[오류] 파일 업로드 실패: {e}")
        raise

def create_empty_collection(client: Client, name: str) -> str:
    """
    [2단계] 컬렉션(Vector DB Schema)을 생성합니다.
    *주의: 현재 SDK 버전의 create 함수는 file_ids 인자를 지원하지 않으므로,
           빈 컬렉션을 먼저 생성합니다.
    """
    try:
        print(f"[2단계] 컬렉션 생성 시도: {name}")
        
        # [수정] file_ids 인자를 제거했습니다. (정의에 없음)
        collection = client.collections.create(
            name=name
        )
        
        print(f"[성공] 컬렉션 생성 완료 (ID: {collection.collection_id})")
        return collection.collection_id
        
    except TypeError as te:
        print(f"[오류] 함수 인자 오류: {te}")
        raise
    except Exception as e:
        print(f"[오류] 컬렉션 생성 실패: {e}")
        raise

def setup_resources(file_path: str, collection_name: str):
    """
    전체 실행 로직: 파일 업로드 -> 컬렉션 생성 -> 정보 요약
    """
    client = get_client()
    
    # 1. 파일 업로드
    file_id = upload_file_only(client, file_path)
    
    # 2. 컬렉션 생성 (나중을 위해 틀을 만들어 둠)
    col_id = create_empty_collection(client, collection_name)
    
    return file_id, col_id

# ---------------------------------------------------------
# 실행 (Main)
# ---------------------------------------------------------
if __name__ == "__main__":
    TEST_FILE = "data/raw_documents/tesla_10k.pdf"
    COLLECTION_NAME = "Tesla_Analysis_Collection_v7"

    # 더미 파일 생성
    if not os.path.exists(TEST_FILE):
        os.makedirs(os.path.dirname(TEST_FILE), exist_ok=True)
        with open(TEST_FILE, "wb") as f:
            f.write(b"%PDF-1.4 [Dummy Content]")

    try:
        print("--- 워크플로우 시작 ---")
        
        fid, cid = setup_resources(TEST_FILE, COLLECTION_NAME)
        
        print("\n" + "="*50)
        print(">>> [자산 준비 완료] 나중을 위한 리소스가 생성되었습니다.")
        print(f"1. File ID       : {fid}")
        print(f"2. Collection ID : {cid}")
        print("="*50)
        print("참고: 현재 SDK 버전에서는 컬렉션 생성 시 파일을 자동 연결하지 않습니다.")
        print("      분석 시에는 위 'File ID'를 직접 사용하거나,")
        print("      추후 SDK 업데이트 시 컬렉션에 데이터를 삽입(Insert)하면 됩니다.")
        
    except Exception as e:
        print(f"\n[실행 중단] 오류 발생: {e}")