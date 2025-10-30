import streamlit as st
import pandas as pd
import numpy as np
from io import BytesIO
from datetime import datetime

########################################
# 0. Streamlit Secrets 설정 (환경변수 대체)
########################################
# Streamlit secrets를 사용하여 API 키 및 민감한 정보를 관리합니다.
# 로컬 개발: .streamlit/secrets.toml 파일에서 읽어옴
# Streamlit Cloud: 대시보드 설정에서 입력

# Gemini API 설정 읽기
try:
    GEMINI_API_KEY = st.secrets["gemini"]["api_key"]
    GEMINI_MODEL = st.secrets["gemini"]["model"]
    GEMINI_ENABLED = st.secrets["gemini"]["enabled"]
except KeyError as e:
    st.warning(f"⚠️ Secrets 설정이 누락되었습니다: {e}")
    GEMINI_ENABLED = False

########################################
# 1. 페이지 기본 설정
########################################
st.set_page_config(
    page_title="mySUNI PI Dashboard",
    layout="wide"
)

st.title("mySUNI 교육 PI Dashboard")
st.caption("업로드한 Raw Data 기반으로 주요 PI 지표/차트/Insight를 자동 산출합니다.")

st.markdown("---")

########################################
# 2. 데이터 업로드
########################################
st.header("2. 데이터 업로드")

uploaded_file = st.file_uploader(
    "mySUNI 강의 리스트 엑셀 파일(.xlsx)을 업로드해주세요",
    type=["xlsx"]
)

if uploaded_file is None:
    st.info("⬆️ 먼저 엑셀 파일을 업로드해주세요. (컬럼명은 사전에 정의된 템플릿 형식을 따라야 합니다.)")
    st.stop()

# 엑셀 → DataFrame 변환
df = pd.read_excel(uploaded_file)

########################################
# 3. 전처리 / 파생 컬럼 생성
########################################
st.header("3. 데이터 전처리")

# 기본 컬럼 존재 여부 체크
required_cols = [
    "카테고리명", "채널명", "채널2depth명",
    "카드id", "카드명", "난이도",
    "학습시간", "카드 생성일자",
    "설명", "이수자수", "카드유형"
]

missing_cols = [c for c in required_cols if c not in df.columns]
if len(missing_cols) > 0:
    st.error(f"❌ 필수 컬럼이 누락되었습니다: {missing_cols}")
    st.stop()

# 타입 정리
tmp = df.copy()

# 카드 생성일자 → datetime
tmp["카드 생성일자"] = pd.to_datetime(tmp["카드 생성일자"], errors="coerce")

# 생성 연월(YYYY-MM) 파생
tmp["생성연월"] = tmp["카드 생성일자"].dt.to_period("M").astype(str)

# 연도 파생
tmp["생성연도"] = tmp["카드 생성일자"].dt.year

# 이수자수, 학습시간 숫자형 변환
tmp["이수자수"] = pd.to_numeric(tmp["이수자수"], errors="coerce")
tmp["학습시간"] = pd.to_numeric(tmp["학습시간"], errors="coerce")

# 효율 지표: 학습시간 대비 이수자수
# (짧은 시간 대비 많이 들은 강의일수록 효율적)
tmp["이수효율(이수자/시간)"] = np.where(
    tmp["학습시간"] > 0,
    tmp["이수자수"] / tmp["학습시간"],
    np.nan
)

st.success("✅ 전처리 및 파생 컬럼 생성 완료")
with st.expander("전처리된 샘플 데이터 보기", expanded=False):
    st.dataframe(tmp.head(10))

st.markdown("---")

########################################
# 4. 주요 PI 계산
########################################
st.header("4. 주요 PI 요약 지표 (PI Summary)")

total_courses = tmp["카드id"].nunique()
total_learners = tmp["이수자수"].sum()
avg_learners_per_course = tmp["이수자수"].mean()
avg_duration = tmp["학습시간"].mean()
avg_efficiency = tmp["이수효율(이수자/시간)"].mean()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("총 강의 수", f"{total_courses:,.0f}")
col2.metric("총 이수자 수 합계", f"{total_learners:,.0f}")
col3.metric("강의당 평균 이수자 수", f"{avg_learners_per_course:,.1f}")
col4.metric("평균 학습시간(분 단위 가정)", f"{avg_duration:,.1f}")
col5.metric("평균 이수 효율(이수자/시간)", f"{avg_efficiency:,.2f}")

st.caption("- 총 강의 수: unique 카드id 기준")
st.caption("- 평균 이수 효율: 학습시간 1단위당 이수자수 비율 (짧고 많이 듣는 콘텐츠일수록 높음)")

st.markdown("---")

########################################
# 5. 카테고리 / 난이도 / 유형별 분포
########################################
st.header("5. 카테고리/난이도/유형별 분포")

# 카테고리별 강의 수 & 이수자수 합계
cat_stats = tmp.groupby("카테고리명").agg({
    "카드id": "nunique",
    "이수자수": "sum"
}).reset_index().rename(
    columns={
        "카드id": "강의수",
        "이수자수": "이수자수합계"
    }
)

colA, colB = st.columns(2)

with colA:
    st.subheader("카테고리별 강의 수")
    st.bar_chart(cat_stats.set_index("카테고리명")["강의수"])

with colB:
    st.subheader("카테고리별 이수자수 합계")
    st.bar_chart(cat_stats.set_index("카테고리명")["이수자수합계"])

# 난이도별 분포
level_stats = tmp.groupby("난이도").agg({
    "카드id": "nunique",
    "이수자수": "mean",
    "학습시간": "mean"
}).reset_index().rename(columns={
    "카드id": "강의수",
    "이수자수": "평균 이수자수",
    "학습시간": "평균 학습시간"
})

with st.expander("난이도별 강의 특성", expanded=True):
    st.dataframe(level_stats)

# 카드유형별 분포
type_stats = tmp.groupby("카드유형").agg({
    "카드id": "nunique",
    "이수자수": "sum"
}).reset_index().rename(columns={
    "카드id": "강의수",
    "이수자수": "이수자수합계"
})

with st.expander("카드유형별 강의 수 / 이수자수 합계", expanded=False):
    st.dataframe(type_stats)

st.markdown("---")

########################################
# 6. 월별 강의 생성 추이
########################################
st.header("6. 월별 신규 강의 생성 현황")

monthly_new_courses = tmp.groupby("생성연월")["카드id"].nunique().reset_index()
monthly_new_courses = monthly_new_courses.sort_values("생성연월")

monthly_learners = tmp.groupby("생성연월")["이수자수"].sum().reset_index()
monthly_learners = monthly_learners.sort_values("생성연월")

colC, colD = st.columns(2)

with colC:
    st.subheader("월별 신규 강의 수")
    st.line_chart(
        data=monthly_new_courses.set_index("생성연월")["카드id"]
    )

with colD:
    st.subheader("월별 이수자수 합계")
    st.line_chart(
        data=monthly_learners.set_index("생성연월")["이수자수"]
    )

st.caption("- 생성연월은 카드 생성일자를 기준으로 YYYY-MM으로 묶었습니다.")
st.markdown("---")

########################################
# 7. TOP / BOTTOM 강의 분석
########################################
st.header("7. 강의 인기/비인기 분석")

top_n = st.slider("표시할 상위/하위 N 개수", 5, 30, 10)

# TOP N: 이수자수 기준 내림차순
top_courses = tmp.sort_values("이수자수", ascending=False).head(top_n)[
    ["카드id", "카드명", "카테고리명", "난이도", "학습시간", "이수자수", "생성연월", "카드유형", "이수효율(이수자/시간)"]
]

# BOTTOM N: 이수자수 기준 오름차순
bottom_courses = tmp.sort_values("이수자수", ascending=True).head(top_n)[
    ["카드id", "카드명", "카테고리명", "난이도", "학습시간", "이수자수", "생성연월", "카드유형", "이수효율(이수자/시간)"]
]

colE, colF = st.columns(2)

with colE:
    st.subheader(f"이수자수 TOP {top_n}")
    st.dataframe(top_courses.reset_index(drop=True))

with colF:
    st.subheader(f"이수자수 BOTTOM {top_n}")
    st.dataframe(bottom_courses.reset_index(drop=True))

st.markdown("---")

########################################
# 8. 효율 분석 (학습시간 vs 이수자수)
########################################
st.header("8. 학습 효율 분석 (학습시간 대비 이수자수)")

scatter_df = tmp[["카드명", "학습시간", "이수자수", "난이도", "카테고리명"]].dropna()

st.caption("각 점은 1개의 강의입니다. 오른쪽 위 = 길지만 많이 들은 강의 / 왼쪽 위 = 짧지만 많이 들은 강의(효율적).")

st.scatter_chart(
    scatter_df,
    x="학습시간",
    y="이수자수",
    size=None,
    color="난이도"
)

with st.expander("데이터 표 보기", expanded=False):
    st.dataframe(scatter_df.reset_index(drop=True))

st.markdown("---")

########################################
# 9. 자동 Insight 요약
########################################
st.header("9. 자동 Insight 요약")

# Gemini API를 사용한 AI 인사이트 생성
if GEMINI_ENABLED:
    with st.expander("🤖 Gemini AI 기반 인사이트 생성", expanded=False):
        if st.button("✨ AI 인사이트 생성"):
            try:
                import google.generativeai as genai
                
                # Gemini API 설정
                genai.configure(api_key=GEMINI_API_KEY)
                model = genai.GenerativeModel(GEMINI_MODEL)
                
                # 데이터 요약 생성
                data_summary = f"""
                다음은 mySUNI 교육 데이터 분석 결과입니다:
                
                - 총 강의 수: {total_courses:,}개
                - 총 이수자 수: {total_learners:,}명
                - 평균 이수자/강의: {avg_learners_per_course:,.1f}명
                - 평균 학습시간: {avg_duration:,.1f}분
                - 가장 인기있는 강의: {most_popular['카드명']} ({int(most_popular['이수자수']):,}명)
                - 가장 저조한 강의: {least_popular['카드명']} ({int(least_popular['이수자수']):,}명)
                - 가장 인기있는 난이도: {best_level} (평균 {best_level_val:,.1f}명)
                - 가장 저조한 난이도: {worst_level} (평균 {worst_level_val:,.1f}명)
                - 최대 비중 카테고리: {top_cat} ({top_cat_ratio:,.1f}%)
                
                위 데이터를 바탕으로 HRD 담당자를 위한 핵심 인사이트 3가지와 
                실행 가능한 액션 아이템 3가지를 한글로 작성해주세요.
                """
                
                with st.spinner("🔮 Gemini AI가 인사이트를 생성 중입니다..."):
                    response = model.generate_content(data_summary)
                    
                st.success("✅ AI 인사이트 생성 완료!")
                st.markdown("### 🎯 Gemini AI 분석 결과")
                st.markdown(response.text)
                
            except Exception as e:
                st.error(f"❌ AI 인사이트 생성 실패: {str(e)}")
                st.info("💡 Gemini API 키가 올바르게 설정되어 있는지 확인해주세요.")

st.markdown("---")
st.subheader("📊 기본 인사이트 (템플릿)")

# 인사이트용 핵심 수치 추출
most_popular = tmp.sort_values("이수자수", ascending=False).head(1).iloc[0]
least_popular = tmp.sort_values("이수자수", ascending=True).head(1).iloc[0]

# 난이도별 평균 이수자수
level_perf = (
    tmp.groupby("난이도")["이수자수"]
    .mean()
    .sort_values(ascending=False)
)

best_level = level_perf.index[0]
best_level_val = level_perf.iloc[0]
worst_level = level_perf.index[-1]
worst_level_val = level_perf.iloc[-1]

# 카테고리별 비중
cat_share = (
    tmp.groupby("카테고리명")["이수자수"]
    .sum()
    .sort_values(ascending=False)
)
top_cat = cat_share.index[0]
top_cat_val = cat_share.iloc[0]
total_learn = tmp["이수자수"].sum()
top_cat_ratio = (top_cat_val / total_learn * 100) if total_learn > 0 else np.nan

insight_lines = [
    f"- 이수자수가 가장 많은 강의는 '{most_popular['카드명']}'이며, 총 {int(most_popular['이수자수']):,}명이 이수했습니다.",
    f"- 이수자수가 가장 낮은 강의는 '{least_popular['카드명']}'이며, 총 {int(least_popular['이수자수']):,}명 수준으로 확인됩니다. (정비/폐기 후보 가능성)",
    f"- 난이도 기준으로 보면 '{best_level}' 레벨 강의의 평균 이수자수({best_level_val:,.1f})가 가장 높으며, '{worst_level}' 레벨({worst_level_val:,.1f}) 대비 상대적으로 수요가 높습니다.",
    f"- 카테고리 '{top_cat}' 영역 강의가 전체 이수자의 약 {top_cat_ratio:,.1f}%를 차지하고 있어, 학습 수요가 특정 영역에 집중되는 경향이 나타납니다.",
    "- 학습시간 대비 이수효율(이수자/시간)이 높은 강의는 '짧고 많이 듣는' 형태로, Micro-learning 전략(짧은 길이의 고수요 콘텐츠) 강화 근거로 활용할 수 있습니다."
]

for line in insight_lines:
    st.write(line)

st.success("📌 위 Insight는 초기 Draft입니다. 운영 보고용으로 사용할 때는 분기/멤버사/직급 기준 필터를 추가하면 더 강력해집니다.")

########################################
# 끝
########################################

