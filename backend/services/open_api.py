import logging
import httpx
import random
from datetime import datetime
from typing import List, Dict, Any, Optional
from backend.config import settings
from backend.schemas.predict import StationSearchResponse, ChargerDetail
from geopy.geocoders import Nominatim
from geopy.distance import geodesic

# 에러나 정보 메시지를 화면(콘솔)에 찍기 위한 로거(Logger)를 준비합니다.
logger = logging.getLogger(__name__)

# [백업용 가상 데이터]
# API 키가 안 맞거나, 인터넷이 끊겼거나, 한전 서버가 터졌을 때 대신 보여줄 가짜(시뮬레이션) 충전소 목록입니다.
MOCK_STATIONS = [
    {"statId": "CW0001", "statNm": "창원시청 주차장", "addr": "경상남도 창원시 성산구 중앙대로 151", "lat": 35.2281, "lng": 128.6818, "total_chargers": 6},
    {"statId": "CW0002", "statNm": "창원NC파크 주차장", "addr": "경상남도 창원시 마산회원구 삼호로 63", "lat": 35.2223, "lng": 128.5821, "total_chargers": 10},
    {"statId": "CW0003", "statNm": "마산회원구청 주차장", "addr": "경상남도 창원시 마산회원구 회원대로 356", "lat": 35.2265, "lng": 128.5744, "total_chargers": 4},
    {"statId": "CW0004", "statNm": "성산아트홀 주차장", "addr": "경상남도 창원시 성산구 중앙대로 181", "lat": 35.2312, "lng": 128.6865, "total_chargers": 8},
    {"statId": "SL0001", "statNm": "서울시청 지하주차장", "addr": "서울특별시 중구 세종대로 110", "lat": 37.5665, "lng": 126.9780, "total_chargers": 12},
    {"statId": "SL0002", "statNm": "코엑스(COEX) 지하주차장", "addr": "서울특별시 강남구 영동대로 513", "lat": 37.5124, "lng": 127.0589, "total_chargers": 16},
    {"statId": "SL0003", "statNm": "강남역 공영주차장", "addr": "서울특별시 강남구 역삼동 825-21", "lat": 37.4979, "lng": 127.0276, "total_chargers": 6},
    {"statId": "BS0001", "statNm": "부산시청 주차장", "addr": "부산광역시 연제구 중앙대로 1001", "lat": 35.1798, "lng": 129.0750, "total_chargers": 8},
    {"statId": "BS0002", "statNm": "해운대해수욕장 공영주차장", "addr": "부산광역시 해운대구 우동 620-3", "lat": 35.1587, "lng": 129.1604, "total_chargers": 6},
    {"statId": "BS0003", "statNm": "벡스코(BEXCO) 주차장", "addr": "부산광역시 해운대구 APEC로 55", "lat": 35.1691, "lng": 129.1362, "total_chargers": 14}
]

# 한국전력공사(KEPCO)가 돌려주는 숫자(상태 코드)를 우리가 읽기 쉬운 한글로 바꿔주는 변환기입니다.
STATUS_MAP = {
    "1": "충전가능",
    "2": "충전중",
    "3": "고장/점검",
    "4": "통신장애",
    "5": "통신미연결",
    "6": "충전종료",
    "7": "계획정지",
    "9": "상태미확인"
}

def generate_mock_chargers(stat_id: str, total_chargers: int) -> List[ChargerDetail]:
    """
    진짜 API를 못 썼을 때, 가짜로 충전기들의 상태를 만들어내는 함수입니다.
    시간에 따라서 출퇴근 시간엔 차가 많게(점유율 높게), 평소엔 적게 랜덤으로 뽑아냅니다.
    """
    current_time = datetime.now()
    # 시간을 5분 단위로 잘라서, 5분 동안은 새로고침해도 똑같은 랜덤 상태가 나오도록 만듭니다. (안 그러면 새로고침 할 때마다 확확 바뀜)
    time_seed = int(current_time.timestamp() // 300) 
    station_hash = sum(ord(char) for char in stat_id)
    random.seed(time_seed + station_hash)
    
    chargers = []
    hour = current_time.hour
    
    # 시간대별 붐비는 정도
    if 8 <= hour <= 9 or 18 <= hour <= 20:
        busy_rate = 0.8
    elif 12 <= hour <= 14:
        busy_rate = 0.6
    else:
        busy_rate = 0.3
        
    for i in range(1, total_chargers + 1):
        chger_id = f"{i:02d}"
        chger_type = random.choice(["1", "2"]) # 1: 완속, 2: 급속 랜덤 지정
        
        # 주사위를 굴려서(random) 확률에 따라 기기 상태를 정합니다.
        r = random.random()
        if r < 0.05:
            stat = "3" # 5% 확률로 고장
        elif r < 0.10:
            stat = "4" # 5% 확률로 통신장애
        elif r < 0.10 + busy_rate:
            stat = "2" # 확률적으로 충전중
        else:
            stat = "1" # 나머지는 비어있음(충전가능)
            
        chargers.append(ChargerDetail(
            chgerId=chger_id,
            chgerType=chger_type,
            stat=stat,
            statNm=STATUS_MAP.get(stat, "상태미확인")
        ))
    return chargers

async def fetch_from_api(params: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    """
    한국전력공사 API 서버에 실제로 인터넷 통신을 걸어서 데이터를 받아오는 녀석입니다.
    """
    if not settings.API_KEY:
        logger.info("API Key가 비어있어 API 요청을 스킵합니다.")
        return None

    try:
        # httpx라는 아주 빠른 비동기 통신 라이브러리를 씁니다.
        # 한전 API가 가끔 엄~청 느릴 때가 있어서 timeout(포기하기까지 기다리는 시간)을 30초로 넉넉히 주었습니다.
        async with httpx.AsyncClient(timeout=30.0) as client:
            
            # 주소 뒤에 붙일 암호(파라미터)들을 조립합니다. 예: ?apiKey=내키&returnType=json&addr=광주
            query_parts = [f"apiKey={settings.API_KEY}", "returnType=json"]
            for k, v in params.items():
                if k != "apiKey":
                    query_parts.append(f"{k}={v}")
            
            # 완성된 긴 주소
            full_url = f"{settings.API_URL}?{'&'.join(query_parts)}"
            logger.info(f"API Request URL: {full_url.replace(settings.API_KEY, '***KEY***')}") # 보안상 키는 숨겨서 로그에 찍습니다.
            
            # 드디어 요청을 날리고 기다립니다!
            response = await client.get(full_url)
            
            # 200번(성공) 코드가 안 오면 에러 처리
            if response.status_code != 200:
                logger.warning(f"API 에러 발생 (HTTP {response.status_code})")
                return None
                
            # 데이터를 JSON(파이썬 딕셔너리랑 비슷한 구조)으로 풉니다.
            data = response.json()
            items = data.get("data", [])
            
            if not items:
                logger.warning("API로부터 아이템을 수신하지 못했습니다.")
                return None
            return items if isinstance(items, list) else [items]
            
    except httpx.TimeoutException:
        logger.error("API 요청 타임아웃 발생 (30초 초과)")
    except Exception as e:
        logger.error(f"API 호출 중 에러 발생: {str(e)}")
        
    return None

async def get_stations_by_keyword(keyword: str) -> List[StationSearchResponse]:
    """
    사용자가 입력한 단어(keyword)로 한전 API를 검색하는 함수입니다.
    """
    keyword = keyword.strip()
    if not keyword:
        return []

    # 1. API 호출 시도 (주소를 키워드로 검색)
    api_items = await fetch_from_api({"addr": keyword})
    
    print("API Items length:", len(api_items) if api_items else 0)
    
    results = []
    if api_items:
        # 한전 API는 여러 충전기가 개별로 검색되어 오기 때문에, 
        # 같은 충전소(csId)끼리 묶어서 하나로 합치는 작업(중복 제거)을 합니다.
        unique_stations = {}
        for item in api_items:
            stat_nm = item.get("csNm", "")
            addr = item.get("addr", "")
            stat_id = item.get("csId")
            
            if stat_id and stat_id not in unique_stations:
                try:
                    lat = float(item.get("lat", 0.0))
                    lng = float(item.get("longi", 0.0))
                except ValueError:
                    lat, lng = 0.0, 0.0
                    
                unique_stations[stat_id] = StationSearchResponse(
                    statId=stat_id,
                    statNm=stat_nm,
                    addr=addr,
                    lat=lat,
                    lng=lng
                )
        results = list(unique_stations.values())
        print("Final Results count:", len(results))
        
        # 무사히 가져왔다면 돌려줍니다.
        if results:
            logger.info(f"API 연동 검색 성공: {len(results)}건 매칭")
            return results

    # 2. 만약 API에서 아무것도 못 가져왔거나 에러가 났다면? (폴백 모드 작동)
    # 위쪽에 만들어둔 백업용(MOCK_STATIONS) 가짜 데이터 리스트에서 찾아봅니다.
    logger.info("폴백 가상 데이터를 기반으로 충전소 검색을 수행합니다.")
    for mock in MOCK_STATIONS:
        if keyword in mock["statNm"] or keyword in mock["addr"]:
            results.append(StationSearchResponse(
                statId=mock["statId"],
                statNm=mock["statNm"],
                addr=mock["addr"],
                lat=mock["lat"],
                lng=mock["lng"]
            ))
            
    return results

async def get_stations_by_location(lat: float, lng: float) -> List[StationSearchResponse]:
    """
    사용자의 현재 위도/경도를 기반으로 주소를 알아내고(역지오코딩),
    가장 가까운 충전소 5개를 반환합니다.
    """
    geolocator = Nominatim(user_agent="ev-safe-app")
    try:
        # 역지오코딩 (위도,경도 -> 한국어 주소)
        location = geolocator.reverse(f"{lat}, {lng}", language="ko")
        keyword = ""
        if location:
            addr_dict = location.raw.get("address", {})
            city = addr_dict.get("city", addr_dict.get("province", ""))
            borough = addr_dict.get("borough", addr_dict.get("county", ""))
            keyword = f"{city} {borough}".strip()
    except Exception as e:
        logger.error(f"역지오코딩 에러: {e}")
        keyword = ""
        
    # 만약 주소를 못 가져왔다면 기본값 세팅 (또는 가상 데이터에서 검색하도록 빈 문자열)
    if not keyword:
        keyword = "광주광역시 광산구" # 테스트용 기본값

    logger.info(f"위치 기반 검색 키워드: {keyword}")
    
    # 해당 주소 지역의 모든 충전소를 가져옵니다.
    stations = await get_stations_by_keyword(keyword)
    
    # 거리 계산
    user_coords = (lat, lng)
    for s in stations:
        if s.lat and s.lng:
            s_dist = geodesic(user_coords, (s.lat, s.lng)).km
            s.distance_km = round(s_dist, 2)
        else:
            s.distance_km = 999.0
            
    # 거리 순 정렬 후 상위 5개 반환
    stations.sort(key=lambda x: x.distance_km if x.distance_km is not None else 999.0)
    return stations[:5]

async def get_station_realtime_detail(stat_id: str, addr: str = "") -> Dict[str, Any]:
    """
    검색해서 찾은 충전소들 중 '특정 1개'를 클릭했을 때,
    해당 충전소 안에 있는 기계 하나하나의 상태를 조회해오는 함수입니다.
    """
    # 1. API 호출 시도
    # 한전 API는 ID값(csId)만 띡 주면 바로 못 찾을 때가 있어서, 먼저 주소(addr)로 왕창 가져옵니다.
    api_items = await fetch_from_api({"addr": addr}) if addr else None
    
    if api_items:
        logger.info(f"API를 통해 주소({addr})의 충전소 정보 조회 완료")
        
        # 가져온 왕창 많은 데이터 중에, 방금 클릭한 그 충전소(stat_id)와 똑같은 애들만 걸러냅니다.
        station_items = [item for item in api_items if item.get("csId") == stat_id]
        
        if station_items:
            base_item = station_items[0]
            chargers = []
            
            # 걸러낸 기계들을 하나하나 리스트(chargers)에 예쁘게 포장해 담습니다.
            for item in station_items:
                chger_id = item.get("cpId")
                chger_type = item.get("chargeTp")
                stat = str(item.get("cpStat", "9"))
                
                chargers.append(ChargerDetail(
                    chgerId=chger_id,
                    chgerType=chger_type,
                    stat=stat,
                    statNm=STATUS_MAP.get(stat, "상태미확인")
                ))
                
            try:
                lat = float(base_item.get("lat", 0.0))
                lng = float(base_item.get("longi", 0.0))
            except ValueError:
                lat, lng = 0.0, 0.0
                
            # 최종적으로 종합 선물 세트를 만들어 돌려줍니다.
            return {
                "statId": stat_id,
                "statNm": base_item.get("csNm"),
                "addr": base_item.get("addr"),
                "lat": lat,
                "lng": lng,
                "chargers": chargers,
                "updatedTime": base_item.get("statUpdatedatetime", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            }

    # 2. 만약 또 실패했다면? 백업(가상) 데이터 출동!
    logger.info(f"폴백 가상 데이터를 통해 충전소({stat_id}) 실시간 정보를 조회합니다.")
    mock_data = next((m for m in MOCK_STATIONS if m["statId"] == stat_id), None)
    
    # 가상 리스트에도 없는 애면 대충 아무거나 하나 지어냅니다.
    if not mock_data:
        mock_data = {
            "statId": stat_id,
            "statNm": "임시 테스트 충전소",
            "addr": "대한민국 어딘가",
            "lat": 35.2281,
            "lng": 128.6818,
            "total_chargers": 4
        }
        
    # 위에 만들어둔 가짜 기기 생성 함수를 돌려서 기계들을 만듭니다.
    chargers = generate_mock_chargers(stat_id, mock_data.get("total_chargers", 4))
    
    return {
        "statId": stat_id,
        "statNm": mock_data["statNm"],
        "addr": mock_data["addr"],
        "lat": mock_data["lat"],
        "lng": mock_data["lng"],
        "chargers": chargers,
        "updatedTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
