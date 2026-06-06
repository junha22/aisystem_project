import httpx
import logging
import asyncio
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from backend.db.database import SessionLocal, engine
from backend.db.models import Base, StationHistory
from backend.config import settings

logger = logging.getLogger(__name__)

# 스케줄러 인스턴스 생성
scheduler = AsyncIOScheduler()

async def fetch_and_store_all_stations():
    """
    한전 API에서 전국의 모든 충전소 데이터를 한 번에 가져와서
    현재 시간 기준으로 DB에 저장하고, 24시간이 지난 과거 데이터는 삭제합니다.
    """
    logger.info("⏰ 매시간 전국 충전소 데이터 수집을 시작합니다...")
    
    # 1. 한전 API 전체 데이터 호출 (addr 파라미터 없이)
    url = f"{settings.API_URL}?apiKey={settings.API_KEY}&returnType=json"
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(url)
            if response.status_code != 200:
                logger.error(f"데이터 수집 실패: API 응답 코드 {response.status_code}")
                return
                
            data = response.json()
            items = data.get("data", [])
            
            if not items:
                logger.warning("가져온 데이터가 없습니다.")
                return
                
            # 2. 충전기(Charger) 단위 데이터를 충전소(Station) 단위로 묶기
            stations = {}
            for item in items:
                stat_id = item.get("csId")
                if not stat_id:
                    continue
                    
                if stat_id not in stations:
                    stations[stat_id] = {
                        "total": 0,
                        "charging": 0,
                        "broken": 0
                    }
                
                stations[stat_id]["total"] += 1
                
                # cpStat: 1:통신이상, 2:사용가능, 3:충전중, 4:운영중지, 5:점검중
                cp_stat = str(item.get("cpStat", ""))
                if cp_stat == "3":
                    stations[stat_id]["charging"] += 1
                elif cp_stat in ["1", "4", "5"]:
                    stations[stat_id]["broken"] += 1
                    
            # 3. SQLite DB에 저장
            db = SessionLocal()
            try:
                now = datetime.utcnow()
                
                # 3-1. 24시간이 지난 오래된 데이터 삭제 (용량 관리)
                cutoff_time = now - timedelta(hours=24)
                deleted_count = db.query(StationHistory).filter(StationHistory.timestamp < cutoff_time).delete()
                
                # 3-2. 현재 시간의 데이터 삽입
                history_records = []
                for stat_id, info in stations.items():
                    record = StationHistory(
                        stat_id=stat_id,
                        timestamp=now,
                        total_chargers=info["total"],
                        charging_chargers=info["charging"],
                        broken_chargers=info["broken"]
                    )
                    history_records.append(record)
                
                # 대량 삽입 (벌크 인서트)
                db.bulk_save_objects(history_records)
                db.commit()
                
                logger.info(f"✅ 데이터 수집 완료! (총 {len(stations)}개 충전소 저장 / 오래된 데이터 {deleted_count}개 삭제)")
                
            except Exception as e:
                db.rollback()
                logger.error(f"DB 저장 중 오류 발생: {e}")
            finally:
                db.close()
                
    except Exception as e:
        logger.error(f"API 통신 중 오류 발생: {e}")

def start_scheduler():
    """
    서버 시작 시 스케줄러를 가동합니다.
    """
    # 데이터베이스 테이블 생성 (최초 1회)
    Base.metadata.create_all(bind=engine)
    
    # 매시 정각(0분 0초)에 실행되도록 예약
    scheduler.add_job(fetch_and_store_all_stations, 'cron', minute=0)
    scheduler.start()
    logger.info("⏱️ 백그라운드 데이터 수집 스케줄러가 시작되었습니다.")
