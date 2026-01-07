#chap10/visual_style_prep.cypher

// =========================================================
// 1. 실습용 시나리오 데이터 생성 (Data Setup)
// =========================================================
// 상황: 르네사스 공장 화재 -> 도요타(위험), 닛산(주의) -> 혼다(반사이익/안전)

// 초기화
MATCH (n) DETACH DELETE n;

// 노드 및 관계 생성
CREATE (event:Event {name: 'Fire Incident', severity: 1.0})
CREATE (facility:Facility {name: 'Naka Factory'})
CREATE (renesas:Company {name: 'Renesas', ticker: '6723.T'})

// 피해 기업 (Victims)
CREATE (toyota:Company {name: 'Toyota', ticker: '7203.T', risk_score: 0.95}) // High Risk
CREATE (nissan:Company {name: 'Nissan', ticker: '7201.T', risk_score: 0.55}) // Medium Risk

// 경쟁사 (Substitute/Safe Haven)
CREATE (honda:Company {name: 'Honda', ticker: '7267.T', risk_score: 0.1}) 

// 관계 연결
CREATE (event)-[:STRUCK]->(facility)
CREATE (facility)<-[:OWNS]-(renesas)
CREATE (renesas)-[:SUPPLIES]->(toyota)
CREATE (renesas)-[:SUPPLIES]->(nissan)
CREATE (toyota)-[:COMPETES_WITH]->(honda);


// =========================================================
// 2. Bloom 스타일링 규칙 적용 (Rule Application)
// =========================================================

// [Rule 1] 이벤트 진원지 (Ground Zero)
// 조건: Event 노드와 직접 연결된 Facility
// 스타일: 검은색 (#000000), 중요도 'Critical'
MATCH (e:Event)-[]-(f:Facility)
SET e.ui_class = 'GroundZero', e.ui_color = '#000000',
    f.ui_class = 'GroundZero', f.ui_color = '#000000';

// [Rule 2] 전염 구역 (Contagion Zone)
// 조건: RiskScore에 따른 색상 분기
MATCH (c:Company) WHERE c.risk_score IS NOT NULL
WITH c
CASE 
  WHEN c.risk_score > 0.8 THEN ['#FF0000', 'HighRisk_Sell']   // 밝은 빨간색
  WHEN c.risk_score >= 0.4 THEN ['#FFA500', 'MedRisk_Watch']  // 주황색
  ELSE ['#CCCCCC', 'LowRisk']                                 // 회색 (기본)
END AS style_props
SET c.ui_color = style_props[0],
    c.ui_class = style_props[1];

// [Rule 3] 안전 지대 (Safe Haven)
// 조건: 피해 기업(HighRisk)과 경쟁 관계(COMPETES_WITH)에 있는 기업
MATCH (victim:Company)-[:COMPETES_WITH]-(safe:Company)
WHERE victim.risk_score > 0.8
SET safe.ui_class = 'SafeHaven', safe.ui_color = '#00FF00'; // 초록색

// =========================================================
// 3. 결과 확인
// =========================================================
MATCH (n) 
RETURN n.name, n.ui_class, n.ui_color, n.risk_score;