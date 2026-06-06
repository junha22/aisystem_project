import httpx
import logging

logger = logging.getLogger(__name__)

async def get_weather(lat: float, lng: float) -> tuple[float, float]:
    """
    Open-Meteo API를 호출하여 특정 위도/경도의 현재 기온과 강수량을 가져옵니다.
    반환값: (기온, 강수량)
    """
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&current=temperature_2m,precipitation"
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            if response.status_code == 200:
                data = response.json()
                temp = float(data.get("current", {}).get("temperature_2m", 20.0))
                precip = float(data.get("current", {}).get("precipitation", 0.0))
                return temp, precip
            else:
                logger.warning(f"날씨 API 호출 실패: 상태 코드 {response.status_code}")
    except Exception as e:
        logger.warning(f"날씨 API 통신 오류: {e}")
        
    # 예외 발생 시 기본값 반환 (기온 20도, 강수량 0mm)
    return 20.0, 0.0
