import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api.endpoints import router as api_router

from contextlib import asynccontextmanager
from backend.services.scheduler import start_scheduler

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 서버 시작 시 스케줄러 가동
    start_scheduler()
    yield
    # 서버 종료 시 (필요하다면 정리 로직)

# FastAPI 어플리케이션(앱)의 뼈대를 만듭니다.
# title, description 등을 적어두면 웹 브라우저에서 /docs 주소로 접속했을 때 설명서가 예쁘게 만들어집니다.
app = FastAPI(
    title="EV Charging Congestion Predictor API",
    description="한국전력공사 실시간 API 및 가상 LightGBM을 결합한 충전소 혼잡도 예측 백엔드",
    version="1.0.0",
    lifespan=lifespan
)

# CORS 설정 부분입니다.
# 프론트엔드(Streamlit)는 보통 8501 포트에서 실행되고, 백엔드(FastAPI)는 8001 포트에서 실행됩니다.
# 포트가 다르면 웹 브라우저의 보안 정책(CORS) 때문에 서로 데이터를 주고받지 못하게 막습니다.
# 그래서 "어떤 주소에서 접속하든 허용해줘(allow_origins=["*"])" 라고 허락해주는 설정입니다.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 실습/테스트 편의를 위해 전체 허용 (실제 서비스에서는 프론트엔드 주소만 적는 것이 안전함)
    allow_credentials=True,
    allow_methods=["*"],  # GET, POST 등 모든 통신 방식 허용
    allow_headers=["*"],  # 모든 종류의 통신 데이터 헤더 허용
)

# 우리가 만든 기능들(검색, 혼잡도 예측 등)이 모여있는 API 라우터(경로 모음)를 앱에 붙여줍니다.
# 앞으로 모든 기능은 "http://서버주소/api/..." 형태로 접속하게 됩니다.
app.include_router(api_router, prefix="/api")

# 기본 주소(루트, "/")로 접속했을 때 보여줄 안내 메시지입니다.
# 서버가 잘 켜졌는지 브라우저에서 확인할 때 씁니다.
@app.get("/")
def read_root():
    return {
        "status": "online",
        "message": "EV Charging Congestion Predictor API is running successfully.",
        "docs_url": "/docs" # API 테스트를 해볼 수 있는 공식 문서 주소를 안내해줍니다.
    }

# 만약 이 파이썬 파일을 직접 실행했다면(터미널에서 python main.py 로 실행했다면) 
# uvicorn(빠른 웹 서버 구동기)을 이용해서 서버를 켭니다.
if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
