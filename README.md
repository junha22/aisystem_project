# EV-Safe ⚡
**전기차 충전소 실시간 혼잡도 예측 및 위치 기반 분석 시스템**

EV-Safe는 한국전력공사(KEPCO)의 오픈 API를 활용하여 실시간 전기차 충전소 상태를 수집하고, **LightGBM 머신러닝 알고리즘**을 통해 1~2시간 뒤의 충전소 혼잡도(만차 확률)를 예측하는 풀스택 어플리케이션입니다.

---

## 🌟 주요 기능 (Features)
1. **내 위치 기반 주변 충전소 검색 (`geopy` & `streamlit-geolocation`)**
   - 브라우저의 GPS를 기반으로 가장 가까운 5개의 충전소를 자동 검색하여 지도에 띄워줍니다.
2. **실시간 충전기 기기 상태 모니터링 (KEPCO API)**
   - 선택한 충전소에 설치된 개별 충전기(완속/급속)의 현재 사용 여부, 고장 여부를 실시간으로 보여줍니다.
3. **AI 기반 혼잡도 예측 (LightGBM)**
   - 전체 충전기 수 대비 가동 비율, 시간대, 요일, 상권 유형 등의 변수를 종합 분석하여 **안전 / 혼잡 / 만차** 위험도를 계산합니다.
4. **자가 복구 시스템 (Fallback Mock Data)**
   - 외부 공공데이터 API 서버가 응답하지 않거나 다운되었을 경우, 내장된 가상 데이터셋으로 전환되어 중단 없이 시뮬레이션 화면을 제공합니다.

---

## 🛠️ 기술 스택 (Tech Stack)
- **Frontend:** `Streamlit`, `folium` (지도 렌더링), `streamlit-folium`
- **Backend:** `FastAPI`, `Uvicorn`, `httpx` (비동기 통신)
- **AI/Data:** `LightGBM`, `Pandas`, `Numpy`, `geopy` (역지오코딩)

---

## 🚀 설치 및 실행 방법 (How to Run)

다른 PC에서 이 프로젝트를 실행하시려면 아래의 절차를 따라주세요.

### 1. 가상환경 세팅 및 패키지 설치
터미널(PowerShell 또는 CMD)을 열고 프로젝트 폴더로 이동한 뒤, 아래 명령어를 순서대로 입력합니다.

```bash
# 1. 파이썬 가상환경 생성 (venv)
python -m venv venv

# 2. 가상환경 활성화
# Windows의 경우:
.\\venv\\Scripts\\activate
# Mac/Linux의 경우:
# source venv/bin/activate

# 3. 필수 라이브러리(패키지) 설치
pip install -r requirements.txt
```

### 2. 백엔드 서버 실행 (FastAPI)
가상환경이 켜진 상태에서 새 터미널 창을 열거나 그대로 아래 명령어를 입력하여 **데이터 통신 서버**를 켭니다.
```bash
uvicorn backend.main:app --port 8001
```
> 정상적으로 실행되면 `Application startup complete.` 메시지가 나타납니다.

### 3. 프론트엔드 서버 실행 (Streamlit)
**백엔드 터미널을 끄지 마시고**, 새로운 터미널 창을 하나 더 열어서(새 창에서도 `.\venv\Scripts\activate` 실행 필수) 아래 명령어를 입력하여 **웹 UI 화면**을 켭니다.
```bash
streamlit run frontend/app.py
```
> 명령어를 입력하면 웹 브라우저가 자동으로 열리며 애플리케이션을 사용할 수 있습니다.

---

## 📁 프로젝트 구조 (Project Structure)
```text
📦 aiSystemPro
 ┣ 📂 backend
 ┃ ┣ 📂 api         # API 엔드포인트 라우팅 (검색, 예측 등)
 ┃ ┣ 📂 core        # LightGBM 예측 모델 로직 (predictor.py)
 ┃ ┣ 📂 db          # 가상(Mock) 데이터 및 파일 관리
 ┃ ┣ 📂 schemas     # 데이터 검증용 Pydantic 스키마
 ┃ ┣ 📂 services    # 외부 API(한국전력) 비동기 호출 및 역지오코딩
 ┃ ┗ 📜 main.py     # FastAPI 메인 실행 파일
 ┣ 📂 frontend
 ┃ ┗ 📜 app.py      # Streamlit UI 및 대시보드 화면 렌더링
 ┣ 📜 classify_charging.py # 충전소 유형 자동 분류 로직
 ┣ 📜 requirements.txt     # 프로젝트 필수 패키지 목록
 ┗ 📜 README.md            # 프로젝트 설명서 (현재 파일)
```
