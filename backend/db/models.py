from sqlalchemy import Column, Integer, String, Float, DateTime
from datetime import datetime
from backend.db.database import Base

class StationHistory(Base):
    __tablename__ = "station_history"

    id = Column(Integer, primary_key=True, index=True)
    # 충전소 고유 ID
    stat_id = Column(String, index=True)
    # 수집 시간 (언제 수집된 데이터인지)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    # 전체 충전기 개수
    total_chargers = Column(Integer, default=0)
    # 현재 충전 중인 충전기 개수
    charging_chargers = Column(Integer, default=0)
    # 현재 고장난 충전기 개수
    broken_chargers = Column(Integer, default=0)
