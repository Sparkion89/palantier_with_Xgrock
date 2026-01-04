#chap9/local_model_arena.py
import os
import time
import requests
import subprocess
from typing import List

# 테스트할 모델 리스트 (HuggingFace ID)
CANDIDATE_MODELS =

# 금융 추론 테스트 프롬프트
TEST_PROMPT = """
[상황] 연준(Fed)이 금리를 0.25%p 인상했고, 동시에 유가는 5% 급락했습니다.
[질문] 이 상황이 '국내 조선주'와 '항공주'에 미칠 영향을 논리적으로 분석하고, 
포트폴리오 비중 조절 전략을 제시하시오. (생각의 과정을 먼저 서술할 것)
"""

def serve_model(model_name: str):
    """vLLM 서버를 백그라운드에서 실행"""
    print(f"\n🚀 Loading Model: {model_name}...")
    # vLLM 프로세스 실행 (포트 8000)
    process = subprocess.Popen(, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # 서버가 뜰 때까지 대기 (Health check)
    print("⏳ Waiting for server to be ready...")
    for _ in range(60): # 최대 5분 대기
        try:
            if requests.get("http://localhost:8000/health").status_code == 200:
                print("✅ Server Ready!")
                return process
        except:
            time.sleep(5)
    return process

def run_benchmark(model_name: str):
    """추론 요청 및 시간 측정"""
    url = "http://localhost:8000/v1/chat/completions"
    payload = {
        "model": model_name,
        "messages":,
        "temperature": 0.6,
        "max_tokens": 2048
    }
    
    start_time = time.time()
    response = requests.post(url, json=payload).json()
    end_time = time.time()
    
    content = response['choices']['message']['content']
    total_tokens = response['usage']['total_tokens']
    duration = end_time - start_time
    tps = total_tokens / duration
    
    print(f"\n📊 {model_name}")
    print(f"⏱️ Time: {duration:.2f}s | Speed: {tps:.2f} tok/s")
    print("-" * 30)
    print(content[:500] + "...\n(후략)")
    print("=" * 60)

def main():
    for model in CANDIDATE_MODELS:
        server_process = serve_model(model)
        try:
            run_benchmark(model)
        finally:
            print(f"🛑 Stopping {model}...")
            server_process.terminate()
            server_process.wait()
            time.sleep(10) # GPU 메모리 정리 대기

if __name__ == "__main__":
    main()
