from pydantic import BaseModel, Field
from typing import List, Optional

# ---------------------------------------------------------
# Pydantic 모델(BaseModel)을 사용하여 데이터의 "생김새(구조)"를 정의하는 곳입니다.
# 이렇게 구조를 미리 짜두면, 프론트엔드로 데이터를 보낼 때
# 실수로 이름이 틀리거나 데이터 형식이 어긋나는 것을 막아줍니다!
# ---------------------------------------------------------

# 1. 충전소 검색 결과를 담는 데이터 구조
class StationSearchResponse(BaseModel):
    statId: str = Field(..., description="충전소 ID (한전 API의 csId에 해당)")
    statNm: str = Field(..., description="충전소 이름 (한전 API의 csNm에 해당)")
    addr: str = Field(..., description="충전소 주소")
    lat: float = Field(..., description="위도(Latitude) - 지도의 세로 위치")
    lng: float = Field(..., description="경도(Longitude) - 지도의 가로 위치")
    distance_km: Optional[float] = Field(None, description="현재 위치로부터의 거리(km)")

# 2. 충전소 안에 있는 "개별 충전기 1대"의 상태 정보를 담는 데이터 구조
class ChargerDetail(BaseModel):
    chgerId: str = Field(..., description="충전기 ID (기기 번호)")
    # 한국전력공사(KEPCO) 기준 충전기 타입 설명 업데이트
    chgerType: str = Field(..., description="충전기 타입 (1: 완속, 2: 급속)")
    # 한국전력공사(KEPCO) 기준 상태 설명 업데이트
    stat: str = Field(..., description="충전기 상태 (1: 충전가능, 2: 충전중, 3: 고장/점검, 4: 통신장애, 5: 통신미연결, 6: 충전종료, 7: 계획정지)")
    statNm: str = Field(..., description="충전기 상태명 (예: '충전중', '충전가능')")

# 3. 인공지능(LightGBM) 시뮬레이터가 계산한 '최종 혼잡도 예측 결과'를 담는 데이터 구조
class PredictionResponse(BaseModel):
    # 충전소 기본 정보
    statId: str = Field(..., description="충전소 ID")
    statNm: str = Field(..., description="충전소 이름")
    addr: str = Field(..., description="충전소 주소")
    lat: float = Field(..., description="위도")
    lng: float = Field(..., description="경도")
    
    # 충전기 개수 통계 정보
    totalChargers: int = Field(..., description="총 충전기 대수")
    chargingChargers: int = Field(..., description="현재 누군가 충전 중인 대수")
    availableChargers: int = Field(..., description="현재 텅 비어서 사용 가능한 대수")
    brokenChargers: int = Field(..., description="현재 고장 났거나 점검 중인 대수")
    
    # AI 예측 결과 정보
    predictionProbability: float = Field(..., description="1~2시간 뒤 꽉 찰 확률 (0.0=0% ~ 1.0=100%)")
    riskLevel: str = Field(..., description="혼잡 위험도 등급 영어명 (Safe / Moderate / Full)")
    riskLevelKo: str = Field(..., description="혼잡 위험도 등급 한글명 (원활 / 혼잡 / 만차)")
    
    # 업데이트 시간 및 상세 리스트
    updatedTime: str = Field(..., description="한전 API 기준 최신 업데이트 시간")
    chargers: List[ChargerDetail] = Field(default=[], description="충전소 안에 있는 모든 개별 충전기의 상세 목록")
