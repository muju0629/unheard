# Unheard

Playlist-based music recommender prototype with no AI provider and no Spotify API requirement.

## Candidate Dataset

Put the Kaggle CSV here:

```text
data/apple_music_tracks.csv
```

The server auto-detects common columns such as:

- `title`, `track_name`, `song_name`, `name`
- `artist`, `artist_name`, `artists`
- `album`, `album_name`
- `genre`, `primary_genre`
- `year`, `release_date`
- `artwork_url`, `image_url`, `cover_url`
- `url`, `apple_music_url`, `track_url`
- `popularity`, `rank`, `score`

If `data/apple_music_tracks.csv` is missing or title/artist columns cannot be detected, the app falls back to `data/candidates.json`.

## Run

```bash
cd /Users/muju/Coding/unheard/unheard-ai
npm start
```

Open:

```text
http://localhost:5174
```

## How It Works

1. Upload a playlist file.
2. Optionally type your current mood.
3. The backend loads candidate songs from the Kaggle CSV.
4. Songs already in the uploaded playlist are removed by title + artist.
5. A local scoring algorithm ranks songs by genre, artist, metadata, and mood keyword overlap.
6. Results link to Apple Music search unless the dataset provides a direct URL.

No Gemini, OpenAI, Ollama, or Spotify calls are used in this version.

## Streamlit Deploy

This repo also includes a Streamlit version for Streamlit Community Cloud:

```text
streamlit_app.py
requirements.txt
data/apple_music_tracks.csv
```

Local run, after installing Streamlit:

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Deploy:

1. Push this project to GitHub.
2. Go to `https://share.streamlit.io`.
3. Create a new app from the GitHub repo.
4. Set the main file path to `streamlit_app.py`.
5. Deploy.

The Streamlit app shows two links per recommendation:

- `앱에서 듣기`: opens `music://music.apple.com/...` for the Apple Music app when supported.
- `웹으로 열기`: opens the normal Apple Music web URL as fallback.
