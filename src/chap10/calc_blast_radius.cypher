#chap10/calc_blast_radius.cypher
// 파라미터: $facility_name (예: 'Naka Factory'), $event_severity (0.0 ~ 1.0)

// 1. 이벤트 진원지(Facility)와 소유 기업(Supplier) 식별
MATCH (source:Facility {name: $facility_name})<--(supplier:Company)

// 2. 그래프에 이벤트 노드 생성 및 연결 (시각화 및 기록용)
MERGE (e:Event {id: randomUUID(), type: 'Disruption', severity: $event_severity})
MERGE (source)-->(e)

// 3. 충격의 하류 전파 (Downstream Propagation) - 최대 5 Hop
// 중요도가 'High' 또는 'Medium'인 경로만 추적하여 노이즈 제거
WITH supplier, $event_severity AS initial_shock
MATCH path = (supplier)-->(downstream:Company)
WHERE ALL(r IN relationships(path) WHERE r.criticality IN ['High', 'Medium'])

// 4. 경로(Path)를 따라 리스크 점수 누적 계산 (Reduce 함수 활용)
WITH downstream, path, initial_shock,
     reduce(score = initial_shock, r IN relationships(path) | 
            score * r.dependency * (CASE r.criticality WHEN 'High' THEN 1.5 ELSE 0.8 END)) AS raw_impact

// 5. 유의미한 충격(Impact > 0.1)만 필터링
WHERE raw_impact > 0.1

// 6. 결과 반환: 최종 타격 기업, 거리, 리스크 점수, 전파 경로
RETURN downstream.name AS Ticker,
       downstream.sector AS Sector,
       length(path) AS Distance,
       raw_impact AS RiskScore,
       [n IN nodes(path) | n.name] AS SupplyChainPath
ORDER BY raw_impact DESC
LIMIT 20;

