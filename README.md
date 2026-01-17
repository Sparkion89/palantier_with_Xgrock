
# My Palantir: AI 기반 금융 지식 그래프 플랫폼 🧠📊

**My Palantir**는 Neo4j 지식 그래프(Knowledge Graph)와 최신 LLM(vLLM, Grok)을 결합하여 금융 시장의 내러티브, 공급망 리스크, 그리고 ETF 자금 흐름을 분석하고 시각화하는 개인용 인텔리전스 플랫폼입니다.

단순한 데이터 조회를 넘어, 시장의 '맥락(Context)'을 이해하고 연쇄 작용을 시뮬레이션하여 선제적인 리스크 대응(OODA Loop)을 가능하게 합니다.

---

## ✨ 주요 기능 (Key Features)

1. **지식 그래프 구축 (Knowledge Graph Construction)**
* Neo4j를 기반으로 기업, ETF, 뉴스, 내러티브 간의 다차원 관계를 모델링합니다.


2. **실시간 내러티브 정찰 (Narrative Scout)**
* xAI(Grok) API를 활용하여 X(Twitter) 등 소셜 미디어에서 급부상하는 금융 내러티브를 실시간으로 감지하고 구조화합니다.


3. **바이럴 확산 분석 (Viral Coefficient Analysis)**
* 특정 내러티브의 K-factor(확산 계수)를 계산하여 단순 노이즈인지, 시장을 흔들 '신호'인지 판별합니다.


4. **공급망 리스크 시뮬레이션 (Supply Chain Risk Simulation)**
* 특정 공급사(Supplier)의 이슈가 상위 기업(예: 삼성전자)에 미치는 파급 효과를 그래프 탐색을 통해 계산합니다.


5. **ETF 자금 폭포수 시각화 (Liquidity Waterfall)**
* ETF 자금 유출입이 개별 종목의 수급에 미치는 '중첩 효과'를 분석하고, 이를 시각화하여 매수/매도 시그널을 생성합니다.



---

## 🛠 아키텍처 및 기술 스택 (Tech Stack)

* **Database:** Neo4j Enterprise (Graph Database)
* **AI/LLM:**
* **vLLM:** 로컬 추론 엔진 (NVIDIA GPU 가속)
* **xAI (Grok):** 실시간 웹 검색 및 내러티브 추출


* **Language:** Python 3.10+
* **Libraries:** `neo4j`, `xai-sdk`, `networkx`, `matplotlib`, `yfinance`
* **Infra:** Docker & Docker Compose

---

## 🚀 설치 및 시작 가이드 (Installation)

### 1. 사전 준비 사항

* **Docker & Docker Compose** 설치
* **NVIDIA GPU 드라이버** (vLLM 사용 시 필수)
* **Python 3.10** 이상

### 2. 저장소 복제 (Clone)

```bash
git clone https://github.com/netschool-kr/my-palantier.git
cd my-palantier

```

### 3. 환경 변수 설정 (.env)

프로젝트 루트에 `.env` 파일을 생성하고 아래 내용을 채워주세요.

```env
# Neo4j 설정
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password_here

# AI API 설정
XAI_API_KEY=your_xai_api_key_here
HUGGING_FACE_HUB_TOKEN=your_hf_token_here

# 기타 설정
LLM_MODEL_NAME=casperhansen/deepseek-r1-distill-llama-70b-awq

```

### 4. 인프라 실행 (Docker)

Neo4j 데이터베이스와 vLLM 추론 엔진을 실행합니다.

```bash
docker compose up -d

```

* **Neo4j Browser:** `http://localhost:7474`
* **vLLM API:** `http://localhost:8000`

### 5. Python 패키지 설치

```bash
pip install -r requirements.txt

```

*(참고: `requirements.txt`에는 neo4j, xai-sdk, networkx, matplotlib, yfinance, python-dotenv 등이 포함되어야 합니다.)*

---

## 📖 모듈별 사용법 (Usage)

### 📡 챕터 5: 시장 정찰 (Narrative Scout)

시장의 주요 키워드(예: "NVDA overheating")를 검색하여 내러티브를 추출하고 DB에 적재합니다.

```bash
python src/chap5/narrative_scout.py

```

### 🦠 챕터 6: 바이럴 분석 (Viral Analysis)

적재된 내러티브의 확산 속도(Velocity)와 감정 강도(Sentiment)를 분석하여 K-Factor를 산출합니다.

```bash
python src/chap6/viral.py

```

### 🏭 챕터 6: 공급망 리스크 시뮬레이터

공급망의 특정 지점에서 발생한 리스크가 어떻게 전파되는지 시뮬레이션합니다.

```bash
python src/chap6/risk_biz_simulator.py

```

> **결과:** `risk_simulation_result.png` 파일로 리스크 전파 경로가 시각화되어 저장됩니다.

### 🌊 챕터 7: ETF 유동성 분석 (Liquidity Waterfall)

ETF 자금 흐름 데이터를 수집하고, '자금의 폭포수' 효과를 시각화하여 대응 전략(OODA Loop)을 수립합니다.

```bash
# 1단계: 데이터 수집 및 적재
python src/chap7/ingest_etf_data.py

# 2단계: 시각화 및 대응 시그널 생성
python src/chap7/liquidity_waterfall.py

```

> **결과:** `liquidity_waterfall.png` 이미지가 생성되며, 터미널에 `🔴 SELL` 또는 `🟢 BUY` 시그널이 출력됩니다.

---

## 📂 디렉토리 구조 (Directory Structure)

```
my-palantier/
├── docker-compose.yml       # Neo4j 및 vLLM 컨테이너 설정
├── .env                     # 환경 변수 (API 키 등)
├── requirements.txt         # 파이썬 의존성 목록
├── data/                    # Neo4j 데이터 마운트 경로
└── src
    ├── __init__.py
    ├── api_clients
    │   ├── __init__.py
    │   ├── __pycache__
    │   │   ├── collections.cpython-310.pyc
    │   │   └── collections.cpython-313.pyc
    │   ├── collection_manager.py
    │   ├── data
    │   │   └── raw_documents
    │   │       └── tesla_10k.pdf
    │   └── xai_client.py
    ├── chap10
    │   ├── __pycache__
    │   │   ├── blast_radius_analyzer.cpython-312.pyc
    │   │   └── generate_scenario_data.cpython-312.pyc
    │   ├── blast_radius_analyzer.py
    │   ├── calc_blast_radius.cypher
    │   ├── event_scout_agent.py
    │   ├── execute_supply_chain_strategy.py
    │   ├── generate_scenario_data.py
    │   ├── schema_init.py
    │   └── visual_style_prep.cypher
    ├── chap11
    │   ├── analyze_director_factions.py
    │   ├── analyze_inheritance_play.py
    │   ├── analyze_power_rank.py
    │   ├── detect_circular_ownership.py
    │   ├── entity_resolution.py
    │   ├── governance_scout.py
    │   ├── initialize_schema.py
    │   └── screen_activist_targets.py
    ├── chap12
    │   ├── generate_strategic_report.py
    │   └── macro_ontology_engine.py
    ├── chap13
    │   └── kinetic_execution_engine.py
    ├── chap4
    │   ├── __pycache__
    │   │   └── schema.cpython-312.pyc
    │   ├── loader.py
    │   └── schema.py
    ├── chap5
    │   └── ingestion_agent.py
    ├── chap6
    │   ├── narrative_scout.py
    │   ├── risk_biz_simulator.py
    │   └── viral.py
    ├── chap7
    │   ├── __pycache__
    │   │   └── etf_ingestion.cpython-312.pyc
    │   ├── etf_ingestion.py
    │   ├── flow_impact_analyzer.py
    │   ├── ingest_etf_data.py
    │   └── liquidity_waterfall.py
    ├── chap8
    │   └── research_agent.py
    ├── chap9
    │   └── local_model_arena.py
    ├── config.py
    ├── graph_engine
    │   ├── __init__.py
    │   ├── connection.py
    │   └── schema.py
    ├── integration_test.py
    ├── local_reasoning
    │   ├── __init__.py
    │   └── ollama_agent.py
    └── main.py

```

---

## ⚠️ 주의 사항 & 문제 해결

* **Neo4j 연결 오류:** Docker 컨테이너가 완전히 실행될 때까지 시간이 걸릴 수 있습니다. `docker ps`로 상태를 확인하세요.
* **vLLM GPU 메모리:** `docker-compose.yml`에서 GPU 메모리 할당 설정(`gpu-memory-utilization`)을 본인의 하드웨어에 맞게 조정해야 할 수 있습니다.
* **APOC 플러그인:** 그래프 알고리즘 사용을 위해 Neo4j의 APOC 플러그인이 활성화되어 있어야 합니다. (Docker 설정에 이미 포함됨)

---

**License:** MIT License

**Author:** [SamChungHwang / NetSchool]