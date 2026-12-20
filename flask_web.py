import json
import os
import re
import subprocess
import urllib.parse
import urllib.request
import socket
from flask import Flask, jsonify, redirect, render_template_string, request, url_for

app = Flask(__name__)

# Name of the stored playlist currently loaded in the MPD queue by this app
loaded_playlist = None
last_selected_station = ""

# Simple in-memory caches so we only query external APIs once per track/station
art_cache = {}
station_logo_cache = {}

HTML_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
<title>PhatBeast</title>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/x-icon" href="/images/favicon.ico">
<link rel="stylesheet" href="https://www.w3schools.com/w3css/6/w3.css">
<link rel="stylesheet" href="https://www.w3schools.com/lib/w3-theme-black.css">
<link href="https://fonts.googleapis.com/css2?family=Bungee+Shade&family=Roboto:wght@400;500;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/4.3.0/css/font-awesome.min.css">
<style>
  html, body {
    height: 100%;
    margin: 0;
    background-color: #141414;
    color: #f1f1f1;
    display: flex;
    flex-direction: column;
    font-family: 'Roboto', sans-serif;
  }
  .jumbotron-wrap {
    flex: 1 0 auto;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 18px 16px 26px 16px;
    background: radial-gradient(circle at top, #262626 0%, #121212 100%);
  }
  .carousel-stage {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 16px;
    max-width: 1140px;
    width: 100%;
    margin: 0 auto;
  }
  .nav-arrow {
    background-color: #2a2a2a;
    color: #ffffff;
    border: 1px solid #444;
    border-radius: 50%;
    width: 52px;
    height: 52px;
    min-width: 52px;
    font-size: 22px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: background-color 0.2s, opacity 0.2s, transform 0.15s;
  }
  .nav-arrow:hover:not(:disabled) {
    background-color: #444;
    transform: scale(1.06);
  }
  .nav-arrow:disabled {
    opacity: 0.25;
    cursor: not-allowed;
  }
  .phase-slide {
    display: none;
    width: 100%;
    animation: fadeIn 0.28s ease;
  }
  .phase-slide.active {
    display: block;
  }
  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .phase-prompt {
    text-align: center;
    color: #bdbdbd;
    font-size: 1.12rem;
    margin-bottom: 16px;
    letter-spacing: 0.3px;
  }
  .pair-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
    gap: 24px;
    width: 100%;
  }
  .noir-card {
    background-color: #1e1e1e;
    border: 1px solid #333;
    border-radius: 12px;
    padding: 24px;
    min-height: 345px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.5);
  }
  .noir-card h4 {
    margin-top: 0;
    margin-bottom: 14px;
    font-weight: 500;
    font-size: 1.2rem;
    color: #e0e0e0;
    border-bottom: 1px solid #2e2e2e;
    padding-bottom: 10px;
  }
  .noir-select {
    width: 100%;
    flex: 1 1 auto;
    background-color: #141414;
    color: #f1f1f1;
    border: 1px solid #3c3c3c;
    border-radius: 6px;
    padding: 10px;
    font-size: 16px;
    outline: none;
  }
  .noir-select option {
    padding: 7px 10px;
  }
  .noir-select option:checked {
    background-color: #424242;
    color: #ffffff;
  }
  .phase-dots {
    display: flex;
    justify-content: center;
    gap: 10px;
    margin-top: 18px;
  }
  .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background-color: #444;
    transition: background-color 0.2s;
  }
  .dot.active {
    background-color: #e0e0e0;
  }
  .now-playing-box {
    margin: auto;
    width: 100%;
    padding: 20px;
    background-color: #141414;
    border: 1px solid #333;
    border-radius: 8px;
    min-height: 225px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
  }
  #mpdStatus {
    font-size: 1.12rem;
    line-height: 1.55;
    color: #e8e8e8;
    white-space: pre-line;
    word-break: break-word;
  }
  .album-frame {
    width: 225px;
    height: 225px;
    margin: auto;
    border-radius: 8px;
    background-color: #141414;
    border: 1px solid #333;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }
  .album-frame img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    background-color: #141414;
  }
  footer.noir-footer {
    flex-shrink: 0;
    background-color: #0d0d0d;
    border-top: 1px solid #282828;
    padding: 10px 18px;
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 12px;
    font-size: 0.9rem;
  }
  #trackSource {
    justify-self: start;
    color: #8f8f8f;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 100%;
  }
  #status {
    justify-self: center;
    color: #bdbdbd;
    text-align: center;
    min-height: 20px;
  }
  #volumeDisplay {
    justify-self: end;
    color: #cfcfcf;
    font-weight: 500;
    white-space: nowrap;
  }
  @media (max-width: 640px) {
    footer.noir-footer {
      grid-template-columns: 1fr 1fr;
      row-gap: 6px;
    }
    #status {
      grid-column: 1 / -1;
      order: -1;
    }
  }
</style>
</head>
<body>

<!-- Slide-in Sidebar Navigation -->
<nav class="w3-sidebar w3-bar-block w3-card w3-top w3-animate-left w3-theme-d2" style="display:none;z-index:4;width:280px;max-width:85%;" id="mySidebar">
  <button onclick="w3_close()" class="w3-bar-item w3-button w3-medium w3-theme-l1 w3-right-align" style="padding:6px 12px;">Close &times;</button>
  <div class="w3-container" style="padding:8px 14px;">
    <h5 style="margin:4px 0 8px 0;"><i class="fa fa-power-off"></i> System Power</h5>

    <!-- Hostname & IP Info Box -->
    <div style="background:#141414;border:1px solid #3c3c3c;border-radius:6px;padding:8px 10px;margin-bottom:10px;font-size:14px;line-height:1.45;color:#e0e0e0;">
      <div>My hostname is <strong style="color:#0dcaf0;">{{ hostname }}</strong></div>
      <div>My IP is <strong style="color:#0dcaf0;">{{ ip_address }}</strong></div>
    </div>
    <form action="/control/shutdown" method="post" style="margin-bottom:16px;">
      <button type="submit" class="w3-button w3-block w3-red w3-round w3-md" style="padding:7px 12px;font-weight:600;">
        <i class="fa fa-power-off"></i> Shutdown
      </button>
    </form>
    <form action="/control/reboot" method="post" style="margin-bottom:16px;">
      <button type="submit" class="w3-button w3-block w3-amber w3-round w3-md" style="padding:7px 12px;font-weight:600;">
        <i class="fa fa-refresh"></i> Reboot
      </button>
    </form>
    <button type="button" onclick="w3_close()" class="w3-button w3-block w3-grey w3-round w3-md" style="padding:7px 12px;font-weight:600;">
      Cancel
    </button>
  </div>
</nav>

<div class="w3-overlay w3-animate-opacity" onclick="w3_close()" style="cursor:pointer;display:none;" id="myOverlay"></div>

<!-- Top Bar -->
<div class="w3-bar w3-theme-d4 w3-padding-small" style="border-bottom:1px solid #262626;">
  <button onclick="w3_open()" class="w3-bar-item w3-button w3-large w3-hover-dark-grey"><i class="fa fa-bars"></i></button>
  <span class="w3-bar-item" style="font-family:'Bungee Shade',cursive;font-size:1.35rem;letter-spacing:1px;">PHATBEATIFUL</span>
</div>

<!-- Maximized Jumbotron Carousel -->
<main class="jumbotron-wrap">
  <div class="carousel-stage">
    <!-- Left Navigation Arrow -->
    <button id="prevSlideBtn" class="nav-arrow" onclick="turnCarousel(-1)" aria-label="Previous Phase">&#10094;</button>

    <!-- PHASE 1: Selection Pair -->
    <section id="phase1" class="phase-slide active">
      <div class="phase-prompt">What do you feel like listening to?</div>
      <div class="pair-grid">
        <!-- Card 1: Genre / Playlist Picker -->
        <div class="noir-card">
          <h4>1. Choose a Genre</h4>
          <select id="playlistBox" class="noir-select" size="9" onchange="loadPlaylistItems(this.value)" onclick="loadPlaylistItems(this.value)">
            {% for pl in playlists %}
            <option value="{{ pl }}">{{ pl }}</option>
            {% endfor %}
          </select>
        </div>

        <!-- Card 2: Station / Track Picker + Play Button -->
        <div class="noir-card">
          <h4>2. Pick a Station or Track</h4>
          <select id="itemBox" class="noir-select" size="8"></select>
          <button class="w3-button w3-block w3-light-grey w3-hover-white w3-round-large w3-margin-top" onclick="playSelection()" style="font-weight:700;letter-spacing:0.5px;padding:10px 16px;">
            &#9654; PLAY SELECTION
          </button>
        </div>
      </div>
    </section>

    <!-- PHASE 2: Controls Pair -->
    <section id="phase2" class="phase-slide">
      <div class="phase-prompt">Your selection is playing — control playback &amp; volume</div>
      <div class="pair-grid">
        <!-- Card 3: Player Controls -->
        <div class="noir-card w3-center">
          <h4>Player Controls</h4>
          <div>
            <i class="fa fa-desktop w3-margin-bottom w3-text-light-grey" style="font-size:74px;"></i>
          </div>
          <div>
            <button class="w3-button w3-medium w3-dark-grey w3-hover-light-grey w3-round" onclick="control('prev')">&#9194; PREV</button>
            <button class="w3-button w3-medium w3-light-grey w3-hover-white w3-round" onclick="control('toggle')" style="font-weight:700;">PLAY &#9199; PAUSE</button>
            <button class="w3-button w3-medium w3-dark-grey w3-hover-light-grey w3-round" onclick="control('next')">&#9193; NEXT</button>
          </div>
        </div>

        <!-- Card 4: Volume Controls -->
        <div class="noir-card w3-center">
          <h4>Volume Controls</h4>
          <div>
            <i class="fa fa-volume-up w3-margin-bottom w3-text-light-grey" style="font-size:74px;"></i>
          </div>
          <div>
            <button class="w3-button w3-medium w3-dark-grey w3-hover-light-grey w3-round" onclick="control('vol_down')">&#128265; Volume -10</button>
            <button class="w3-button w3-medium w3-dark-grey w3-hover-light-grey w3-round" onclick="control('vol_up')">&#128266; Volume +10</button>
          </div>
        </div>
      </div>
    </section>

    <!-- PHASE 3: Now Playing Info & Album Art Pair -->
    <section id="phase3" class="phase-slide">
      <div class="phase-prompt">Now Playing</div>
      <div class="pair-grid">
        <!-- Card 5: Track Metadata / MPD Status -->
        <div class="noir-card w3-center">
          <h4>Track &amp; Status Info</h4>
          <div class="now-playing-box">
            <div id="mpdStatus">Checking MPD status...</div>
          </div>
        </div>

        <!-- Card 6: Album Art / Station Logo -->
        <div class="noir-card w3-center">
          <h4 id="artCardTitle">Album Art</h4>
          <div class="album-frame" id="albumArtBox">
            <i class="fa fa-music" style="font-size:72px;color:#444;"></i>
          </div>
        </div>
      </div>
    </section>

    <!-- Right Navigation Arrow -->
    <button id="nextSlideBtn" class="nav-arrow" onclick="turnCarousel(1)" aria-label="Next Phase">&#10095;</button>
  </div>

  <!-- Phase Progress Dots -->
  <div class="phase-dots">
    <span id="dot1" class="dot active"></span>
    <span id="dot2" class="dot"></span>
    <span id="dot3" class="dot"></span>
  </div>
</main>

<!-- Footer: Source on Left, Action Feedback in Center, Volume on Right -->
<footer class="noir-footer">
  <div id="trackSource" title="">Source: —</div>
  <div id="status"></div>
  <div id="volumeDisplay"><i class="fa fa-volume-up"></i> Volume: —</div>
</footer>

<script>
function w3_open() {
  document.getElementById("mySidebar").style.display = "block";
  document.getElementById("myOverlay").style.display = "block";
}

function w3_close() {
  document.getElementById("mySidebar").style.display = "none";
  document.getElementById("myOverlay").style.display = "none";
}

// --- 3-Phase Carousel Logic ---
var currentPhase = 1;
var hasPlayedSelection = false;

function updateCarouselUI() {
  for (var p = 1; p <= 3; p++) {
    document.getElementById('phase' + p).classList.toggle('active', p === currentPhase);
    document.getElementById('dot' + p).classList.toggle('active', p === currentPhase);
  }
  var prevBtn = document.getElementById('prevSlideBtn');
  var nextBtn = document.getElementById('nextSlideBtn');

  if (currentPhase === 1) {
    prevBtn.disabled = true;
    nextBtn.disabled = !hasPlayedSelection;
  } else {
    prevBtn.disabled = false;
    nextBtn.disabled = false;
  }
}

function turnCarousel(delta) {
  if (currentPhase === 1 && delta > 0 && !hasPlayedSelection) {
    setStatus('Select a track and press PLAY SELECTION first.');
    return;
  }
  if (currentPhase === 1 && delta < 0) {
    return;
  }
  currentPhase += delta;
  if (currentPhase > 3) { currentPhase = 1; }
  if (currentPhase < 1) { currentPhase = 1; }
  updateCarouselUI();
}

var playlistBox = document.getElementById('playlistBox');
var itemBox = document.getElementById('itemBox');
var statusLine = document.getElementById('status');
var trackSourceBox = document.getElementById('trackSource');
var volumeDisplayBox = document.getElementById('volumeDisplay');
var lastLoadedGenre = "";
var activeFetchController = null;

function setStatus(msg) { statusLine.textContent = msg; }

function post(url, body) {
  return fetch(url, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Requested-With': 'fetch'},
    body: JSON.stringify(body || {})
  }).then(function(r) { return r.json(); });
}

function control(action) {
  post('/control/' + action).then(function(d) {
    setStatus(d.ok ? '' : d.message);
    if (d.volume) {
      volumeDisplayBox.innerHTML = '<i class="fa fa-volume-up"></i> Volume: ' + d.volume;
    }
    refreshStatusSoon();
  }).catch(function() { setStatus('Could not reach the server.'); });
}

function loadPlaylistItems(name, forceReload) {
  if (!name) { return; }
  if (!forceReload && name === lastLoadedGenre && itemBox.options.length > 0) {
    return;
  }
  lastLoadedGenre = name;

  if (activeFetchController) {
    activeFetchController.abort();
  }
  activeFetchController = new AbortController();

  itemBox.innerHTML = '';
  setStatus('Loading "' + name + '"...');

  fetch('/api/playlist_items?name=' + encodeURIComponent(name), {
    signal: activeFetchController.signal
  })
    .then(function(r) { return r.json(); })
    .then(function(d) {
      if (!d.ok) { setStatus(d.message); return; }
      itemBox.innerHTML = '';
      d.items.forEach(function(entry) {
        var opt = document.createElement('option');
        opt.value = entry.pos;
        opt.textContent = entry.label;
        itemBox.appendChild(opt);
      });
      if (itemBox.options.length > 0) { itemBox.selectedIndex = 0; }
      setStatus(d.items.length + ' station(s) in "' + name + '"');
    })
    .catch(function(err) {
      if (err.name !== 'AbortError') {
        setStatus('Could not read playlist items.');
      }
    });
}

playlistBox.addEventListener('change', function() {
  loadPlaylistItems(playlistBox.value, false);
});

function playSelection() {
  if (!playlistBox.value) { setStatus('Select a genre first.'); return; }
  if (!itemBox.value) { setStatus('Select a station or track first.'); return; }
  var selectedOpt = itemBox.options[itemBox.selectedIndex];
  var stationLabel = selectedOpt ? selectedOpt.textContent : '';
  post('/control/play', {
    playlist: playlistBox.value,
    position: itemBox.value,
    station_label: stationLabel
  }).then(function(d) {
    setStatus(d.message);
    if (d.ok) {
      hasPlayedSelection = true;
      currentPhase = 2;
      updateCarouselUI();
    }
    refreshStatusSoon();
  }).catch(function() { setStatus('Could not reach the server.'); });
}

// --- Metadata Card & Album Art / Station Logo ---
var mpdStatusBox = document.getElementById('mpdStatus');
var albumArtBox = document.getElementById('albumArtBox');
var artCardTitle = document.getElementById('artCardTitle');
var currentArtKey = '';
var statusTimer = null;

function showPlaceholderIcon() {
  albumArtBox.innerHTML = '';
  var icon = document.createElement('i');
  icon.className = 'fa fa-music';
  icon.style.fontSize = '72px';
  icon.style.color = '#444';
  albumArtBox.appendChild(icon);
}

function updateAlbumArt(artUrl, fallbackUrl, artType) {
  var key = (artUrl || '') + '|' + (fallbackUrl || '') + '|' + (artType || '');
  if (key === currentArtKey) { return; }
  currentArtKey = key;

  artCardTitle.textContent = (artType === 'logo') ? 'Station Logo' : 'Album Art';

  if (!artUrl && !fallbackUrl) {
    showPlaceholderIcon();
    return;
  }

  var primary = artUrl || fallbackUrl;
  albumArtBox.innerHTML = '';
  var img = document.createElement('img');
  img.alt = artCardTitle.textContent;
  img.src = primary;
  img.onerror = function() {
    if (fallbackUrl && img.src !== fallbackUrl) {
      artCardTitle.textContent = 'Station Logo';
      img.src = fallbackUrl;
    } else {
      showPlaceholderIcon();
    }
  };
  albumArtBox.appendChild(img);
}

function refreshStatus() {
  clearTimeout(statusTimer);
  fetch('/api/status')
    .then(function(r) { return r.json(); })
    .then(function(d) {
      mpdStatusBox.textContent = d.display;
      var srcText = d.source || '—';
      trackSourceBox.textContent = 'Source: ' + srcText;
      trackSourceBox.title = srcText;
      volumeDisplayBox.innerHTML = '<i class="fa fa-volume-up"></i> Volume: ' + (d.volume || '—');
      if (d.is_playing && !hasPlayedSelection) {
        hasPlayedSelection = true;
        updateCarouselUI();
      }
      updateAlbumArt(d.art_url, d.fallback_url, d.art_type);
    })
    .catch(function() { mpdStatusBox.textContent = 'Could not reach the server.'; })
    .finally(function() { statusTimer = setTimeout(refreshStatus, 10000); });
}

function refreshStatusSoon() {
  clearTimeout(statusTimer);
  statusTimer = setTimeout(refreshStatus, 500);
}

updateCarouselUI();
if (playlistBox.options.length > 0) {
  playlistBox.selectedIndex = 0;
  loadPlaylistItems(playlistBox.value, true);
}
refreshStatus();
</script>

</body>
</html>
"""

SIMPLE_COMMANDS = {
    "prev": ["mpc", "prev"],
    "next": ["mpc", "next"],
    "toggle": ["mpc", "toggle"],
    "vol_up": ["mpc", "volume", "+10"],
    "vol_down": ["mpc", "volume", "-10"],
    "shutdown": ["sudo", "shutdown", "-h", "now"],
    "reboot": ["sudo", "reboot", "now"],
}


def run_mpc(args):
    """Run an mpc command and return its stdout as text."""
    result = subprocess.run(["mpc"] + args, check=True, capture_output=True, text=True)
    return result.stdout


def get_mpc_volume():
    """Extract current MPD volume (e.g. '75%' or 'n/a') from 'mpc volume' or 'mpc status'."""
    try:
        out = run_mpc(["volume"]).strip()
        m = re.search(r"volume:\s*(\d+%|n/a)", out, re.IGNORECASE)
        if m:
            return m.group(1)
    except Exception:
        pass
    try:
        out = run_mpc(["status"])
        m = re.search(r"volume:\s*(\d+%|n/a)", out, re.IGNORECASE)
        if m:
            return m.group(1)
    except Exception:
        pass
    return "—"


def get_current_source():
    """Return the %file% URI/path from MPD (which comes directly from the loaded .m3u entry)."""
    try:
        src = run_mpc(["current", "-f", "%file%"]).strip()
        return src
    except Exception:
        return ""


def get_playlists():
    """Returns the list of stored playlists from 'mpc lsplaylists'."""
    try:
        out = run_mpc(["lsplaylists"])
    except Exception as e:
        print(f"Error listing playlists: {e}")
        return []
    return [line.rstrip("\r") for line in out.splitlines() if line.strip()]


def clear_and_load(name):
    """Clears the current MPD queue and loads the named stored playlist."""
    global loaded_playlist
    if name not in get_playlists():
        raise ValueError(f"Unknown playlist: {name}")
    run_mpc(["clear"])
    run_mpc(["load", name])
    loaded_playlist = name


def clean_stream_title(raw_title):
    """Strip leading [Station Tag] prefixes like '[SomaFM] Artist - Title'."""
    return re.sub(r"^\[[^\]]+\]\s*", "", raw_title).strip()


def query_itunes_art(query):
    """Helper to query iTunes Search API for a single search string."""
    encoded = urllib.parse.quote(query)
    url = f"https://itunes.apple.com/search?term={encoded}&entity=song&limit=1"
    req = urllib.request.Request(url, headers={"User-Agent": "PhatBeastPlayer/1.0"})
    with urllib.request.urlopen(req, timeout=2.5) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    results = payload.get("results", [])
    if results and results[0].get("artworkUrl100"):
        return results[0]["artworkUrl100"].replace("100x100bb", "400x400bb")
    return ""


def fetch_album_art(artist, title):
    """Fetch album artwork URL via iTunes Search API with in-memory caching."""
    artist = artist.strip()
    title = clean_stream_title(title)
    if not artist and not title:
        return ""

    cache_key = f"{artist.lower()}|{title.lower()}"
    if cache_key in art_cache:
        return art_cache[cache_key]

    art_url = ""
    try:
        query = f"{artist} {title}".strip() if artist else title
        art_url = query_itunes_art(query)
        if not art_url and " - " in title:
            parts = [p.strip() for p in title.split(" - ", 1)]
            art_url = query_itunes_art(f"{parts[0]} {parts[1]}")
    except Exception:
        art_url = ""

    if art_url:
        art_cache[cache_key] = art_url
    return art_url


def query_radio_browser(name):
    """Query Radio-Browser API for a station favicon."""
    encoded = urllib.parse.quote(name)
    url = f"https://de1.api.radio-browser.info/json/stations/byname/{encoded}?limit=5&order=clickcount&reverse=true"
    req = urllib.request.Request(url, headers={"User-Agent": "PhatBeastPlayer/1.0"})
    with urllib.request.urlopen(req, timeout=2.5) as resp:
        stations = json.loads(resp.read().decode("utf-8"))
    for st in stations:
        favicon = (st.get("favicon") or "").strip()
        if favicon.startswith("http"):
            return favicon
    return ""


def fetch_station_logo(station_name):
    """Fetch station logo URL via Radio-Browser API when track art is unavailable."""
    clean_name = re.sub(r"\s*\([^)]*\)", "", station_name or "").strip()
    clean_name = re.sub(r"\bsoma\s*fm\b", "SomaFM", clean_name, flags=re.IGNORECASE)
    if not clean_name or len(clean_name) < 2:
        return ""

    cache_key = clean_name.lower()
    if cache_key in station_logo_cache:
        return station_logo_cache[cache_key]

    logo_url = ""
    try:
        logo_url = query_radio_browser(clean_name)
        if not logo_url:
            for sep in [" - ", " – ", " — ", ":"]:
                if sep in clean_name:
                    short_name = clean_name.split(sep, 1)[0].strip()
                    if len(short_name) >= 2:
                        logo_url = query_radio_browser(short_name)
                        if logo_url:
                            break
    except Exception:
        logo_url = ""

    if logo_url:
        station_logo_cache[cache_key] = logo_url
    return logo_url

def get_network_info():
  """Return the Pi's hostname and primary LAN IP address."""
  hostname = socket.gethostname()
  ip_address = "Unavailable"
  try:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
      s.connect(("8.8.8.8", 80))
      ip_address = s.getsockname()[0]
  except Exception:
    try:
      out = subprocess.check_output(["hostname", "-I"], text=True).strip()
      if out:
        ip_address = out.split()[0]
    except Exception:
      pass
  return hostname, ip_address

@app.route("/")
def index():
  hostname, ip_address = get_network_info()
  return render_template_string(
      HTML_PAGE,
      playlists=get_playlists(),
      hostname=hostname,
      ip_address=ip_address,
  )

@app.route("/api/playlist_items")
def playlist_items():
    name = request.args.get("name", "")
    try:
        if name not in get_playlists():
            return jsonify(ok=False, message="Unknown playlist.", items=[])
        out = run_mpc(["playlist", name])
        seen = set()
        items = []
        for idx, line in enumerate(out.splitlines(), start=1):
            label = line.rstrip("\r").strip()
            if label and label not in seen:
                seen.add(label)
                items.append({"pos": idx, "label": label})
        return jsonify(ok=True, items=items)
    except Exception as e:
        print(f"Error reading playlist {name}: {e}")
        return jsonify(ok=False, message="Could not read playlist items.", items=[])


@app.route("/api/status")
def mpd_status():
    """Returns track metadata, source URI from .m3u, and current MPD volume."""
    null_status = "mpc not playing - null status"
    volume = get_mpc_volume()
    try:
        raw_status = run_mpc(["status"]).strip()
    except Exception as e:
        print(f"Error reading mpc status: {e}")
        return jsonify(
            display=null_status,
            is_playing=False,
            art_url="",
            fallback_url="",
            art_type="none",
            source="",
            volume=volume
        )

    is_playing = ("[playing]" in raw_status or "[paused]" in raw_status)
    if not is_playing:
        return jsonify(
            display=null_status,
            is_playing=False,
            art_url="",
            fallback_url="",
            art_type="none",
            source="",
            volume=volume
        )

    artist = ""
    title = ""
    album = ""
    station = ""
    source = ""

    try:
        meta_line = run_mpc(["current", "-f", "%artist%|||%title%|||%album%|||%name%|||%file%"]).rstrip("\r\n")
        parts = meta_line.split("|||")
        if len(parts) == 5:
            artist, title, album, station, source = [p.strip() for p in parts]
    except Exception:
        source = get_current_source()

    status_lines = raw_status.splitlines()
    if status_lines and not ("[playing]" in status_lines[0] or "[paused]" in status_lines[0]):
        header_line = status_lines[0].strip()
        if ": " in header_line:
            st_part, tr_part = header_line.split(": ", 1)
            if not station:
                station = st_part.strip()
            if not title:
                title = tr_part.strip()
        elif not station:
            station = header_line

    if not station and last_selected_station:
        station = last_selected_station

    title = clean_stream_title(title)

    if not artist and " - " in title:
        split_parts = title.split(" - ", 1)
        artist = split_parts[0].strip()
        title = split_parts[1].strip()

    if artist or title:
        display = f"{artist} — {title}" if (artist and title) else (title or artist)
        if album:
            display += f" ({album})"
        elif station and station.lower() not in display.lower():
            display += f" | {station}"
    else:
        display = raw_status

    art_url = fetch_album_art(artist, title)
    fallback_url = fetch_station_logo(station) if station else ""
    art_type = "album" if art_url else ("logo" if fallback_url else "none")

    return jsonify(
        display=display,
        is_playing=True,
        art_url=art_url,
        fallback_url=fallback_url,
        art_type=art_type,
        source=source,
        volume=volume
    )


@app.route("/control/<action>", methods=["POST"])
def control(action):
    global loaded_playlist, last_selected_station
    wants_json = request.headers.get("X-Requested-With") == "fetch"
    data = request.get_json(silent=True) or {}
    ok = True
    message = ""
    volume = ""

    try:
        if action in SIMPLE_COMMANDS:
            subprocess.run(SIMPLE_COMMANDS[action], check=True)
            if action in ("vol_up", "vol_down"):
                volume = get_mpc_volume()

        elif action == "load":
            name = data.get("playlist", "")
            clear_and_load(name)
            message = f'Loaded playlist "{name}".'

        elif action == "play":
            name = data.get("playlist", "")
            position = int(data.get("position", 1))
            station_label = (data.get("station_label") or "").strip()
            if position < 1:
                raise ValueError("Invalid position")
            if name != loaded_playlist:
                clear_and_load(name)
            last_selected_station = station_label
            run_mpc(["play", str(position)])
            message = f'Playing "{station_label}"' if station_label else f'Playing item {position} of "{name}".'

        else:
            ok = False
            message = f"Unknown action: {action}"
    except Exception as e:
        print(f"Error executing command {action}: {e}")
        ok = False
        message = f"Error executing {action}."

    if wants_json:
        return jsonify(ok=ok, message=message, volume=volume)
    return redirect(url_for("index"))


@app.route('/control/shutdown', methods=['POST'])
def shutdown_pi():
    subprocess.Popen(['sudo', 'shutdown', '-h', 'now'])
    return "Shutting down Raspberry Pi..."


@app.route('/control/reboot', methods=['POST'])
def reboot_pi():
    subprocess.Popen(['sudo', 'reboot', 'now'])
    return "Rebooting Raspberry Pi..."


if __name__ == "__main__":
    print("Server started. Access via http://<YOUR_PI_IP>:5000")
    app.run(host="0.0.0.0", port=5000, threaded=True)
