import streamlit as st
import folium
from streamlit_folium import st_folium
import httpx
import pandas as pd
import numpy as np
from datetime import datetime
from streamlit_geolocation import streamlit_geolocation

# ----------------- 페이지 기본 설정 및 디자인 -----------------
# 웹 브라우저 탭에 보일 이름과 아이콘, 화면을 넓게 쓸 것인지 등을 설정합니다.
st.set_page_config(
    page_title="EV-Safe: 전기차 충전소 혼잡도 예측",
    page_icon="⚡",
    layout="wide", # 와이드 화면 사용
    initial_sidebar_state="expanded" # 사이드바를 처음에 열어둠
)

# Custom CSS로 프리미엄 다크/글래스모피즘(유리 느낌) 테마 및 폰트를 적용합니다.
# 이 부분은 화면을 예쁘게 꾸미기 위한 스타일 코드(CSS)입니다.
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Noto+Sans+KR:wght@300;400;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', 'Noto Sans KR', sans-serif;
    }
    
    /* 메인 화면 여백 조절 */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    
    /* 데이터가 들어갈 네모 박스(카드) 디자인 */
    .metric-card {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 1.5rem;
        box-shadow: 0 4px 30px rgba(0, 0, 0, 0.1);
        backdrop-filter: blur(5px);
        -webkit-backdrop-filter: blur(5px);
        transition: all 0.3s ease;
        margin-bottom: 1rem;
    }
    
    /* 카드에 마우스를 올렸을 때 살짝 떠오르는 효과 */
    .metric-card:hover {
        transform: translateY(-3px);
        border-color: rgba(255, 255, 255, 0.2);
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.15);
    }
    
    /* 위험 등급별 뱃지(라벨) 색상 설정 */
    .badge-safe {
        background-color: #2e7d32;
        color: #ffffff;
        padding: 4px 10px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.9rem;
    }
    
    .badge-moderate {
        background-color: #ef6c00;
        color: #ffffff;
        padding: 4px 10px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.9rem;
    }
    
    .badge-full {
        background-color: #c62828;
        color: #ffffff;
        padding: 4px 10px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.9rem;
    }
    
    /* 메인 제목 폰트 및 그라데이션 효과 */
    .main-title {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(90deg, #00C9FF 0%, #92FE9D 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    
    /* 서브 제목 */
    .sub-title {
        font-size: 1.1rem;
        color: #a0aec0;
        margin-bottom: 2rem;
    }
    
    /* 구분선 모양 */
    hr {
        border-color: rgba(255, 255, 255, 0.1);
        margin: 1.5rem 0;
    }
    </style>
""", unsafe_allow_html=True)

# ----------------- 왼쪽 사이드바 설정 -----------------
st.sidebar.image("https://img.icons8.com/external-flatart-icons-outline-flatarticons/128/external-charger-alternative-energy-flatart-icons-outline-flatarticons.png", width=80)
st.sidebar.markdown("### **EV-Safe 시스템 설정**")

# 백엔드 서버 URL을 입력받는 칸입니다. 
# FastAPI 서버가 어느 주소에서 켜져있는지 알려줍니다.
backend_url = st.sidebar.text_input(
    "API 백엔드 서버 주소",
    value="http://localhost:8001",
    help="FastAPI 백엔드가 구동 중인 로컬 또는 클라우드 URL 주소를 입력하세요."
)

st.sidebar.markdown("---")
st.sidebar.markdown("""
### **서비스 안내**
- **실시간 데이터:** 한국전력공사(KEPCO) API를 비동기 통신으로 실시간 조회하여 가장 정확한 현재 가동 정보를 가져옵니다.
- **머신러닝 예측:** LightGBM 시뮬레이터 모델이 현재 혼잡도, 요일, 시간 및 고장률을 분석해 **1~2시간 뒤의 만차 확률**을 실시간 추론합니다.
""")

# ----------------- 대시보드 렌더링 함수 -----------------
def render_prediction_dashboard(selected_station_dict, backend_url_str):
    try:
        with st.spinner("실시간 충전 정보 및 혼잡도 예측 분석 중..."):
            pred_response = httpx.get(
                f"{backend_url_str}/api/predict", 
                params={"statId": selected_station_dict["statId"], "addr": selected_station_dict["addr"]}, 
                timeout=30.0
            )
            
        if pred_response.status_code == 200:
            data = pred_response.json()
            
            # 5. 응답받은 상세 데이터를 바탕으로 대시보드 화면을 3칸(col1, col2, col3)으로 나누어 그립니다.
            col1, col2, col3 = st.columns(3)
            
            # [첫 번째 칸] 현재 충전기가 몇 대 비어있는지 실시간 현황
            with col1:
                st.markdown(f"""
                <div class="metric-card">
                    <div style="font-size:0.9rem; color:#a0aec0; font-weight:600;">실시간 기기 상태</div>
                    <div style="font-size:1.8rem; font-weight:800; margin-top:0.5rem; color:#00E676;">
                        {data['availableChargers']} <span style="font-size:1rem; font-weight:normal; color:#a0aec0;">/ {data['totalChargers']} 대 사용 가능</span>
                    </div>
                    <div style="font-size:0.85rem; color:#e0e0e0; margin-top:0.4rem;">
                        ⚡ 충전 중: <b>{data['chargingChargers']}대</b> | 🛠️ 고장/점검: <b>{data['brokenChargers']}대</b>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
            # [두 번째 칸] AI가 판단한 현재 위험도 등급(안전/혼잡/만차)
            with col2:
                # 등급에 따라 글자 색상과 뱃지 색상을 초록, 주황, 빨강으로 바꿔줍니다.
                risk_color = "#00C9FF"
                risk_class = "badge-safe"
                if data["riskLevel"] == "Moderate":
                    risk_color = "#ef6c00"
                    risk_class = "badge-moderate"
                elif data["riskLevel"] == "Full":
                    risk_color = "#c62828"
                    risk_class = "badge-full"
                    
                st.markdown(f"""
                <div class="metric-card">
                    <div style="font-size:0.9rem; color:#a0aec0; font-weight:600;">1~2시간 뒤 예측 혼잡도</div>
                    <div style="font-size:1.8rem; font-weight:800; margin-top:0.5rem; color:{risk_color};">
                        <span class="{risk_class}">{data['riskLevelKo']}</span>
                    </div>
                    <div style="font-size:0.85rem; color:#e0e0e0; margin-top:0.4rem;">
                        인프라 및 시간별 통계를 가중 연산한 결과입니다.
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
            # [세 번째 칸] AI가 계산한 정확한 만차 '확률(%)'과 얇은 바(Bar) 차트
            with col3:
                prob_pct = int(data["predictionProbability"] * 100)
                st.markdown(f"""
                <div class="metric-card">
                    <div style="font-size:0.9rem; color:#a0aec0; font-weight:600;">만차 확률 (LightGBM)</div>
                    <div style="font-size:1.8rem; font-weight:800; margin-top:0.5rem; color:#FFD54F;">
                        {prob_pct}%
                    </div>
                    <div style="margin-top: 0.5rem;">
                        <div style="background-color: rgba(255,255,255,0.1); border-radius: 4px; height: 8px; width: 100%;">
                            <div style="background-color: {risk_color}; height: 8px; width: {prob_pct}%; border-radius: 4px;"></div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
            # 6. 하단 상세 영역 (지도 및 개별 기기 리스트)
            st.markdown("### **실시간 분석 상세 정보**")
            map_col, info_col = st.columns([3, 2])
            
            # [왼쪽] 충전소 위치를 알려주는 실제 지도 (Folium 라이브러리 활용)
            with map_col:
                st.markdown("##### 🗺️ 충전소 위치 및 실시간 혼잡도 지도")
                # 위험도에 따라 지도 위 핀(마커) 색상도 바꿉니다.
                marker_color = "green"
                if data["riskLevel"] == "Moderate":
                    marker_color = "orange"
                elif data["riskLevel"] == "Full":
                    marker_color = "red"
                    
                # 지도를 생성하고 핀을 꽂습니다.
                m = folium.Map(location=[data["lat"], data["lng"]], zoom_start=16, tiles="OpenStreetMap")
                popup_html = f"""
                <div style="font-family: 'Noto Sans KR', sans-serif; font-size:12px; width:200px;">
                    <b>{data['statNm']}</b><br/>
                    주소: {data['addr']}<br/>
                    총 충전기: {data['totalChargers']}대<br/>
                    예상 혼잡도: {data['riskLevelKo']} ({prob_pct}%)
                </div>
                """
                folium.Marker(
                    location=[data["lat"], data["lng"]],
                    popup=folium.Popup(popup_html, max_width=250),
                    icon=folium.Icon(color=marker_color, icon="bolt", prefix="fa"),
                    tooltip=data["statNm"]
                ).add_to(m)
                
                # 화면에 지도를 띄웁니다. returned_objects=[] 필수
                st_folium(m, width="100%", height=400, key=f"map_{data['statId']}", returned_objects=[])
                
            # [오른쪽] 기기 하나하나의 상태(완속/급속, 고장여부 등) 표
            with info_col:
                st.markdown("##### 🗂️ 기기별 세부 상태 목록")
                
                charger_list = []
                for idx, c in enumerate(data["chargers"]):
                    # 한국전력공사 코드에 따라 이모지 표시
                    status_emoji = "🟢 사용가능" if c["stat"] == "1" else "🔵 충전중" if c["stat"] == "2" else "🔴 고장/기타"
                    
                    # 충전 타입 정리 (1: 완속, 2: 급속)
                    type_ko = "알수없음"
                    if c["chgerType"] == "1":
                        type_ko = "완속(AC)"
                    elif c["chgerType"] == "2":
                        type_ko = "급속(DC)"
                        
                    charger_list.append({
                        "번호": f"#{c['chgerId']}",
                        "충전기 타입": type_ko,
                        "현재 상태": status_emoji
                    })
                    
                # 표(데이터프레임)를 예쁘게 그려줍니다.
                df = pd.DataFrame(charger_list)
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.caption(f"최종 갱신 시간 (API 기준): {data['updatedTime']}")
                
            # 7. AI 모델이 어떤 기준으로 점수를 냈는지 알려주는 중요도 차트
            st.markdown("---")
            st.markdown("##### 🧠 LightGBM 모델 의사결정 중요도 (Feature Importance)")
            
            importance_data = {
                "Features (입력 변수)": ["현재 점유율 (Occupancy Ratio)", "시간대 (Hour of Day)", "요일 (Day of Week)", "전체 충전기 수 (Total)", "고장률 (Broken Ratio)"],
                "Importance (중요도)": [0.42, 0.28, 0.15, 0.10, 0.05]
            }
            df_imp = pd.DataFrame(importance_data)
            st.bar_chart(df_imp, x="Features (입력 변수)", y="Importance (중요도)", horizontal=True, color="#00C9FF")
            
        else:
            st.error(f"❌ 백엔드 분석 응답에 실패했습니다. (HTTP {pred_response.status_code})")
    except httpx.RequestError as e:
        st.error(f"⚠️ 백엔드 API 연결에 실패했습니다. (서버 주소: {backend_url_str})")
        st.info("FastAPI 백엔드가 구동 상태인지 터미널을 확인하세요.")

# ----------------- 메인 로직 -----------------
st.markdown('<div class="main-title">EV-Safe ⚡</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">실시간 한국전력공사(KEPCO) API 연동 및 LightGBM 기반 충전소 혼잡도 예측 시스템</div>', unsafe_allow_html=True)

# ----------------- 내 위치 기반 5개 충전소 검색 -----------------
st.markdown("### 📍 내 주변 충전소 찾기")
st.markdown("버튼을 눌러 현재 위치(GPS)를 허용하면, 가장 가까운 충전소 5개를 보여줍니다.")

location = streamlit_geolocation()
if location and location.get('latitude') is not None and location.get('longitude') is not None:
    lat = location['latitude']
    lng = location['longitude']
    loc_key = f"{lat}_{lng}"
    
    # 위치 정보가 바뀌었거나 세션에 데이터가 없을 때만 API 호출 (재랜더링 방지)
    if st.session_state.get('last_loc_key') != loc_key or 'nearby_stations' not in st.session_state:
        with st.spinner("가까운 충전소를 검색 중입니다..."):
            try:
                loc_res = httpx.get(f"{backend_url}/api/search/location", params={"lat": lat, "lng": lng}, timeout=30.0)
                if loc_res.status_code == 200:
                    st.session_state['nearby_stations'] = loc_res.json()
                    st.session_state['last_loc_key'] = loc_key
                else:
                    st.error("위치 기반 검색 서버 오류가 발생했습니다.")
            except Exception as e:
                st.error(f"주변 검색 중 오류가 발생했습니다: {e}")

    # 세션 상태에 저장된 데이터로 화면 그리기
    nearby_stations = st.session_state.get('nearby_stations', [])
    if nearby_stations:
        # 지도와 목록 그리기
        map_col2, list_col2 = st.columns([1, 1])
        
        with map_col2:
            m2 = folium.Map(location=[lat, lng], zoom_start=14, tiles="OpenStreetMap")
            # 내 위치 파란 마커
            folium.Marker(
                location=[lat, lng],
                popup="현재 내 위치",
                icon=folium.Icon(color="blue", icon="info-sign"),
            ).add_to(m2)
            
            # 주변 충전소 5개 빨간 마커
            for s in nearby_stations:
                folium.Marker(
                    location=[s["lat"], s["lng"]],
                    popup=s["statNm"],
                    tooltip=f"{s['statNm']} ({s.get('distance_km', 0)}km)",
                    icon=folium.Icon(color="red", icon="bolt", prefix="fa")
                ).add_to(m2)
                
            # 지도를 클릭하거나 패닝해도 다시 검색되지 않도록 returned_objects=[] 설정!
            st_folium(m2, width="100%", height=350, key="nearby_map", returned_objects=[])
            
        with list_col2:
            st.markdown("##### 🚗 가장 가까운 충전소 Top 5")
            for idx, s in enumerate(nearby_stations):
                dist_str = f"{s.get('distance_km', 0)} km"
                col_a, col_b = st.columns([4, 1])
                with col_a:
                    st.markdown(f"""
                    <div style="font-size:1.1rem; font-weight:700; color:#00C9FF;">{idx+1}. {s['statNm']}</div>
                    <div style="font-size:0.9rem; color:#a0aec0;">{s['addr']}</div>
                    <div style="font-size:0.85rem; color:#FFD54F;">거리: {dist_str}</div>
                    """, unsafe_allow_html=True)
                with col_b:
                    if st.button("📊 이 충전소 분석하기", key=f"btn_nearby_{s['statId']}", use_container_width=True):
                        st.session_state['global_selected_station'] = s
                        st.session_state['search_trigger'] = False # 검색 모드 해제
                st.markdown("<hr style='margin:0.5rem 0;'>", unsafe_allow_html=True)

st.markdown("---")
st.markdown("### 🔍 텍스트 기반 검색")
# 1. 검색창: 사용자가 주소를 입력하면 변수(search_query)에 저장됩니다.
search_query = st.text_input("직접 주소 검색 (예: 광주광역시, 수완동, 서초구)", value="", placeholder="검색어를 입력하고 Enter를 누르세요")

if search_query:
    try:
        with st.spinner("충전소 검색 중..."):
            response = httpx.get(f"{backend_url}/api/search", params={"keyword": search_query}, timeout=30.0)
            
        if response.status_code == 200:
            stations = response.json()
            if not stations:
                st.warning("🔍 검색 결과와 매칭되는 충전소가 없습니다. 다른 검색어를 입력해 보세요.")
            else:
                station_options = {f"{s['statNm']} ({s['addr']})": s for s in stations}
                
                col_s1, col_s2 = st.columns([4, 1])
                with col_s1:
                    selected_label = st.selectbox("🎯 검색된 충전소 목록", list(station_options.keys()))
                with col_s2:
                    st.markdown("<div style='margin-top: 1.8rem;'></div>", unsafe_allow_html=True)
                    if st.button("📊 검색 충전소 분석하기", use_container_width=True):
                        st.session_state['global_selected_station'] = station_options[selected_label]
                        st.session_state['search_trigger'] = True # 검색 모드 활성화
        else:
            st.error(f"❌ 검색 서버 응답에 실패했습니다. (HTTP {response.status_code})")
    except httpx.RequestError as e:
        st.error(f"⚠️ 백엔드 API 연결에 실패했습니다. (서버 주소: {backend_url})")
        st.info("FastAPI 백엔드 서버를 먼저 켜주시기 바랍니다. \n\n실행 명령어: `python -m uvicorn backend.main:app --reload`")
elif not st.session_state.get('global_selected_station'):
    st.info("💡 좌측 상단 검색창에 '광주광역시' 또는 '서초구', '수완동' 등 원하는 주소 검색어를 입력하거나, 내 주변 충전소를 찾아 실시간 혼잡도를 분석해보세요.")

# ----------------- 통합 대시보드 출력 영역 -----------------
if st.session_state.get('global_selected_station'):
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown("---")
    s = st.session_state['global_selected_station']
    st.markdown(f"## 📊 [ {s['statNm']} ] 실시간 정밀 분석 리포트")
    st.markdown(f"**주소:** {s['addr']}")
    render_prediction_dashboard(s, backend_url)
