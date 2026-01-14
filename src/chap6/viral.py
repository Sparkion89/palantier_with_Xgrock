import os
import numpy as np
from neo4j import GraphDatabase
from datetime import datetime, timedelta
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

class ViralMetricEngine:
    """
    Neo4j에 저장된 내러티브 데이터를 분석하여 바이럴 계수(K-factor)를 산출하는 엔진
    """
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def calculate_k_factor(self, narrative_id: str) -> float:
        """
        특정 내러티브의 K-factor를 계산합니다.
        
        Algorithm:
        K = (평균 참여도 / 시간 경과) * 감정 강도 * (인플루언서 가중치)
        """
        # Cypher 쿼리: 해당 내러티브에 연결된 최근 1시간 내의 포스트 집계
        query = """
        MATCH (n:Narrative {id: $nid})<--(p:Post)
        WHERE p.created_at > datetime() - duration('PT1H') // 최근 1시간 데이터만 대상
        
        WITH n, collect(p) as posts
        
        // 1. Volume & Velocity 계산
        WITH n, posts, size(posts) as volume
        
        // 2. Engagement (참여도) 합산
        WITH n, volume, 
             reduce(s = 0, x in posts | s + x.engagement) as total_engagement,
             // 인플루언서 가중치: 팔로워 수가 많은 유저의 포스트가 있는지 확인 (간소화된 로직)
             reduce(i = 1.0, x in posts | i + case when x.author_followers > 100000 then 0.5 else 0 end) as influencer_boost
             
        RETURN volume, 
               total_engagement, 
               n.sentiment_score as sentiment,
               influencer_boost
        """
        
        with self.driver.session() as session:
            result = session.run(query, nid=narrative_id).single()
            
            # 데이터가 없으면 0 반환 (아직 확산 전)
            if not result or result['volume'] == 0:
                return 0.0
            
            volume = result['volume']
            engagement = result['total_engagement']
            sentiment_intensity = abs(result['sentiment']) # -1~1 사이 값의 절대값 (강도)
            influencer_weight = result['influencer_boost']
            
            # [핵심 알고리즘 구현]
            # Velocity Proxy: 포스트 당 평균 참여도 (Average Engagement per Post)
            # 트윗 하나가 얼마나 많은 리트윗(복제)을 낳았는가?
            velocity = engagement / volume 
            
            # Conversion Proxy: 감정의 강도
            # 감정이 격할수록 사람들은 반응(매매/공유)할 확률이 높음
            conversion = sentiment_intensity 
            
            # K-factor 산출 공식 적용
            # 기본 K = velocity * conversion
            # 인플루언서 보정 적용
            k_factor = (velocity * conversion) * np.log1p(influencer_weight)
            
            return round(k_factor, 2)

    def update_graph_risk(self, narrative_id: str, k_factor: float):
            """
            계산된 K-factor를 그래프 노드에 업데이트하고, 임계치 초과 시 경고 플래그 설정
            """
            # 리스크 등급 분류
            risk_level = "Normal"
            if k_factor > 5.0: risk_level = "Critical" # 즉각적인 대응 필요
            elif k_factor > 1.5: risk_level = "Warning" # 모니터링 강화
            
            query = """
            MATCH (n:Narrative {id: $nid})
            SET n.k_factor = $k, 
                n.risk_level = $level, 
                n.last_analyzed = datetime()
            
            // 리스크 레벨이 Critical이면 별도의 Alert 노드와 연결 (이력 관리)
            WITH n
            WHERE n.risk_level = 'Critical'
            MERGE (a:Alert {date: date()})
            
            // [수정] MERGE는 관계 타입을 반드시 명시해야 합니다. 
            // (n)-->(a) 대신 (n)-[:TRIGGERS]->(a) 처럼 관계명(:TYPE)을 넣어주세요.
            MERGE (n)-[:TRIGGERS]->(a)
            
            RETURN n.topic, n.risk_level
            """
            with self.driver.session() as session:
                record = session.run(query, nid=narrative_id, k=k_factor, level=risk_level).single()
                if record:
                    print(f"✅ Narrative Analysis Complete: '{record['n.topic']}' -> K={k_factor} ({record['n.risk_level']})")

# ---------------------------------------------------------
# [사용 예시]
# ---------------------------------------------------------
if __name__ == "__main__":
    # DB 연결 정보 설정 (환경 변수 사용 권장)
    engine = ViralMetricEngine(os.getenv("NEO4J_URI"), os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
    
    # 예: 테슬라 배터리 화재 관련 내러티브 ID 분석
    # 실제로는 모든 활성 내러티브에 대해 루프를 돌며 실행
    target_nid = "narrative_67b3d3c9"
    
    k_val = engine.calculate_k_factor(target_nid)
    engine.update_graph_risk(target_nid, k_val)
