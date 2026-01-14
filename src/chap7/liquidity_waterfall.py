#chap7/liquidity_waterfall.py
import os
import numpy as np
import networkx as nx
import matplotlib.pyplot as plt
from dotenv import load_dotenv
from neo4j import GraphDatabase

# 환경 변수 로드
load_dotenv()

class LiquidityWaterfallViz:
    """
    Neo4j Bloom의 시각화 규칙(Rule-based Styling)을 
    Python Matplotlib 환경에서 시뮬레이션하는 클래스
    """
    def __init__(self):
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def inject_red_day_scenario(self):
        """
        [7.7.2 시나리오] 반도체 섹터의 붉은 날 시뮬레이션 데이터 생성
        SOXL, SMH 등에서 대규모 자금이 유출되는 상황 연출
        """
        print("🌪️ 시나리오 로딩: '반도체 섹터의 붉은 날' 데이터 주입 중...")
        
        # [수정] 쿼리를 분리하여 순차적으로 실행합니다.
        
        # 1. 초기화 쿼리
        clear_query = "MATCH (n) DETACH DELETE n"
        
        # 2. 데이터 생성 쿼리 (세미콜론 없이 한 번에 실행 가능한 CREATE 문)
        create_query = """
        CREATE (soxl:ETF {ticker: 'SOXL', last_flow: -500000000, leverage: 3.0})
        CREATE (smh:ETF {ticker: 'SMH', last_flow: -300000000, leverage: 1.0})
        CREATE (xlk:ETF {ticker: 'XLK', last_flow: -200000000, leverage: 1.0})
        CREATE (spy:ETF {ticker: 'SPY', last_flow: 100000000, leverage: 1.0})

        CREATE (nvda:Company {ticker: 'NVDA', name: 'NVIDIA', last_price: 120.0, avg_daily_volume: 50000000})
        CREATE (amd:Company {ticker: 'AMD', name: 'AMD', last_price: 170.0, avg_daily_volume: 40000000})
        CREATE (avgo:Company {ticker: 'AVGO', name: 'Broadcom', last_price: 1300.0, avg_daily_volume: 3000000})

        CREATE (soxl)-[:HOLDS {weight: 0.08}]->(nvda)
        CREATE (soxl)-[:HOLDS {weight: 0.07}]->(amd)
        CREATE (soxl)-[:HOLDS {weight: 0.06}]->(avgo)

        CREATE (smh)-[:HOLDS {weight: 0.15}]->(nvda)
        CREATE (smh)-[:HOLDS {weight: 0.10}]->(avgo)

        CREATE (xlk)-[:HOLDS {weight: 0.05}]->(nvda)
        CREATE (xlk)-[:HOLDS {weight: 0.04}]->(amd)
        
        CREATE (spy)-[:HOLDS {weight: 0.01}]->(nvda)
        """
        
        with self.driver.session() as session:
            # 1단계: 기존 데이터 삭제 실행
            session.run(clear_query)
            
            # 2단계: 새 데이터 생성 실행
            session.run(create_query)

    def fetch_and_visualize(self, filename="liquidity_waterfall.png"):
        """
        데이터를 조회하고 Bloom 스타일 규칙을 적용하여 시각화
        """
        print("🎨 자금의 폭포수(Liquidity Waterfall) 그리는 중...")
        
        # 1. 데이터 조회 및 압력 계산 쿼리
        query = """
        MATCH (e:ETF)-[r:HOLDS]->(c:Company)
        WITH e, c, r, e.last_flow * r.weight * coalesce(e.leverage, 1.0) AS impact
        
        // 기업별 총 압력 계산
        WITH c, collect({etf: e.ticker, flow: e.last_flow, weight: r.weight}) as sources, sum(impact) as total_pressure
        
        // 다시 ETF 정보 풀기 (엣지 그리기 위함)
        UNWIND sources as src
        RETURN src.etf as source, c.ticker as target, 
               src.flow as etf_flow, 
               src.weight as weight,
               total_pressure,
               (total_pressure / (c.avg_daily_volume * c.last_price)) * 100 as pressure_intensity
        """
        
        G = nx.DiGraph()
        
        # 스타일 속성을 저장할 딕셔너리
        node_colors = {}
        node_sizes = {}
        edge_widths = []
        edge_colors = []
        
        with self.driver.session() as session:
            results = session.run(query)
            
            for record in results:
                src = record['source']
                tgt = record['target']
                etf_flow = record['etf_flow']
                weight = record['weight']
                pressure = record['total_pressure']
                intensity = record['pressure_intensity']
                
                G.add_edge(src, tgt)
                
                # --- [Bloom 규칙 1] ETF 노드 스타일 ---
                if src not in node_colors:
                    node_colors[src] = 'skyblue' if etf_flow > 0 else 'lightcoral'
                    node_sizes[src] = np.log(abs(etf_flow)) * 150 
                
                # --- [Bloom 규칙 2] Company 노드 스타일 ---
                if tgt not in node_colors:
                    base_color = 'red' if pressure < 0 else 'green'
                    node_colors[tgt] = base_color
                    # 크기 보정: 기본 2000 + 강도 * 100
                    node_sizes[tgt] = 2000 + (abs(intensity) * 100)
                
                # --- [Bloom 규칙 3] 엣지(Edge) 스타일 ---
                edge_widths.append(weight * 15)
                edge_colors.append('gray')

        # 2. 그래프 그리기
        plt.figure(figsize=(14, 10), facecolor='#1e1e1e')
        
        pos = nx.spring_layout(G, k=0.8, seed=42) # 레이아웃 간격 조정
        
        n_color_list = [node_colors.get(n, 'gray') for n in G.nodes()]
        n_size_list = [node_sizes.get(n, 1000) for n in G.nodes()]
        
        nx.draw_networkx_nodes(G, pos, node_color=n_color_list, node_size=n_size_list, alpha=0.9, edgecolors='white')
        nx.draw_networkx_edges(G, pos, width=edge_widths, edge_color=edge_colors, alpha=0.6, arrowstyle='-|>', arrowsize=20)
        nx.draw_networkx_labels(G, pos, font_size=10, font_weight='bold', font_color='black') # 노드 라벨 검은색

        plt.title("Liquidity Waterfall: Bearish Pressure on Semiconductors", color='white', fontsize=16)
        plt.axis('off')
        
        plt.savefig(filename, bbox_inches='tight', dpi=150, facecolor='#1e1e1e')
        print(f"📸 시각화 완료: {os.path.abspath(filename)}")
        plt.close()
        
    def execute_ooda_loop(self):
        """
        [7.7.2 대응] OODA 루프 자동 대응 로직 시뮬레이션
        """
        print("\n🤖 [System] OODA Loop 대응 프로토콜 가동...")
        
        query = """
        MATCH (c:Company)
        WHERE c.avg_daily_volume IS NOT NULL
        OPTIONAL MATCH (e:ETF)-[r:HOLDS]->(c)
        WITH c, sum(e.last_flow * r.weight * coalesce(e.leverage, 1.0)) as total_pressure
        WITH c, total_pressure, (total_pressure / (c.avg_daily_volume * c.last_price)) * 100 as intensity
        
        WHERE abs(intensity) > 1.0 
        RETURN c.ticker, total_pressure, intensity
        ORDER BY abs(intensity) DESC
        """
        
        with self.driver.session() as session:
            results = session.run(query)
            print("-" * 60)
            print(f"{'TICKER':<8} | {'PRESSURE TYPE':<15} | {'INTENSITY':<10} | {'ACTION'}")
            print("-" * 60)
            
            for record in results:
                ticker = record['c.ticker']
                pressure = record['total_pressure']
                intensity = record['intensity']
                
                p_type = "🌊 SELLING" if pressure < 0 else "🚀 BUYING"
                action = "🔴 SELL / HEDGE" if pressure < 0 else "🟢 BUY / LONG"
                
                print(f"{ticker:<8} | {p_type:<15} | {abs(intensity):.2f}%{'':<5} | {action}")
            print("-" * 60)

if __name__ == "__main__":
    viz = LiquidityWaterfallViz()
    viz.inject_red_day_scenario()
    viz.fetch_and_visualize()
    viz.execute_ooda_loop()
    viz.close()