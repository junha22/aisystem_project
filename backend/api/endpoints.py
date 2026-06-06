from fastapi import APIRouter, Query, HTTPException
from typing import List
from backend.schemas.predict import StationSearchResponse, PredictionResponse
from backend.services.open_api import get_stations_by_keyword, get_station_realtime_detail
from backend.core.predictor import predictor

# 기능별로 인터넷 주소(URL)를 나누어주기 위한 라우터 도구입니다.
router = APIRouter()

# 1. 충전소 검색 API (/api/search)
# 웹 브라우저나 프론트엔드에서 검색어를 보내면 이 함수가 실행됩니다.
# 반환되는 데이터의 모양(response_model)을 StationSearchResponse 리스트로 지정합니다.
@router.get("/search", response_model=List[StationSearchResponse])
async def search_stations(
    # Query(...)는 사용자가 반드시 입력해야 하는 값임을 의미합니다.
    keyword: str = Query(..., min_length=1, description="검색할 충전소명 또는 주소 키워드")
):
    """
    충전소 이름 또는 주소 키워드를 통해 충전소를 검색합니다.
    """
    try:
        # open_api.py에 있는 검색 함수를 호출하여 한국전력공사 API 또는 가상 데이터에서 검색합니다.
        stations = await get_stations_by_keyword(keyword)
        return stations
    except Exception as e:
        # 에러가 발생하면 서버 내부 오류(HTTP 500)라는 신호와 함께 에러 내용을 알려줍니다.
        raise HTTPException(status_code=500, detail=f"검색 처리 중 오류가 발생했습니다: {str(e)}")

# 1.5. 현재 위치 기반 충전소 5개 검색 API (/api/search/location)
@router.get("/search/location", response_model=List[StationSearchResponse])
async def search_stations_location(
    lat: float = Query(..., description="사용자 현재 위도"),
    lng: float = Query(..., description="사용자 현재 경도")
):
    """
    사용자의 위도/경도를 기반으로 주소를 찾은 뒤, 가장 가까운 충전소 5개를 반환합니다.
    """
    try:
        from backend.services.open_api import get_stations_by_location
        stations = await get_stations_by_location(lat, lng)
        return stations
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"위치 기반 검색 중 오류가 발생했습니다: {str(e)}")

# 2. 혼잡도 예측 및 상세 정보 API (/api/predict)
@router.get("/predict", response_model=PredictionResponse)
async def predict_congestion(
    statId: str = Query(..., description="조회 및 혼잡도 예측 대상 충전소 ID"),
    addr: str = Query("", description="해당 충전소의 주소 (한국전력공사 API 조회용)")
):
    """
    실시간 공공 API 데이터와 가상의 머신러닝(LightGBM) 시뮬레이터를 활용해 
    1~2시간 뒤 해당 충전소가 꽉 찰 확률(만차 확률)을 계산해서 돌려줍니다.
    """
    try:
        # [1단계] 충전소의 실시간 기기 상태 정보 가져오기
        station_detail = await get_station_realtime_detail(statId, addr)
        
        chargers = station_detail["chargers"] # 충전기 리스트
        total_chargers = len(chargers)        # 총 충전기 개수
        
        # [2단계] 각 충전기들이 지금 어떤 상태인지 개수를 셉니다. (한국전력공사 코드 기준)
        # - 충전중인 기기: '2'번 코드
        # - 비어있어서 충전가능한 기기: '1'번 코드
        # - 고장났거나, 점검중이거나, 통신이 끊긴 기기: '3', '4', '5', '7'번 코드
        charging_chargers = sum(1 for c in chargers if c.stat == "2")
        available_chargers = sum(1 for c in chargers if c.stat == "1")
        broken_chargers = sum(1 for c in chargers if c.stat in ["3", "4", "5", "7"])
        
        # [2.5단계] 충전기 유형(완속/급속) 추출 (첫 번째 기기 기준, 1: 완속, 2: 급속)
        charge_tp = int(chargers[0].chargeTp) if chargers and hasattr(chargers[0], "chargeTp") and chargers[0].chargeTp.isdigit() else 1

        # [3단계] 인공지능(LightGBM) 시뮬레이터 가동!
        prob, risk_en, risk_ko = await predictor.predict_probability(
            stat_id=statId,
            stat_nm=station_detail["statNm"],
            addr=station_detail["addr"],
            lat=float(station_detail["lat"]),
            lng=float(station_detail["lng"]),
            total_chargers=total_chargers,
            charging_chargers=charging_chargers,
            broken_chargers=broken_chargers,
            charge_tp=charge_tp
        )
        
        # [4단계] 구한 모든 데이터(기본 정보 + 현재 상태 + 미래 예측 결과)를 하나로 예쁘게 포장해서 프론트엔드로 반환합니다.
        return PredictionResponse(
            statId=station_detail["statId"],
            statNm=station_detail["statNm"],
            addr=station_detail["addr"],
            lat=station_detail["lat"],
            lng=station_detail["lng"],
            totalChargers=total_chargers,
            chargingChargers=charging_chargers,
            availableChargers=available_chargers,
            brokenChargers=broken_chargers,
            predictionProbability=prob,     # 머신러닝이 예측한 확률
            riskLevel=risk_en,              # 영어 등급 (예: Safe, Moderate)
            riskLevelKo=risk_ko,            # 한글 등급 (예: 원활, 혼잡)
            updatedTime=station_detail["updatedTime"],
            chargers=chargers               # 개별 충전기 목록 상세 데이터
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"혼잡도 예측 중 오류가 발생했습니다: {str(e)}")
