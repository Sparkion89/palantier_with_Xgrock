# check_params.py
import os
from dotenv import load_dotenv
from xai_sdk import AsyncClient
import asyncio

load_dotenv()

async def print_help():
    api_key = os.getenv("XAI_API_KEY")
    client = AsyncClient(api_key=api_key)
    
    print("========================================")
    print("🔎 search 함수 도움말 확인")
    print("========================================")
    # help() 함수를 사용하면 라이브러리 작성자가 적어둔 파라미터 설명을 볼 수 있습니다.
    help(client.collections.search)

if __name__ == "__main__":
    asyncio.run(print_help())