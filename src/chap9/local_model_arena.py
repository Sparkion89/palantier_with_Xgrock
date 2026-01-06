# chap9/local_model_arena.py
import os
import time
import requests
import json
from typing import Optional
from dotenv import load_dotenv  # [필수] pip install python-dotenv

# 1. 환경 변수 로드 (.env 파일이 같은 경로에 있어야 함)
load_dotenv()

# 2. API 주소 설정
# .env에 LLM_API_BASE가 있으면 그걸 쓰고, 없으면 기본값(localhost) 사용
API_BASE_URL = os.getenv("LLM_API_BASE", "http://localhost:8000/v1")


# 금융 추론 테스트 프롬프트
TEST_PROMPT = """
[상황] 연준(Fed)이 금리를 0.25%p 인상했고, 동시에 유가는 5% 급락했습니다.
[질문] 이 상황이 '국내 조선주'와 '항공주'에 미칠 영향을 논리적으로 분석하고, 
포트폴리오 비중 조절 전략을 제시하시오. (생각의 과정을 먼저 서술할 것)
"""

def wait_for_server():
    """서버가 준비될 때까지 대기 (Health Check)"""
    print("⏳ Docker vLLM Server 연결 확인 중...")
    url = f"{API_BASE_URL}/models"
    
    for i in range(120): # 최대 10분 대기 (모델 로딩 시간 고려)
        try:
            response = requests.get(url)
            if response.status_code == 200:
                model_id = response.json()['data'][0]['id']
                print(f"✅ Server Ready! (Detected Model: {model_id})")
                return model_id
        except requests.exceptions.ConnectionError:
            pass
        
        if i % 5 == 0:
            print(f"   ... 서버 응답 대기 중 ({i}초 경과)")
        time.sleep(5)
    
    raise TimeoutError("❌ 서버 연결 실패. 'docker compose up -d'가 실행되었는지 확인하세요.")

def run_benchmark(model_name: str):
    """추론 요청 및 시간 측정"""
    url = f"{API_BASE_URL}/chat/completions"
    payload = {
        "model": model_name,
        "messages": [
            {"role": "user", "content": TEST_PROMPT}
        ],
        "temperature": 0.6,
        "max_tokens": 2048
    }
    
    print(f"\n🚀 Benchmarking Model: {model_name}")
    print("   (Reasoning 진행 중... 잠시만 기다려주세요)")

    start_time = time.time()
    try:
        response = requests.post(url, json=payload).json()
    except Exception as e:
        print(f"❌ 요청 실패: {e}")
        return

    end_time = time.time()
    
    # 응답 파싱
    if 'choices' not in response:
        print("❌ 에러 응답:", response)
        return

    content = response['choices'][0]['message']['content']
    
    # 토큰 정보 (usage 필드가 없을 경우 대비)
    usage = response.get('usage', {})
    completion_tokens = usage.get('completion_tokens', 0)
    
    if completion_tokens == 0:
        # 토큰 정보가 없으면 대략적인 글자 수로 추산 (비정확할 수 있음)
        completion_tokens = len(content) / 4 

    duration = end_time - start_time
    tps = completion_tokens / duration
    
    print(f"\n📊 결과 리포트: {model_name}")
    print(f"⏱️ 소요 시간: {duration:.2f}s")
    print(f"⚡ 생성 속도: {tps:.2f} tokens/s")
    print(f"📝 생성된 토큰: {completion_tokens}")
    print("-" * 30)
    print("🤖 모델 답변 요약:")
    print(content[:700] + "...\n(후략)")
    print("=" * 60)

def main():
    try:
        # 1. 현재 Docker에 떠 있는 모델을 자동 감지
        active_model = wait_for_server()
        
        # 2. 벤치마크 수행
        run_benchmark(active_model)
        
    except KeyboardInterrupt:
        print("\n🛑 테스트 중단됨.")
    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")

if __name__ == "__main__":
    main()