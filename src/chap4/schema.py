# src/chap4/schema.py
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator 

class Entity(BaseModel):
    """지식 그래프의 노드(Node) 객체"""
    name: str = Field(..., description="엔티티의 고유 명칭 (예: 삼성전자)")
    type: str = Field(..., description="엔티티 유형 (Company, Person, Technology 등)")
    description: Optional[str] = None

    # @validator 대신 @field_validator를 사용합니다.
    @field_validator('name')
    @classmethod  # Pydantic V2에서는 명시적으로 classmethod로 선언하는 것이 좋습니다 (생략 가능하지만 권장)
    def normalize_name(cls, v: str) -> str:
        return v.strip()  # 이름 앞뒤 공백 제거

class Relationship(BaseModel):
    """지식 그래프의 엣지(Edge) 객체"""
    source: str = Field(..., description="관계의 주체 (출발 노드)")
    target: str = Field(..., description="관계의 대상 (도착 노드)")
    relation_type: str = Field(..., description="관계 유형 (SUPPLIES_TO 등)")
    properties: Dict[str, Any] = Field(default_factory=dict, description="관계의 세부 속성")

class KnowledgeGraphData(BaseModel):
    """추출된 지식 데이터의 컨테이너"""
    source_document: Optional[str] = None
    entities: List[Entity]
    relationships: List[Relationship] # List[Relationship]으로 닫아주었습니다.