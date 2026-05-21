import csv
import html
import json
import random
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus, urlencode, urlparse
from urllib.request import urlopen

import streamlit as st

ROOT = Path(__file__).parent
DATASET_PATH = ROOT / "data" / "apple_music_tracks.csv"
LIMIT = 8

st.set_page_config(page_title="Unheard", page_icon="🎵", layout="wide")

CSS = """
<style>
#MainMenu, footer, [data-testid="stHeader"], [data-testid="stToolbar"], .stDeployButton { display: none; }
.stApp { background:#f5f5f7; color:#17171a; }
.block-container { max-width:none; padding:3.2rem 5.4rem 3rem; }
.hero { display:flex; align-items:center; gap:1rem; margin-bottom:2rem; }
.mark { width:3.25rem; height:3.25rem; border-radius:16px; background:linear-gradient(160deg,#ff6a7b,#fa2d48 48%,#7f1d7a); box-shadow:0 14px 32px rgba(250,45,72,.28); position:relative; flex:0 0 auto; }
.mark:before,.mark:after{content:"";position:absolute;border:2px solid rgba(255,255,255,.9);border-left:0;border-bottom:0;border-radius:50%;transform:rotate(-18deg)}
.mark:before{width:1.85rem;height:1.15rem;left:.75rem;top:.95rem}.mark:after{width:1.35rem;height:.8rem;left:1rem;top:1.55rem}
.eyebrow{margin:0 0 .25rem;color:#fa2d48;font-size:.72rem;font-weight:800;text-transform:uppercase}
.hero h1{margin:0;font-size:2.8rem;line-height:.9;letter-spacing:0}.section-title{margin:0;font-size:2rem;letter-spacing:0}
.taste-pills{display:flex;flex-wrap:wrap;gap:.45rem;margin:.5rem 0 1rem}.pill{display:inline-flex;align-items:center;min-height:1.8rem;padding:0 .65rem;border-radius:999px;background:rgba(23,23,26,.06);color:#303037;font-weight:750;font-size:.9rem}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem}.card{display:flex;flex-direction:column;position:relative;gap:.72rem;min-width:0;overflow:hidden;min-height:21rem;padding:.75rem;border:1px solid rgba(20,20,24,.08);border-radius:8px;background:rgba(255,255,255,.78)}
.rank{position:absolute;top:.95rem;left:.95rem;z-index:2;display:inline-flex;align-items:center;justify-content:center;min-width:2rem;height:2rem;padding:0 .45rem;border-radius:999px;background:rgba(250,45,72,.94);color:white;font-size:.76rem;font-weight:900;box-shadow:0 10px 24px rgba(15,16,20,.18)}
.artwork-frame{display:block;width:100%;aspect-ratio:1/1;border-radius:8px;overflow:hidden;background:linear-gradient(135deg,#2b2d42,#fa2d48 54%,#ffd166);box-shadow:0 12px 28px rgba(15,16,20,.14)}
.artwork-frame img{display:block;width:100%;height:100%;object-fit:cover}.placeholder{display:grid;place-items:center;color:rgba(255,255,255,.86);font-size:2.2rem;font-weight:850}
.song-title,.artist,.meta{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.song-title{font-weight:850}.artist{color:#333338;font-weight:700}.meta,.reason{color:#6f6f78;font-size:.82rem;line-height:1.35}.reason{min-height:2.2rem}
.links{display:grid;grid-template-columns:1fr 1fr;gap:.5rem;margin-top:auto}.links a{display:inline-flex;justify-content:center;align-items:center;min-height:2.25rem;padding:0 .5rem;border-radius:8px;text-decoration:none;font-size:.76rem;font-weight:850;line-height:1.15;text-align:center;white-space:nowrap}.app-link{background:#fa2d48;color:white!important}.web-link{background:rgba(23,23,26,.06);color:#27272c!important}
.empty{display:grid;place-items:center;min-height:45vh;color:#6f6f78;text-align:center}
div[data-testid="stFileUploaderDropzone"]{border:0;border-radius:8px;background:rgba(255,255,255,.58)}div[data-testid="stTextInput"] input,div[data-testid="stButton"] button{border-radius:8px}div[data-testid="stButton"] button{min-height:2.8rem;font-weight:850}
@media(max-width:900px){.block-container{padding:1.25rem 1rem 2rem}.hero{margin-bottom:1rem}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:560px){.grid{grid-template-columns:1fr}}
</style>
"""


def main():
    st.markdown(CSS, unsafe_allow_html=True)
    left, right = st.columns([0.32, 0.68], gap="large")

    with left:
        st.markdown('<div class="hero"><div class="mark"></div><div><p class="eyebrow">Apple Music discovery</p><h1>Unheard</h1></div></div>', unsafe_allow_html=True)
        uploaded = st.file_uploader("플레이리스트 업로드", type=["txt", "csv"])
        emotion = st.text_input("오늘의 분위기", placeholder="예: 비 오는 밤, 차분함, 산책")
        if "seen_keys" not in st.session_state:
            st.session_state.seen_keys = []
        if "last_file" not in st.session_state:
            st.session_state.last_file = None
        if uploaded and uploaded.name != st.session_state.last_file:
            st.session_state.seen_keys = []
            st.session_state.recommendations = []
            st.session_state.last_file = uploaded.name
        clicked = st.button("다시 섞기" if st.session_state.seen_keys else "8곡 추천", type="primary", disabled=uploaded is None, use_container_width=True)

    with right:
        st.markdown('<p class="eyebrow">Never played, likely yours</p><h2 class="section-title">오늘의 8곡</h2>', unsafe_allow_html=True)
        if not uploaded:
            st.markdown('<div class="empty">플레이리스트를 올리면 추천이 시작됩니다.</div>', unsafe_allow_html=True)
            return

        playlist = parse_playlist(read_uploaded_text(uploaded))
        st.markdown(render_taste(playlist), unsafe_allow_html=True)
        if clicked:
            seen = set(st.session_state.seen_keys)
            pool = [song for song in exclude_listened(load_candidates(), playlist) if track_key(song) not in seen]
            picked = select_recommendations(local_rank(playlist, pool, emotion), LIMIT)
            st.session_state.recommendations = [enrich_with_itunes({**song, "key": track_key(song)}) for song in picked]
            st.session_state.seen_keys.extend(song["key"] for song in st.session_state.recommendations)

        recommendations = st.session_state.get("recommendations", [])
        if recommendations:
            st.markdown(render_cards(recommendations), unsafe_allow_html=True)
        else:
            st.markdown('<div class="empty">추천 버튼을 누르면 8곡이 표시됩니다.</div>', unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def load_candidates():
    rows = list(csv.DictReader(DATASET_PATH.open("r", encoding="utf-8-sig", newline="")))
    songs, seen = [], set()
    for row in rows:
        song = {
            "title": clean(row.get("trackName")),
            "artist": clean(row.get("artistName")),
            "album": clean(row.get("collectionName")),
            "genre": clean(row.get("primaryGenreName")),
            "year": extract_year(row.get("releaseDate")),
        }
        if not song["title"] or not song["artist"]:
            continue
        song["url"] = apple_search_url(song)
        key = track_key(song)
        if key not in seen:
            seen.add(key)
            songs.append(song)
    return songs


def read_uploaded_text(uploaded):
    data = uploaded.getvalue()
    if data.startswith(b"\xff\xfe"):
        return data[2:].decode("utf-16le", errors="ignore")
    if data.startswith(b"\xfe\xff"):
        return data[2:].decode("utf-16be", errors="ignore")
    return data.decode("utf-8", errors="ignore")


def parse_playlist(text):
    lines = [line for line in text.replace("\ufeff", "").splitlines() if line.strip()]
    if not lines:
        return []
    delimiter = "\t" if "\t" in lines[0] else ","
    headers = [normalize_header(value) for value in split_line(lines[0], delimiter)]
    ti = first_index(headers, ["이름", "name", "title", "trackname", "song", "songname"])
    ai = first_index(headers, ["아티스트", "artist", "artists", "artistname"])
    album_i = first_index(headers, ["앨범", "album", "albumname"])
    genre_i = first_index(headers, ["장르", "genre", "genres", "primarygenre"])
    year_i = first_index(headers, ["연도", "year", "releasedate", "releaseyear"])
    if ti >= 0 and ai >= 0:
        return [
            {"title": value_at(cols := split_line(line, delimiter), ti), "artist": value_at(cols, ai), "album": value_at(cols, album_i), "genre": value_at(cols, genre_i), "year": extract_year(value_at(cols, year_i))}
            for line in lines[1:]
            if value_at(split_line(line, delimiter), ti) and value_at(split_line(line, delimiter), ai)
        ]
    return [track for track in (parse_loose_line(line) for line in lines) if track["title"] and track["artist"]]


def local_rank(playlist, pool, emotion):
    profile = set(tokenize(" ".join(f"{t['title']} {t['artist']} {t.get('album','')} {t.get('genre','')} {t.get('year','')}" for t in playlist) + " " + emotion))
    genres = {compact(t.get("genre")) for t in playlist if t.get("genre")}
    artists = {compact(t.get("artist")) for t in playlist if t.get("artist")}
    emotion_tokens = set(tokenize(emotion))
    ranked = []
    for song in pool:
        tokens = tokenize(f"{song['title']} {song['artist']} {song.get('album','')} {song.get('genre','')} {song.get('year','')}")
        genre_hit = compact(song.get("genre")) in genres
        artist_hit = compact(song.get("artist")) in artists
        emotion_overlap = sum(1 for token in tokens if token in emotion_tokens)
        score = min(100, sum(1 for token in tokens if token in profile) * 8 + emotion_overlap * 12 + (32 if genre_hit else 0) + (14 if artist_hit else 0) + 4)
        ranked.append({**song, "score": round(score), "reason": build_reason(song, genre_hit, artist_hit, emotion_overlap)})
    return sorted(ranked, key=lambda item: (-item["score"], item["title"]))


def select_recommendations(ranked, limit):
    pool = ranked[: min(len(ranked), 160)]
    random.shuffle(pool)
    selected, artist_counts, album_counts = [], Counter(), Counter()
    for song in pool:
        artist, album = compact(song.get("artist")), compact(song.get("album"))
        if artist_counts[artist] >= 2 or album_counts[album] >= 2:
            continue
        selected.append(song)
        artist_counts[artist] += 1
        album_counts[album] += 1
        if len(selected) == limit:
            return selected
    return selected + [song for song in pool if track_key(song) not in {track_key(s) for s in selected}][: limit - len(selected)]


@lru_cache(maxsize=2048)
def itunes_lookup(title, artist):
    try:
        query = urlencode({"term": f"{title} {artist}", "media": "music", "entity": "song", "country": "KR", "limit": 8})
        with urlopen(f"https://itunes.apple.com/search?{query}", timeout=4) as response:
            return json.loads(response.read().decode("utf-8")).get("results", [])
    except OSError:
        return []


def enrich_with_itunes(song):
    result = best_itunes_result(itunes_lookup(song["title"], song["artist"]), song)
    if not result:
        web_url = song.get("url") or apple_search_url(song)
        return {**song, "url": app_music_url(web_url), "web_url": web_url, "image": ""}
    web_url = result.get("trackViewUrl") or song.get("url") or apple_search_url(song)
    image = result.get("artworkUrl100", "").replace("100x100bb", "600x600bb")
    return {**song, "image": image, "url": app_music_url(web_url), "web_url": web_url}


def best_itunes_result(results, song):
    title, artist = compact(song["title"]), compact(song["artist"].split(",")[0])
    for result in results:
        rt, ra = compact(result.get("trackName")), compact(result.get("artistName"))
        if (rt == title or rt in title or title in rt) and (ra == artist or ra in artist or artist in ra):
            return result
    return None


def render_taste(playlist):
    counts = Counter(t.get("genre") for t in playlist if t.get("genre")).most_common(4) + Counter(t.get("artist") for t in playlist if t.get("artist")).most_common(4)
    pills = "".join(f'<span class="pill">{escape(label)} {count}</span>' for label, count in counts) or '<span class="pill">취향 분포 없음</span>'
    return f'<div class="taste-pills">{pills}</div>'


def render_cards(items):
    cards = []
    for index, item in enumerate(items, 1):
        art = f'<span class="artwork-frame"><img src="{escape(item.get("image"))}" alt=""></span>' if item.get("image") else f'<span class="artwork-frame placeholder">{escape((item.get("title") or "U")[:1].upper())}</span>'
        meta = escape(" · ".join(str(v) for v in [item.get("album"), item.get("genre"), item.get("year")] if v))
        cards.append('<article class="card">' f'<span class="rank">{index:02d}</span>{art}<div><div class="song-title">{escape(item.get("title"))}</div><div class="artist">{escape(item.get("artist"))}</div><div class="meta">{meta}</div></div><div class="reason">{escape(item.get("reason"))}</div><div class="links"><a class="app-link" href="{escape(item.get("url"))}">앱</a><a class="web-link" href="{escape(item.get("web_url") or item.get("url"))}" target="_blank" rel="noreferrer">웹 열기</a></div></article>')
    return f'<div class="grid">{"".join(cards)}</div>'


def build_reason(song, genre_hit, artist_hit, emotion_overlap):
    if artist_hit and genre_hit:
        return "이미 좋아한 아티스트/장르 흐름과 가장 가깝습니다."
    if genre_hit and emotion_overlap:
        return f"{song.get('genre')} 취향과 입력한 감정 키워드가 같이 맞습니다."
    if genre_hit:
        return f"{song.get('genre')} 중심의 기존 취향과 가깝습니다."
    if emotion_overlap:
        return "입력한 감정 키워드와 가까운 후보입니다."
    return f"{song.get('artist')} / {song.get('album') or song.get('year') or '후보곡'} 신호가 플레이리스트와 유사합니다."


def exclude_listened(pool, playlist):
    listened = {track_key(track) for track in playlist}
    return [song for song in pool if track_key(song) not in listened]


def split_line(line, delimiter):
    return next(csv.reader([line], delimiter=delimiter))


def parse_loose_line(line):
    match = re.match(r"^\s*(.+?)\s+[-–—]\s+(.+?)\s*$", line)
    return {"title": match.group(1).strip(), "artist": match.group(2).strip(), "album": "", "genre": "", "year": ""} if match else {"title": line.strip(), "artist": "", "album": "", "genre": "", "year": ""}


def app_music_url(web_url):
    parsed = urlparse(web_url)
    return f"music://{parsed.netloc}{parsed.path}{('?' + parsed.query) if parsed.query else ''}" if parsed.netloc.endswith("music.apple.com") else web_url


def apple_search_url(song):
    query = f"{song.get('title', '')} {song.get('artist', '')}"
    return f"https://music.apple.com/kr/search?term={quote_plus(query)}"


def first_index(headers, names):
    wanted = {normalize_header(name) for name in names}
    return next((i for i, header in enumerate(headers) if header in wanted), -1)


def value_at(values, index):
    return values[index].strip() if 0 <= index < len(values) else ""


def normalize_header(value):
    return re.sub(r"[^\w가-힣]+", "", str(value or "").lower())


def tokenize(value):
    return re.findall(r"[\w가-힣]+", str(value or "").lower())


def compact(value):
    return "".join(tokenize(value))


def track_key(track):
    return f"{compact(track.get('title'))}::{compact(track.get('artist'))}"


def extract_year(value):
    match = re.search(r"\b(?:19|20)\d{2}\b", str(value or ""))
    return match.group(0) if match else clean(value)


def clean(value):
    return str(value or "").strip()


def escape(value):
    return html.escape(str(value or ""), quote=True)


if __name__ == "__main__":
    main()
