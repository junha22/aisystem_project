import os
# pyrefly: ignore [missing-import]
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """
    프로젝트 전반에서 사용되는 설정값(환경 변수)을 관리하는 클래스입니다.
    pydantic_settings를 사용하여 .env 파일의 값을 자동으로 불러옵니다.
    """
    
    # 1. 한국전력공사(KEPCO) 전기차 충전소 실시간 상태 정보 API 설정
    # .env 파일에서 "EV_API_KEY"라는 이름의 환경 변수 값을 가져옵니다.
    # 값이 없으면 기본값으로 빈 문자열("")을 사용하며, 키가 없을 때는 가짜(시뮬레이션) 데이터를 반환하도록 설계되었습니다.
    from pydantic import Field
    API_KEY: str = Field(default="", alias="EV_API_KEY")
    
    # 한국전력공사의 API 요청 주소입니다.
    API_URL: str = "https://bigdata.kepco.co.kr/openapi/v1/EVchargeManage.do"
    
    # 2. 백엔드 서버 주소
    # 프론트엔드(Streamlit) 화면에서 데이터를 요청할 때 기본적으로 바라보는 백엔드 서버의 주소입니다.
    # 로컬에서 구동할 경우 보통 포트 8000 또는 8001을 사용합니다.
    BACKEND_URL: str = "http://localhost:8001"
    
    # 3. 환경변수 파일 설정
    # ".env" 파일에 있는 설정값들을 불러오기 위한 설정입니다. 
    # utf-8 인코딩을 지원하고, 필요 없는 추가 변수는 무시(ignore)합니다.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

# 외부 파이썬 파일에서 import settings 를 통해 이 설정값들에 바로 접근할 수 있도록 인스턴스를 미리 만들어 둡니다.
settings = Settings()
