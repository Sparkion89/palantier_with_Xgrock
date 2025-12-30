import os
import asyncio
from dotenv import load_dotenv
from xai_sdk import AsyncClient

# 환경 변수 로드
load_dotenv()

async def inspect_sdk():
    print("🔍 SDK 내부 구조 확인 시작...\n")
    
    try:
        api_key = os.getenv("XAI_API_KEY")
        client = AsyncClient(api_key=api_key)
        
        # 1. Collections 객체 안에 있는 모든 함수 출력
        print("=== [1] client.collections 하위 메서드 목록 ===")
        # _로 시작하는 내부 함수는 제외하고 출력
        methods = [m for m in dir(client.collections) if not m.startswith("_")]
        for m in methods:
            print(f" - {m}")
            
        print("\n=== [2] client.files 하위 메서드 목록 ===")
        methods = [m for m in dir(client.files) if not m.startswith("_")]
        for m in methods:
            print(f" - {m}")

        # 2. Chat 관련 (Tool 에러 해결을 위해)
        print("\n=== [3] client.chat 하위 메서드 목록 ===")
        methods = [m for m in dir(client.chat) if not m.startswith("_")]
        for m in methods:
            print(f" - {m}")
            
    except Exception as e:
        print(f"❌ 확인 중 에러 발생: {e}")

if __name__ == "__main__":
    asyncio.run(inspect_sdk())