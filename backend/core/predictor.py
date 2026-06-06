import numpy as np
import joblib
import pandas as pd
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Tuple
import os

from backend.db.database import SessionLocal
from backend.db.models import StationHistory
from backend.services.weather import get_weather

logger = logging.getLogger(__name__)

class RealLGBMPredictor:
    """
    실제 학습된 LightGBM 머신러닝 모델을 사용하여 1시간/2시간 뒤 혼잡도를 예측하는 엔진입니다.
    """
    
    def __init__(self):
        # 모델 로드 (1시간 뒤 예측 모델을 기본으로 사용)
        self.model_path = r"c:\Users\82103\OneDrive\바탕 화면\프로젝트\aiSystemPro\lgbm_full_1시간뒤_정답_y_.pkl"
        try:
            self.model = joblib.load(self.model_path)
            logger.info("✅ LightGBM 모델 로드 성공")
        except Exception as e:
            logger.error(f"❌ LightGBM 모델 로드 실패: {e}")
            self.model = None

        # 통계 데이터 CSV 로드 (미리 계산된 Mean Encoding 등)
        self.stats_path = r"c:\Users\82103\OneDrive\바탕 화면\프로젝트\aiSystemPro\backend\data\station_stats.csv"
        self.stats_df = None
        if os.path.exists(self.stats_path):
            try:
                self.stats_df = pd.read_csv(self.stats_path)
                # csId를 문자열로 변환하여 인덱스로 설정하면 검색이 빠름
                self.stats_df['csId'] = self.stats_df['csId'].astype(str)
                self.stats_df.set_index('csId', inplace=True)
                logger.info("✅ 통계 데이터 CSV 로드 성공")
            except Exception as e:
                logger.error(f"❌ 통계 데이터 CSV 로드 실패: {e}")
        else:
            logger.warning(f"⚠️ 통계 데이터 CSV 파일이 없습니다: {self.stats_path} (기본값으로 대체됩니다)")

    def _get_history(self, stat_id: str) -> Tuple[float, float, float]:
        """
        SQLite DB에서 1시간 전, 2시간 전, 24시간 전의 혼잡도(상태)를 가져옵니다.
        """
        db = SessionLocal()
        now = datetime.utcnow()
        
        def get_lag(hours_ago):
            target_time = now - timedelta(hours=hours_ago)
            # 가장 가까운 과거 데이터 하나 찾기 (오차 30분 이내)
            record = db.query(StationHistory).filter(
                StationHistory.stat_id == stat_id,
                StationHistory.timestamp <= target_time + timedelta(minutes=30),
                StationHistory.timestamp >= target_time - timedelta(minutes=30)
            ).order_by(StationHistory.timestamp.desc()).first()
            
            if record and record.total_chargers > 0:
                return float(record.charging_chargers / record.total_chargers)
            return np.nan # 데이터가 없으면 0이 아닌 NaN(결측치) 반환

        try:
            lag_1h = get_lag(1)
            lag_2h = get_lag(2)
            lag_24h = get_lag(24)
            return lag_1h, lag_2h, lag_24h
        except Exception as e:
            logger.error(f"DB 이력 조회 실패: {e}")
            return np.nan, np.nan, np.nan
        finally:
            db.close()

    async def _extract_features(self, stat_id: str, stat_nm: str, addr: str, lat: float, lng: float, total_chargers: int, charging_chargers: int, charge_tp: int) -> np.ndarray:
        """
        모델이 요구하는 22개의 피처를 조립합니다.
        """
        now = datetime.now()
        hour = now.hour
        dayofweek = now.weekday()
        is_weekend = 1 if dayofweek >= 5 else 0
        is_daytime = 1 if 6 <= hour <= 18 else 0
        
        # 1. 날씨 (Open-Meteo API)
        temp, precip = await get_weather(lat, lng)
        
        # 2. 과거 이력 (DB)
        lag_1h, lag_2h, lag_24h = self._get_history(stat_id)
        
        # 3. 비밀 사전 (모델 내부의 Pandas Categorical)
        sido_dict = ["강원", "경기", "경남", "경북", "광주", "대구", "대전", "부산", "서울", "세종", "울산", "인천", "전남", "전북", "제주", "충남", "충북"]
        sigungu_dict = ["가평군", "강남구", "강동구", "강릉시", "강북구", "강서구", "강진군", "강화군", "거제시", "거창군", "경산시", "경주시", "계룡시", "계양구", "고령군", "고성군", "고성읍", "고양시", "고창군", "고흥군", "곡성군", "공주시", "과천시", "관악구", "광명시", "광산구", "광양시", "광주시", "광진구", "괴산군", "구례군", "구로구", "구리시", "구미시", "군산시", "군위군", "군포시", "금산군", "금정구", "금천구", "기장군", "김제시", "김천시", "김포시", "김해시", "나성남로", "나주시", "남구", "남동구", "남양주시", "남원시", "남해군", "노원구", "논산시", "단양군", "달빛로", "달서구", "달성군", "담양군", "당진시", "대덕구", "도봉구", "동구", "동대문구", "동두천시", "동래구", "동작구", "동해시", "마음로", "마포구", "목포시", "무안군", "무주군", "문경시", "미추홀구", "밀양시", "보듬3로", "보령시", "보성군", "보은군", "봉화군", "부산진구", "부안군", "부여군", "부천시", "부평구", "북구", "사상구", "사천시", "사하구", "산청군", "삼척시", "상주시", "새내로", "서구", "서귀포시", "서대문구", "서산시", "서천군", "서초구", "성남시", "성동구", "성북구", "성주군", "소담로", "속초시", "송파구", "수성구", "수영구", "수원시", "순창군", "순천시", "시흥시", "아산시", "안동시", "안산시", "안성시", "안양시", "양구군", "양산시", "양양군", "양주시", "양천구", "양평군", "여수시", "여주시", "연수구", "연제구", "연천군", "영광군", "영덕군", "영도구", "영동군", "영등포구", "영암군", "영양군", "영월군", "영주시", "영천시", "예산군", "예천군", "오산시", "옥천군", "옹진군", "완도군", "완주군", "용산구", "용인시", "울릉군", "울주군", "울진군", "원주시", "유성구", "은평구", "음성군", "의성군", "의왕시", "의정부시", "이천시", "익산시", "인제군", "일주동로", "임실군", "장성군", "장수군", "장흥군", "전의면", "전주시", "정선군", "정읍시", "제주시", "제천시", "조치원읍", "종로구", "중구", "중랑구", "중앙공원로", "증평군", "진도군", "진안군", "진주시", "진천군", "창녕군", "창원시", "천안시", "철원군", "청도군", "청송군", "청양군", "청주시", "춘천시", "충주시", "칠곡군", "태백시", "태안군", "통영시", "파주시", "평창군", "평택시", "포천시", "포항시", "하남시", "하동군", "한경면", "한누리대로", "한솔동로", "함안군", "함양군", "함평군", "합천군", "해남군", "해운대구", "홍성군", "홍천군", "화성시", "화순군", "화천군", "횡성군"]
        charge_category_dict = ["거점·이동형", "문화·관광형", "상업·유통형", "업무·관공서형", "주거·생활형"]
        
        # 4. 주소(addr)에서 시도/시군구 추출 및 인코딩
        s_sido, s_sigungu = 0, 0
        addr_parts = addr.split() if addr else []
        if len(addr_parts) >= 2:
            sido_str = addr_parts[0][:2] # 예: "서울특별시" -> "서울"
            sigungu_str = addr_parts[1]  # 예: "강남구"
            
            if sido_str in sido_dict:
                s_sido = sido_dict.index(sido_str)
            if sigungu_str in sigungu_dict:
                s_sigungu = sigungu_dict.index(sigungu_str)

        # 4.5. 충전소명(stat_nm)에서 충전기구분 매핑
        category_rules = [
            ("주거지형(전주거치형)", ["전주거치형", "주거지"]),
            ("휴게소",             ["휴게소", "쉼터"]),
            ("공영주차장",         ["주차장", "주차빌딩", "주차타워"]),
            ("교통시설",           ["환승", "터미널", "차량기지", "공항", "BRT"]),
            ("역",                 ["역"]),
            ("관공서/행정기관",    ["시청", "구청", "군청", "도청", "면사무소", "동사무소", "주민센터", "주민자치센터", "행정복지센터", "읍사무소", "민원센터", "출장소", "읍내", "면행정", "지구대", "파출소", "소방서", "경찰서", "교도소", "구치소", "치료감호", "병무청", "병무지청", "세무서", "검찰청", "지검", "출입국", "청사", "의회", "기상청", "통계청", "세관", "보호관찰", "소년원", "주민편익", "등록사무소", "행정타운", "119"]),
            ("학교/교육기관",      ["대학교", "대학", "초교", "중학교", "고등학교", "학교", "카이스트", "KAIST", "GIST", "POSTECH", "부산대", "가천대", "포항공대", "교육청", "교육지원청", "교육연수원", "교육원", "연수원", "훈련원", "인재개발원", "평생학습", "학습관", "학습센터", "학습원"]),
            ("공공기관/공사",      ["한전", "LH", "LX", "KBS", "MBC", "공사", "공단", "지사", "사업소", "관리처", "전력관리", "국토정보", "수도사업", "하수처리", "수도원", "직할", "진흥원", "발전소", "재단", "신협", "연합회", "협회"]),
            ("유통/쇼핑",         ["마트", "쇼핑", "백화점", "아울렛", "시장", "유통", "로컬푸드", "농수산물", "파머스", "하나로", "홈플러스", "이마트", "롯데마트", "롯데몰", "신세계", "농협", "상가", "플라자"]),
            ("공원/광장",         ["공원", "광장", "유수지", "수목원", "호수"]),
            ("관광/문화시설",     ["관광", "박물관", "도서관", "문화관", "예술", "회관", "기념관", "문화원", "미술관", "갤러리", "문화센터", "문화의전당", "전통문화", "아트", "공연장", "극장", "영화", "CGV", "테마파크", "휴양림", "산림욕", "캠핑", "해수욕장", "케이블카", "해양", "역사", "성지", "사적", "현충원", "호국원", "국악원", "수련관", "수련장", "청소년", "랜드", "벡스코", "컨벤션", "아쿠아", "과학관", "체험관", "체험센터", "리조트"]),
            ("체육/스포츠시설",   ["경기장", "체육관", "체육센터", "스포츠", "빙상장", "수영장", "야구장", "축구장", "테니스", "골프", "아레나", "운동장", "승마장", "사격장", "스카이돔", "돔구장", "체육센타", "문화센타", "축구센터"]),
            ("의료/보건",         ["병원", "보건소", "보건지소", "보건진료소", "의료원", "클리닉", "치매안심", "헌혈", "혈액원", "암센터", "요양원", "장례식장", "실버타운"]),
            ("복지",              ["복지관", "복지센터", "복지타운", "복지마을", "노인복지", "장애인", "어린이급식", "육아"]),
            ("연구·기술기관",     ["연구원", "연구소", "기술원", "기술연구", "테크노파크", "기술센터", "기술단지", "과학원", "과학기술원", "항공우주", "원자력", "천문", "전자통신", "세라믹"])
        ]
        type_map = {
            "유통/쇼핑": "상업·유통형", "관공서/행정기관": "업무·관공서형", "공공기관/공사": "업무·관공서형",
            "학교/교육기관": "업무·관공서형", "공영주차장": "거점·이동형", "휴게소": "거점·이동형",
            "교통시설": "거점·이동형", "역": "거점·이동형", "공원/광장": "문화·관광형",
            "관광/문화시설": "문화·관광형", "체육/스포츠시설": "문화·관광형", "주거지형(전주거치형)": "주거·생활형",
            "의료/보건": "주거·생활형", "복지": "주거·생활형", "연구·기술기관": "업무·관공서형"
        }
        
        stat_category = "기타"
        if stat_nm:
            for category, keywords in category_rules:
                if any(kw in stat_nm for kw in keywords):
                    stat_category = category
                    break
        
        final_type_str = type_map.get(stat_category, "주거·생활형")  # 기본값 주거·생활형
        s_cat = 0
        if final_type_str in charge_category_dict:
            s_cat = charge_category_dict.index(final_type_str)

        # 5. 통계 데이터 (CSV) & 기본값
        s_type = charge_tp # 한전 API에서 추출한 유형 (1:완속, 2:급속 등)
        is_holiday = 0 if dayofweek < 5 else 1
        reg_evs = 10000
        reg_chargers = 1000
        comp_rate = 10.0
        target_mean = 0.3
        hour_mean = 0.3
        
        if self.stats_df is not None and stat_id in self.stats_df.index:
            row = self.stats_df.loc[stat_id]
            reg_evs = row.get('지역_전기차수', reg_evs)
            reg_chargers = row.get('지역_충전기수', reg_chargers)
            comp_rate = row.get('충전기당_경쟁률', comp_rate)
            target_mean = row.get('station_target_mean', target_mean)
            
            # hour_00_mean 형태의 컬럼에서 해당 시간대의 만차율 가져오기
            hour_col = f"hour_{hour:02d}_mean"
            hour_mean = row.get(hour_col, hour_mean)
        
        # 4. 피처 배열 구성 (22개)
        # ['충전기개수', '현재상태', '1시간전', '유형', '시도', '시군구', '충전기구분', '공휴일', '기온', '강수량', 
        #  '지역_전기차수', '지역_충전기수', '충전기당_경쟁률', 'hour', 'dayofweek', 'is_weekend', 'is_daytime', 
        #  'lag_1h', 'lag_2h', 'lag_24h', 'station_target_mean', 'station_hour_mean']
        
        current_status = charging_chargers / total_chargers if total_chargers > 0 else 0.0
        
        features = [
            total_chargers, current_status, lag_1h, s_type, s_sido, s_sigungu, s_cat, is_holiday, temp, precip,
            reg_evs, reg_chargers, comp_rate, hour, dayofweek, is_weekend, is_daytime,
            lag_1h, lag_2h, lag_24h, target_mean, hour_mean
        ]
        
        return np.array([features])

    async def predict_probability(self, stat_id: str, stat_nm: str, addr: str, lat: float, lng: float, total_chargers: int, charging_chargers: int, broken_chargers: int, charge_tp: int = 1) -> Tuple[float, str, str]:
        """
        주어진 실시간 상태와 날씨, DB 이력 등을 종합하여 만차(혼잡) 확률과 등급을 계산합니다.
        """
        if total_chargers == broken_chargers and total_chargers > 0:
            return 1.0, "Full", "만차(사용불가)"
            
        if self.model is None:
            # 모델 로드 실패 시 가짜 확률 반환 (안전 장치)
            logger.warning("모델이 없어 임시 확률(0.5)을 반환합니다.")
            return 0.5, "Moderate", "혼잡"
            
        # 피처 추출
        features_array = await self._extract_features(
            stat_id=stat_id,
            stat_nm=stat_nm,
            addr=addr,
            lat=lat,
            lng=lng,
            total_chargers=total_chargers,
            charging_chargers=charging_chargers,
            charge_tp=charge_tp
        )
        
        # LightGBM predict 결과 반환 (확률값이라고 가정)
        try:
            prediction = self.model.predict(features_array)
            prob = float(prediction[0])
            prob = float(np.clip(prob, 0.0, 1.0))
        except Exception as e:
            logger.error(f"모델 예측 중 오류: {e}")
            prob = 0.5
            
        if prob < 0.35:
            risk_en, risk_ko = "Safe", "원활"
        elif prob < 0.75:
            risk_en, risk_ko = "Moderate", "혼잡"
        else:
            risk_en, risk_ko = "Full", "만차"
            
        return prob, risk_en, risk_ko

# 외부 파일에서 곧바로 가져다 쓸 수 있도록 미리 인스턴스를 하나 만들어 둡니다.
predictor = RealLGBMPredictor()
