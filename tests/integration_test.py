import os
import sys
import inspect
from dotenv import load_dotenv

load_dotenv()

try:
    from xai_sdk import Client
except ImportError:
    sys.exit(1)

def inspect_deeply():
    print("\n" + "="*60)
    print(">>> [심층 진단] 데이터 삽입(Insert) 경로 찾기 <<<")
    print("="*60)

    key = os.getenv("XAI_API_KEY")
    if not key:
        print("API Key가 없습니다.")
        return

    client = Client(api_key=key.strip(), management_api_key=key.strip())

    # 1. client.files.batch_upload 확인 (가장 유력)
    print("\n1. [files.batch_upload] 함수 정의 확인:")
    if hasattr(client.files, 'batch_upload'):
        try:
            sig = inspect.signature(client.files.batch_upload)
            print(f"   def batch_upload{sig}")
        except Exception:
            print("   (Signature 확인 불가, help 출력)")
            help(client.files.batch_upload)
    else:
        print("   -> batch_upload 함수가 없습니다.")

    # 2. client.collections의 DocString 확인 (설명서 읽기)
    print("\n2. [collections] 클래스 설명서:")
    print(client.collections.__doc__ or "   (설명 없음)")

    # 3. 혹시 client.data 같은 다른 속성이 숨어있는지?
    print("\n3. Client의 모든 속성 전수 조사:")
    all_attrs = dir(client)
    public_attrs = [a for a in all_attrs if not a.startswith('_')]
    for attr in public_attrs:
        val = getattr(client, attr)
        # 메서드가 아닌 'Client' 같은 객체만 필터링
        if "Client" in str(type(val)):
             print(f"   - client.{attr} : {type(val)}")

    print("\n" + "="*60)

if __name__ == "__main__":
    inspect_deeply()