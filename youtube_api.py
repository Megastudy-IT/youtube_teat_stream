import streamlit as st
import pandas as pd
from googleapiclient.discovery import build

# -----------------------
# 설정
# -----------------------
st.set_page_config(page_title="YouTube 인기 동영상 대시보드", layout="wide")

# 실제 배포 시에는 st.secrets["YOUTUBE_API_KEY"] 사용 권장
API_KEY = "AIzaSyAN9OxopjRiaWZBktE5g5bJv2AYxiv11dA"

# YouTube 영상 카테고리(주요)
CATEGORY_MAP = {
    "Film & Animation": "1",
    "Autos & Vehicles": "2",
    "Music": "10",
    "Pets & Animals": "15",
    "Sports": "17",
    "Short Movies": "18",
    "Travel & Events": "19",
    "Gaming": "20",
    "People & Blogs": "22",
    "Comedy": "23",
    "Entertainment": "24",
    "News & Politics": "25",
    "Howto & Style": "26",
    "Education": "27",
    "Science & Technology": "28",
    "Nonprofits & Activism": "29",
}

# -----------------------
# API / 데이터 함수
# -----------------------
@st.cache_resource
def get_youtube_client(api_key: str):
    return build("youtube", "v3", developerKey=api_key)

def get_popular_videos(youtube, region="KR", category_id=None, max_results=10):
    params = {
        "part": "snippet,statistics,contentDetails,topicDetails",
        "chart": "mostPopular",
        "regionCode": region,
        "maxResults": max_results,
    }
    if category_id is not None:
        params["videoCategoryId"] = str(category_id)
    return youtube.videos().list(**params).execute()

def response_to_dataframe(response):
    items = response.get("items", [])
    rows = []
    for item in items:
        snippet = item.get("snippet", {}) or {}
        statistics = item.get("statistics", {}) or {}
        content = item.get("contentDetails", {}) or {}
        topics = item.get("topicDetails", {}) or {}

        video_id = item.get("id")
        rows.append(
            {
                "video_id": video_id,
                "video_url": f"https://www.youtube.com/watch?v={video_id}" if video_id else None,
                "title": snippet.get("title"),
                "channel": snippet.get("channelTitle"),
                "publishedAt": snippet.get("publishedAt"),
                "categoryId": snippet.get("categoryId"),
                "viewCount": statistics.get("viewCount"),
                "likeCount": statistics.get("likeCount"),
                "commentCount": statistics.get("commentCount"),
                "duration": content.get("duration"),
                "tags": snippet.get("tags"),
                "topics": topics.get("topicIds"),
            }
        )
    df = pd.DataFrame(rows)

    # 타입 정리
    for col in ["viewCount", "likeCount", "commentCount"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "publishedAt" in df.columns:
        df["publishedAt"] = pd.to_datetime(df["publishedAt"], errors="coerce")

    return df

@st.cache_data(ttl=600)
def fetch_category_df(api_key: str, region: str, category_id: str, max_results: int = 10):
    youtube = get_youtube_client(api_key)
    resp = get_popular_videos(youtube, region=region, category_id=category_id, max_results=max_results)
    return response_to_dataframe(resp)

# -----------------------
# UI
# -----------------------
st.title("YouTube 인기급상승 동영상 (카테고리 2개 비교)")

with st.sidebar:
    st.header("설정")
    region = st.text_input("지역 코드 (regionCode)", value="KR", help='예: "KR", "US", "JP"')

    category_names = list(CATEGORY_MAP.keys())
    selected = st.multiselect(
        "카테고리 2개 선택",
        options=category_names,
        default=["Music", "Gaming"] if "Music" in CATEGORY_MAP and "Gaming" in CATEGORY_MAP else None,
    )
    max_per_category = st.slider("카테고리당 최대 출력 영상 수", min_value=1, max_value=10, value=10)

    run = st.button("불러오기", type="primary")

if not run:
    st.info("왼쪽에서 카테고리 2개를 선택한 뒤 '불러오기'를 누르세요.")
    st.stop()

if len(selected) != 2:
    st.error("카테고리를 정확히 2개 선택해야 합니다.")
    st.stop()

if not API_KEY or API_KEY == "YOUR_YOUTUBE_API_KEY":
    st.error("API_KEY를 설정하세요. (배포 시 st.secrets 사용 권장)")
    st.stop()

cat1_name, cat2_name = selected
cat1_id, cat2_id = CATEGORY_MAP[cat1_name], CATEGORY_MAP[cat2_name]

with st.spinner("데이터 로드 중..."):
    df1 = fetch_category_df(API_KEY, region, cat1_id, max_per_category)
    df2 = fetch_category_df(API_KEY, region, cat2_id, max_per_category)

# -----------------------
# 요약/차트
# -----------------------
avg1 = float(df1["viewCount"].mean()) if len(df1) and df1["viewCount"].notna().any() else 0.0
avg2 = float(df2["viewCount"].mean()) if len(df2) and df2["viewCount"].notna().any() else 0.0

summary = pd.DataFrame(
    {
        "category": [cat1_name, cat2_name],
        "avg_viewCount": [avg1, avg2],
    }
).set_index("category")

st.subheader("카테고리 평균 조회수")
st.bar_chart(summary, height=280)

# -----------------------
# 데이터프레임 출력
# -----------------------
colA, colB = st.columns(2)

with colA:
    st.subheader(f"{cat1_name} (Top {max_per_category})")
    show1 = df1.copy()
    # 보기 좋게 컬럼 정리
    show1 = show1[["title", "channel", "viewCount", "likeCount", "commentCount", "publishedAt", "video_url"]]
    st.dataframe(show1, use_container_width=True, hide_index=True)

with colB:
    st.subheader(f"{cat2_name} (Top {max_per_category})")
    show2 = df2.copy()
    show2 = show2[["title", "channel", "viewCount", "likeCount", "commentCount", "publishedAt", "video_url"]]
    st.dataframe(show2, use_container_width=True, hide_index=True)
