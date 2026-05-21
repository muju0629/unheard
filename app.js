const playlistFile = document.querySelector("#playlistFile");
const playlistStatus = document.querySelector("#playlistStatus");
const emotionInput = document.querySelector("#emotionInput");
const recommendButton = document.querySelector("#recommendButton");
const summary = document.querySelector("#summary");
const results = document.querySelector("#results");
const emptyState = document.querySelector("#emptyState");

const state = { playlistText: "", seenKeys: [], hasResults: false };

playlistFile.addEventListener("change", async () => {
  const file = playlistFile.files?.[0];
  if (!file) return;
  state.playlistText = await readTextFile(file);
  state.seenKeys = [];
  state.hasResults = false;
  const lineCount = Math.max(state.playlistText.split(/\r\n|\n|\r/).filter(Boolean).length - 1, 0);
  playlistStatus.textContent = `${file.name} · ${lineCount}곡`;
  recommendButton.disabled = !state.playlistText.trim();
});

recommendButton.addEventListener("click", async () => {
  recommendButton.disabled = true;
  recommendButton.textContent = "분석 중...";
  results.innerHTML = "";

  try {
    const response = await fetch("/api/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        playlistText: state.playlistText,
        emotion: emotionInput.value,
        seenKeys: state.seenKeys
      })
    });

    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "추천 실패");

    const recommendations = data.recommendations || [];
    state.hasResults = true;
    state.seenKeys.push(...recommendations.map(songKey));
    renderTaste(data.tasteSummary);
    renderResults(recommendations);
  } catch (error) {
    summary.textContent = error.message;
  } finally {
    recommendButton.disabled = !state.playlistText.trim();
    recommendButton.textContent = state.hasResults ? "다시 섞기" : "8곡 추천";
  }
});

async function readTextFile(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return new TextDecoder("utf-16le").decode(bytes.subarray(2));
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return new TextDecoder("utf-16be").decode(bytes.subarray(2));
  return new TextDecoder("utf-8").decode(bytes);
}

function renderTaste(text) {
  summary.innerHTML = "";
  if (!text) {
    summary.textContent = "취향 분포를 계산할 수 없습니다.";
    return;
  }
  text.split(",").map((item) => item.trim()).filter(Boolean).forEach((item) => {
    const pill = document.createElement("span");
    pill.className = "pill";
    pill.textContent = item;
    summary.appendChild(pill);
  });
}

function renderResults(items) {
  emptyState.classList.add("hidden");
  results.innerHTML = "";
  items.forEach((item, index) => {
    const card = document.createElement("a");
    card.className = "card";
    const webUrl = appleMusicWebUrl(item);
    card.href = appleMusicAppUrl(webUrl);
    card.rel = "noreferrer";
    const art = item.image
      ? `<span class="artwork-frame"><img class="artwork" alt="" src="${escapeHtml(item.image)}" /></span>`
      : `<div class="artwork-placeholder" aria-hidden="true">${escapeHtml(initials(item))}</div>`;
    card.innerHTML = `
      ${art}
      <div>
        <div class="title">${escapeHtml(item.title)}</div>
        <div class="artist">${escapeHtml(item.artist)}</div>
        <div class="meta">${escapeHtml([item.album, item.genre, item.year].filter(Boolean).join(" · "))}</div>
      </div>
      <div class="reason">${escapeHtml(item.reason || "")}</div>
      <div class="score">${String(index + 1).padStart(2, "0")} · ${Math.round(item.score || 0)} · Apple Music</div>
    `;
    results.appendChild(card);
  });
}

function appleMusicWebUrl(item) {
  return item.url || `https://music.apple.com/kr/search?term=${encodeURIComponent(`${item.title} ${item.artist}`)}`;
}

function appleMusicAppUrl(url) {
  try {
    const parsed = new URL(url);
    if (!parsed.hostname.endsWith("music.apple.com")) return url;
    return `music://${parsed.hostname}${parsed.pathname}${parsed.search}`;
  } catch {
    return url;
  }
}

function songKey(item) {
  return item.key || [item.title, item.artist].map(compactText).join("::");
}

function compactText(value) {
  return String(value || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
}

function initials(item) {
  return String(item.title || item.artist || "U").trim().slice(0, 1).toUpperCase();
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
