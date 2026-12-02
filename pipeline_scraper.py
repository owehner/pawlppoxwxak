#!/usr/bin/env python3
"""
Bigg Boss Season 20 — Automated Scraping Pipeline
-------------------------------------------------
Scrapes moviesdrive -> mdrive archives -> extracts HubCloud & GDFlix IDs
for 480p, 720p, 1080p, and automatically merges new episodes into public/episodes.json.

Usage:
  python3 pipeline_scraper.py              # Scrapes and updates public/episodes.json
  python3 pipeline_scraper.py --dry-run    # Preview changes without modifying file
"""

import sys
import os
import re
import json
import argparse
import urllib.request
import urllib.error
from datetime import datetime

# Default URLs & Config
MAIN_URL = "https://new1.moviesdrive.cyou/bigg-boss-season-20-2026/"
MOVIESDRIVE_CANDIDATE_DOMAINS = [
    "https://new1.moviesdrive.cyou",
    "https://new1.moviesdrive.beer",
    "https://new4.moviesdrive.christmas",
    "https://moviesdrive.com",
]

def resolve_moviesdrive_page():
    """
    Finds the active working MoviesDrive Bigg Boss 20 URL dynamically.
    Checks candidate domains and search.php API if the primary URL fails.
    Returns: (url, html)
    """
    primary = MAIN_URL
    try:
        html = fetch_url(primary, timeout=10)
        if "mdrive.lol/archive" in html or "archive" in html:
            return primary, html
    except Exception:
        pass

    # Try resolving via candidate domains using /search.php API
    import subprocess
    for base in MOVIESDRIVE_CANDIDATE_DOMAINS:
        try:
            search_api = f"{base}/search.php?q=bigg+boss+season+20&page=1"
            cmd = ["curl", "-s", "-L", "--max-time", "6", search_api]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
            if p.returncode == 0 and p.stdout:
                data = json.loads(p.stdout)
                for hit in data.get("hits", []):
                    doc = hit.get("document", {})
                    post_title = doc.get("post_title", "").lower()
                    permalink = doc.get("permalink", "")
                    if "season 20" in post_title or "season-20" in permalink:
                        resolved_url = f"{base}{permalink}" if permalink.startswith("/") else permalink
                        page_html = fetch_url(resolved_url, timeout=10)
                        if "archive" in page_html:
                            print(f"[*] Dynamically resolved MoviesDrive URL -> {resolved_url}")
                            return resolved_url, page_html
        except Exception:
            continue

    return primary, fetch_url(primary)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(os.path.join(BASE_DIR, "public", "episodes.json")):
    EPISODES_FILE = os.path.join(BASE_DIR, "public", "episodes.json")
else:
    EPISODES_FILE = os.path.join(BASE_DIR, "episodes.json")
STREAM_API_BASE = "https://steam-api.madmax.dpdns.org"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5"
}

def fetch_url(url, timeout=15):
    import subprocess
    cmd = ["curl", "-s", "-L", "--max-time", str(timeout), "-H", f"User-Agent: {HEADERS['User-Agent']}", url]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 2)
        if p.returncode == 0 and p.stdout:
            return p.stdout
    except Exception:
        pass
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def extract_quality_archives(main_html):
    """
    Finds the 480p, 720p, and 1080p mdrive archive URLs from the main page.
    """
    qualities = {}
    
    # Method 1: Find link text with quality and href containing mdrive
    link_patterns = [
        r"<a[^>]*href=[\x27\"](https?://mdrive\.[^\x27\"]+)[\x27\"][^>]*>([\s\S]*?)</a>",
        r"<a[^>]*>([\s\S]*?)</a>\s*<a[^>]*href=[\x27\"](https?://mdrive\.[^\x27\"]+)[\x27\"][^>]*>"
    ]
    
    for match in re.finditer(link_patterns[0], main_html, re.IGNORECASE):
        href = match.group(1)
        text = re.sub(r"<[^>]+>", "", match.group(2)).lower()
        if "480p" in text:
            qualities["480p"] = href
        elif "720p" in text:
            qualities["720p"] = href
        elif "1080p" in text:
            qualities["1080p"] = href
            
    # Method 2 fallback: search around h5/p headers if text was outside the <a> tag
    if len(qualities) < 3:
        sections = re.split(r"<hr[^>]*>|<h5[^>]*>", main_html)
        for sec in sections:
            href_m = re.search(r"href=[\x27\"](https?://mdrive\.[^\x27\"]+)[\x27\"]", sec)
            if href_m:
                href = href_m.group(1)
                sec_lower = sec.lower()
                if "480p" in sec_lower and "480p" not in qualities:
                    qualities["480p"] = href
                elif "720p" in sec_lower and "720p" not in qualities:
                    qualities["720p"] = href
                elif "1080p" in sec_lower and "1080p" not in qualities:
                    qualities["1080p"] = href
                    
    return qualities

def scrape_archive(archive_url):
    """
    Scrapes an mdrive archive page and returns episode mapping with HubCloud and GDFlix IDs.
    Returns: { 1: {'hubcloud': id, 'gdflix': id}, 2: {...} }
    """
    html = fetch_url(archive_url)
    episodes = {}
    
    # Split content by Episode headers (e.g., [EP01], Episode 2, EP 03, etc.)
    parts = re.split(r"(\[?EP\s*0?\d+\]?|Episode\s*0?\d+)", html, flags=re.IGNORECASE)
    
    for i in range(1, len(parts), 2):
        ep_label = parts[i]
        ep_num_match = re.search(r"\d+", ep_label)
        if not ep_num_match:
            continue
        ep_num = int(ep_num_match.group(0))
        
        ep_content = parts[i+1] if i+1 < len(parts) else ""
        
        # HubCloud extraction: https://hubcloud.cx/drive/ID or /drive/ID
        hub_m = re.search(r"href=[\x27\"]https?://hubcloud\.[^/]+/drive/([a-zA-Z0-9_-]+)[\x27\"]", ep_content)
        # GDFlix extraction: https://gdflix.dev/file/ID or /file/ID
        gd_m = re.search(r"href=[\x27\"]https?://gdflix\.[^/]+/file/([a-zA-Z0-9_-]+)[\x27\"]", ep_content)
        
        episodes[ep_num] = {
            "hubcloud": hub_m.group(1) if hub_m else None,
            "gdflix": gd_m.group(1) if gd_m else None
        }
        
    return episodes

DESIREMOVIES_URL = "https://1desiremovies.blog/bigg-boss-2026-season-20/"
DESIREMOVIES_CANDIDATE_DOMAINS = [
    "https://1desiremovies.blog",
    "https://desiremovies.world"
]

def scrape_desiremovies(url=DESIREMOVIES_URL, needed_episodes=None):
    """
    Scrapes DesireMovies (1desiremovies.blog) as the PRIMARY source.
    Extracts HubCloud and GDFlix IDs via gyanigurus.online.
    If needed_episodes is provided, resolves gyanigurus links for those episodes.
    Returns: { ep_num: { '1080p': {'hubcloud': id, 'gdflix': id}, '720p': {...}, '480p': {...} } }
    """
    print(f"\n[*] Checking primary source (DesireMovies): {url}")
    try:
        html = fetch_url(url, timeout=12)
    except Exception as e:
        print(f"    [!] Error fetching DesireMovies page: {e}")
        return {}

    ep_sections = re.split(r"(?:<p[^>]*>)?<span[^>]*>(?:<strong>)?\s*EP\s*(\d+)", html, flags=re.IGNORECASE)
    scraped_views = {}
    for i in range(1, len(ep_sections), 2):
        try:
            ep_num = int(ep_sections[i])
            content = ep_sections[i+1][:1200]
            links = re.findall(r"<a[^>]*href=[\x27\"]([^\x27\"]+)[\x27\"][^>]*>([\s\S]*?)</a>", content)
            q_map = {}
            for u, t in links:
                t_clean = re.sub(r"<[^>]+>", "", t).strip().lower()
                for q in ["1080p", "720p", "480p"]:
                    if q in t_clean and q not in q_map:
                        q_map[q] = u
            if q_map:
                scraped_views[ep_num] = q_map
        except Exception:
            continue

    print(f"    Found {len(scraped_views)} episodes on DesireMovies.")
    if not scraped_views:
        return {}

    newest_eps = sorted(scraped_views.keys(), reverse=True)
    if needed_episodes is None:
        target_eps = set(newest_eps[:5])
    else:
        target_eps = set(needed_episodes) & set(newest_eps)
        if not target_eps and newest_eps:
            target_eps = {newest_eps[0]}

    scraped_data = {}
    for ep_num in sorted(target_eps, reverse=True):
        scraped_data[ep_num] = {}
        for q, view_url in scraped_views[ep_num].items():
            try:
                view_html = fetch_url(view_url, timeout=8)
                hub = re.search(r"hubcloud\.[^/]+/drive/([a-zA-Z0-9_-]+)", view_html)
                gd = re.search(r"gdflix\.[^/]+/file/([a-zA-Z0-9_-]+)", view_html)
                scraped_data[ep_num][q] = {
                    "hubcloud": hub.group(1) if hub else None,
                    "gdflix": gd.group(1) if gd else None
                }
            except Exception as e:
                print(f"    [!] Error resolving DesireMovies Ep {ep_num} {q}: {e}")

    return scraped_data

MOVIES4U_URL = "https://new5.movies4u.clinic/bigg-boss-season-20-hindi-reality-show-web-dl/"

def scrape_movies4u(url=MOVIES4U_URL):
    """
    Scrapes Movies4u source for Bigg Boss Season 20 episodes.
    Returns: { ep_num: { '1080p': {'hubcloud': id, 'gdflix': id}, '720p': {...} } }
    """
    print(f"\n[*] Checking alternate source (Movies4u): {url}")
    try:
        html = fetch_url(url)
    except Exception as e:
        print(f"    [!] Error fetching Movies4u page: {e}")
        return {}

    # Extract quality links: e.g. 720p -> https://m4ulinks.site/number/66007
    qualities = {}
    matches = re.findall(r"(720p|1080p|480p)[\s\S]*?<a\s+[^>]*href=[\x27\x22](https://m4ulinks\.site/number/\d+)[\x27\x22]", html, flags=re.IGNORECASE)
    for q, link in matches:
        q_clean = q.lower()
        if q_clean not in qualities:
            qualities[q_clean] = link

    scraped = {}
    for q, arch_url in qualities.items():
        print(f"    Movies4u: Scraping {q} from {arch_url}...")
        try:
            arch_html = fetch_url(arch_url)
            blocks = re.split(r"<h5>\s*-:\s*Episodes?:\s*(\d+)\s*:-?\s*</h5>", arch_html, flags=re.IGNORECASE)
            for i in range(1, len(blocks), 2):
                ep_num = int(blocks[i])
                block = blocks[i+1]
                hub = re.search(r"hubcloud\.[^/]+/drive/([a-zA-Z0-9_-]+)", block)
                gd = re.search(r"gdflix\.[^/]+/file/([a-zA-Z0-9_-]+)", block)
                if ep_num not in scraped:
                    scraped[ep_num] = {}
                scraped[ep_num][q] = {
                    "hubcloud": hub.group(1) if hub else None,
                    "gdflix": gd.group(1) if gd else None
                }
        except Exception as e:
            print(f"    [!] Error scraping Movies4u {q}: {e}")

    return scraped

def get_stream_file_size(provider_type, file_id):
    """
    Optionally queries edge worker / stream-api to get precise file size (e.g. 1.76 GB)
    """
    if not file_id:
        return ""
    try:
        import subprocess
        for base in ["https://bb.kalyug.dpdns.org/api/scrape", f"{STREAM_API_BASE}/"]:
            cmd = ["curl", "-s", "--max-time", "4", f"{base}?type={provider_type}&id={file_id}"]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if p.returncode == 0 and p.stdout:
                data = json.loads(p.stdout)
                if data.get("success") and data.get("file"):
                    sz = data["file"].get("size", "")
                    if sz:
                        return sz
    except Exception:
        pass
    return ""

HOTSTAR_SHOW_URL = "https://www.hotstar.com/in/shows/bigg-boss/1971002586"
HOTSTAR_BFF_DESC_API = "https://www.hotstar.com/api/internal/bff/v2/pages/2902/spaces/10730/widgets/79631/widgets/168/items?content_id=1971002586&page_enum=detail&season_content_id=1271669715&season_id=1271669715&token=%7B%22pageNo%22%3A1%2C%22pageSize%22%3A25%2C%22sortOrder%22%3A%22desc%22%7D&wti_name=EpisodeNavigation"
HOTSTAR_BFF_API = "https://www.hotstar.com/api/internal/bff/v2/pages/2902/spaces/10730/widgets/79631/widgets/168?content_id=1971002586&page_enum=detail&season_content_id=1271669715&season_id=1271669715&wti_name=EpisodeNavigation"
HOTSTAR_GUEST_TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ7XCJoSWRcIjpcImFmOTVlYzJhOWRhMDQ5OWQ4NDhjYThmOTAxZmUzM2EwXCIsXCJwSWRcIjpcImMzNmI1OTgzNTU5MTQyYTM4MmEwY2JjNjY2OWIxZDM3XCIsXCJkd0hpZFwiOlwiNzVmZThlMmE0OWFhODk2ODJjOGYzYTg3YWU5NmMyNzEzM2ExNDIyNTc1YjZiNzVjM2NiOWFjNWU2MWE1MTBjY1wiLFwiZHdQaWRcIjpcIjgzMDI1NjQ4OTFjY2UxMDc3NmU4NmU0ZjE3YWY5N2M3ODJjMGE4MjQ1MjU0MWJjYWQyOGZmODI3ZTc5ZDg4NWJcIixcIm9sZEhpZFwiOlwiYWY5NWVjMmE5ZGEwNDk5ZDg0OGNhOGY5MDFmZTMzYTBcIixcIm9sZFBpZFwiOlwiYzM2YjU5ODM1NTkxNDJhMzgyYTBjYmM2NjY5YjFkMzdcIixcImlzUGlpVXNlck1pZ3JhdGVkXCI6ZmFsc2UsXCJuYW1lXCI6XCJZb3VcIixcImlwXCI6XCIyNDAxOjQ5MDA6OGY4MDo0OWVlOmRjZTI6NTU5ZTpkMzRjOmNiNWNcIixcImNvdW50cnlDb2RlXCI6XCJpblwiLFwiY3VzdG9tZXJUeXBlXCI6XCJudVwiLFwidHlwZVwiOlwiZ3Vlc3RcIixcImlzRW1haWxWZXJpZmllZFwiOmZhbHNlLFwiaXNQaG9uZVZlcmlmaWVkXCI6ZmFsc2UsXCJkZXZpY2VJZFwiOlwiM2EwNjFlLTExMGMzYy0xNWQ5YWUtMWE2MDBhXCIsXCJwcm9maWxlXCI6XCJBRFVMVFwiLFwidmVyc2lvblwiOlwidjJcIixcInN1YnNjcmlwdGlvbnNcIjp7XCJpblwiOnt9fSxcImlzc3VlZEF0XCI6MTc4ODg5MjA2MzUwNixcImRwaWRcIjpcImMzNmI1OTgzNTU5MTQyYTM4MmEwY2JjNjY2OWIxZDM3XCIsXCJzdFwiOjEsXCJkYXRhXCI6XCJDZ3dJQUNJSWtBR0Z6cHFTaURRS0JBZ0FRZ0FLQkFnQU9nQT1cIn0iLCJpc3MiOiJVTSIsImV4cCI6MTc4ODk3ODQ2MywianRpIjoiZjAyOTM3Yzg5NzNmNDRlNTlkMjNhMTJmYjI3MDAxZGYiLCJpYXQiOjE3ODg4OTIwNjMsImFwcElkIjoiIiwidGVuYW50IjoiIiwidmVyc2lvbiI6IjFfMCIsImF1ZCI6InVtX2FjY2VzcyJ9.2ZtsgMvkHFtBejWloGsCAZIfAZy_yqi5XMWDbKO2fXc"

HOTSTAR_WORKER_APIS = [
    "https://bb.kalyug.dpdns.org/api/hotstar",
    "https://bigg-boss-s20.pages.dev/api/hotstar"
]

def fetch_hotstar_metadata():
    """
    Fetches official episode metadata (titles, descriptions, HD thumbnails) from JioHotstar.
    Primary: Queries the Cloudflare Edge Worker API (bypasses all CI/CD geo-blocking).
    Secondary: Direct JioHotstar official BFF API via curl.
    Tertiary: Hotstar SSR Next.js crawler via curl.
    """
    import subprocess
    episodes = {}
    global HOTSTAR_GUEST_TOKEN

    # Method 1: Cloudflare Edge Worker API Gateway (with ?refresh=1 to bypass stale edge cache)
    for api_url in HOTSTAR_WORKER_APIS:
        try:
            refresh_url = f"{api_url}?refresh=1&_cb={int(datetime.now().timestamp())}"
            cmd = ["curl", "-s", "--max-time", "12", refresh_url]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if p.returncode == 0 and p.stdout:
                data = json.loads(p.stdout)
                if data.get("success") and data.get("episodes"):
                    for k, v in data["episodes"].items():
                        try:
                            episodes[int(k)] = v
                        except (ValueError, TypeError):
                            pass
                    if episodes:
                        print(f"[*] Retrieved {len(episodes)} episodes metadata from Cloudflare Edge Worker ({api_url})")
                        break
        except Exception as e:
            print(f"[*] Worker API {api_url} note: {e}")

    # Method 2: Direct Hotstar Official BFF API (Descending latest first, then fallback)
    try:
        current_bff_url = HOTSTAR_BFF_DESC_API
        pages_fetched = 0
        new_found = False
        while current_bff_url and pages_fetched < 3:
            pages_fetched += 1
            cmd = [
                "curl", "-s", "--compressed",
                "-H", f"x-hs-usertoken: {HOTSTAR_GUEST_TOKEN}",
                "-H", "x-hs-device-id: 3a061e-110c3c-15d9ae-1a600a",
                "-H", "x-hs-platform: web",
                "-H", "x-country-code: in",
                "-H", "accept-language: eng",
                "-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                current_bff_url
            ]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if p.returncode != 0 or not p.stdout:
                break
            try:
                data = json.loads(p.stdout)
            except Exception:
                break

            widget_data = data.get("success", {}).get("widget_wrapper", {}).get("widget", {}).get("data", {})
            items = widget_data.get("items", [])
            for it in items:
                d = it.get("playable_content", {}).get("data", {})
                ep_num = None
                air_date = ""
                duration = ""
                for tag in d.get("tags", []):
                    val = tag.get("value", "")
                    m_ep = re.search(r"E(\d+)", val)
                    if m_ep:
                        ep_num = int(m_ep.group(1))
                    elif any(month in val for month in ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]):
                        air_date = val
                    elif re.search(r"^\d+\s*[hm]", val):
                        duration = val

                if ep_num is not None and (ep_num not in episodes or not episodes[ep_num].get("title")):
                    poster_src = d.get("poster", {}).get("src", "")
                    img_url = f"https://img10.hotstar.com/image/upload/f_auto,w_720,q_75/{poster_src}" if poster_src else ""
                    episodes[ep_num] = {
                        "title": d.get("title", ""),
                        "description": d.get("description", ""),
                        "thumbnail": img_url,
                        "date": air_date,
                        "duration": duration,
                        "hotstar_id": d.get("content_id", "")
                    }
                    new_found = True
                    print(f"[*] Found Hotstar metadata directly: Ep {ep_num} -> {d.get('title')}")

            next_tray = widget_data.get("next_tray_url")
            if next_tray:
                current_bff_url = f"https://www.hotstar.com/api/internal/bff{next_tray}" if next_tray.startswith("/") else next_tray
            else:
                current_bff_url = None

        if new_found:
            try:
                sync_payload = json.dumps({"episodes": {str(k): v for k, v in episodes.items()}})
                subprocess.run(["curl", "-s", "-X", "POST", "-H", "Content-Type: application/json", "-d", sync_payload, "https://bb.kalyug.dpdns.org/api/hotstar"], timeout=5)
            except Exception:
                pass
    except Exception as e:
        print(f"[*] Hotstar BFF API error: {e}")

    # Method 3: Googlebot Next.js SSR Fallback via curl
    try:
        cmd_ssr = [
            "curl", "-s", "--compressed",
            "-H", "User-Agent: Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
            HOTSTAR_SHOW_URL
        ]
        p_ssr = subprocess.run(cmd_ssr, capture_output=True, text=True, timeout=15)
        if p_ssr.returncode == 0 and p_ssr.stdout:
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', p_ssr.stdout)
            if m:
                def extract_playables(obj):
                    if not obj or not isinstance(obj, (dict, list)):
                        return
                    if isinstance(obj, dict):
                        if "playable_content" in obj and "data" in obj["playable_content"]:
                            d = obj["playable_content"]["data"]
                            ep_num = None
                            air_date = ""
                            duration = ""
                            for tag in d.get("tags", []):
                                val = tag.get("value", "")
                                m_ep = re.search(r"E(\d+)", val)
                                if m_ep:
                                    ep_num = int(m_ep.group(1))
                                elif any(month in val for month in ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]):
                                    air_date = val
                                elif "m" in val or "h" in val:
                                    duration = val

                            if ep_num is not None and (ep_num not in episodes or not episodes[ep_num].get("title")):
                                poster_src = d.get("poster", {}).get("src", "")
                                img_url = f"https://img10.hotstar.com/image/upload/f_auto,w_720,q_75/{poster_src}" if poster_src else ""
                                episodes[ep_num] = {
                                    "title": d.get("title", ""),
                                    "description": d.get("description", ""),
                                    "thumbnail": img_url,
                                    "date": air_date,
                                    "duration": duration,
                                    "hotstar_id": d.get("content_id", "")
                                }
                                print(f"[*] Found SSR Hotstar metadata: Ep {ep_num} -> {d.get('title')}")
                        for v in obj.values():
                            extract_playables(v)
                    elif isinstance(obj, list):
                        for it in obj:
                            extract_playables(it)

                try:
                    next_json = json.loads(m.group(1))
                    extract_playables(next_json)
                except Exception:
                    pass
    except Exception as e:
        print(f"[*] Hotstar SSR Fallback error: {e}")

    if episodes:
        print(f"[*] Successfully retrieved {len(episodes)} episodes metadata from Hotstar!")
        return episodes

    return episodes

def load_existing_episodes():
    if os.path.exists(EPISODES_FILE):
        with open(EPISODES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "show": {
            "title": "Bigg Boss",
            "season": 20,
            "year": "2026",
            "network": "JioHotstar",
            "genre": "Reality, Drama, Game Show",
            "host": "Salman Khan",
            "backdrop": "https://m.media-amazon.com/images/M/MV5BOGJmMzdiNTktNzJmYi00MjMxLTk0YjItNmZkMWVkYmNjNzE1XkEyXkFqcGc@._V1_QL75_UX1000_CR0,52,1000,563_.jpg"
        },
        "episodes": []
    }

def run_pipeline(dry_run=False, check_sizes=True, force=False):
    from datetime import datetime, timezone, timedelta
    IST = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(IST)
    
    # Night cycle date: before 6:00 AM IST belongs to previous calendar day's show night
    cycle_date = (now_ist - timedelta(days=1)).strftime('%Y-%m-%d') if now_ist.hour < 6 else now_ist.strftime('%Y-%m-%d')
    
    existing_data = load_existing_episodes()
    last_cycle = existing_data.get("last_scraped_cycle")
    
    print("==================================================")
    print("  Bigg Boss Season 20 — Pipeline Scraper")
    print(f"  Current Time (IST): {now_ist.strftime('%Y-%m-%d %I:%M %p')}")
    print(f"  Active Night Cycle: {cycle_date}")
    print("==================================================")
    


    existing_eps_map = {ep.get("episode"): ep for ep in existing_data.get("episodes", []) if "episode" in ep}
    missing_or_incomplete = []
    for ep_n in range(1, 100):
        if ep_n not in existing_eps_map:
            missing_or_incomplete.append(ep_n)
        else:
            q_dict = existing_eps_map[ep_n].get("qualities", {})
            if not q_dict.get("1080p", {}).get("HubCloud-stream") or not q_dict.get("720p", {}).get("HubCloud-stream"):
                missing_or_incomplete.append(ep_n)

    print(f"[*] Step 1: Fetching episodes from primary source (DesireMovies)...")
    scraped_data = {}  # { ep_num: { "1080p": {...}, "720p": {...}, "480p": {...} } }

    try:
        desire_data = scrape_desiremovies(needed_episodes=missing_or_incomplete)
        for ep_num, q_dict in desire_data.items():
            if ep_num not in scraped_data:
                scraped_data[ep_num] = {}
            for q, links in q_dict.items():
                if links.get("hubcloud") or links.get("gdflix"):
                    scraped_data[ep_num][q] = links
    except Exception as e:
        print(f"[!] DesireMovies primary source note: {e}")

    print(f"[*] Step 1.5: Checking secondary source (MoviesDrive)...")
    try:
        active_url, main_html = resolve_moviesdrive_page()
        print(f"    Source URL: {active_url}")
        archives = extract_quality_archives(main_html)
        print(f"[*] Found {len(archives)} quality archive URLs on MoviesDrive:")
        for q in ["1080p", "720p", "480p"]:
            if q in archives:
                print(f"    - {q}: {archives[q]}")
                
        for q, arch_url in archives.items():
            print(f"    MoviesDrive: Scraping {q} from {arch_url}...")
            try:
                ep_dict = scrape_archive(arch_url)
                for ep_num, links in ep_dict.items():
                    if ep_num not in scraped_data:
                        scraped_data[ep_num] = {}
                    if q not in scraped_data[ep_num] or not scraped_data[ep_num][q].get("hubcloud"):
                        scraped_data[ep_num][q] = links
            except Exception as e:
                print(f"    [!] Error scraping MoviesDrive {q}: {e}")
    except Exception as e:
        print(f"[!] MoviesDrive source note: {e}")

    # Step 1.6: Also scrape Movies4u (fallback)
    try:
        m4u_data = scrape_movies4u()
        for ep_num, q_dict in m4u_data.items():
            if ep_num not in scraped_data:
                scraped_data[ep_num] = {}
            for q, links in q_dict.items():
                if q not in scraped_data[ep_num] or not scraped_data[ep_num][q].get("hubcloud"):
                    scraped_data[ep_num][q] = links
    except Exception as e:
        print(f"[!] Movies4u source note: {e}")

    if not scraped_data:
        print("[!] No episodes found from any source. Exiting.")
        return False

    all_ep_nums = sorted(scraped_data.keys(), reverse=True)
    print(f"\n[*] Total combined episodes found: {[f'EP {n}' for n in all_ep_nums]}")
    
    print("\n[*] Step 2.5: Fetching official JioHotstar metadata...")
    hotstar_meta = fetch_hotstar_metadata()
    
    # Load existing episodes
    existing_data = load_existing_episodes()
    existing_eps = existing_data.get("episodes", [])
    existing_by_num = {ep.get("episode"): ep for ep in existing_eps if "episode" in ep}
    
    updated_eps = []
    changes_count = 0
    
    print("\n[*] Step 3: Merging with episodes.json...")
    for ep_num in all_ep_nums:
        ep_qualities_scraped = scraped_data[ep_num]
        
        # Determine 1080p, 720p, 480p info
        q1080 = ep_qualities_scraped.get("1080p", {})
        q720 = ep_qualities_scraped.get("720p", {})
        q480 = ep_qualities_scraped.get("480p", {})
        
        existing_ep = existing_by_num.get(ep_num)
        hs_info = hotstar_meta.get(ep_num, {})
        
        if existing_ep:
            # Update existing episode's qualities if changed
            ep_obj = existing_ep.copy()
            if "qualities" not in ep_obj:
                ep_obj["qualities"] = {}

            # Enrich existing episode if it has generic title or fallback backdrop
            if hs_info:
                current_title = ep_obj.get("title", "")
                was_fallback = current_title.startswith("Bigg Boss Season 20 Episode") or not current_title
                if was_fallback:
                    ep_obj["title"] = hs_info["title"]
                    changes_count += 1
                    print(f"    [HOTSTAR] Enriched Episode {ep_num} title -> {hs_info['title']}")
                if not ep_obj.get("description") or "Catch all the uncut drama" in ep_obj.get("description", ""):
                    ep_obj["description"] = hs_info["description"]
                    changes_count += 1
                current_thumb = ep_obj.get("thumbnail", "")
                if not current_thumb or "astro.com.my" in current_thumb or "m.media-amazon.com" in current_thumb or "backdrop" in current_thumb or "hotstar.com" not in current_thumb:
                    if hs_info.get("thumbnail") and current_thumb != hs_info["thumbnail"]:
                        ep_obj["thumbnail"] = hs_info["thumbnail"]
                        changes_count += 1
                        print(f"    [HOTSTAR] Enriched Episode {ep_num} thumbnail -> {hs_info['thumbnail']}")
                if hs_info.get("date") and (not ep_obj.get("date") or ep_obj.get("date") == datetime.now().strftime("%d %b %Y") or was_fallback):
                    if ep_obj.get("date") != hs_info["date"]:
                        ep_obj["date"] = hs_info["date"]
                        changes_count += 1
                if hs_info.get("duration") and (not ep_obj.get("duration") or ep_obj.get("duration") == "1h 30m" or was_fallback):
                    if ep_obj.get("duration") != hs_info["duration"]:
                        ep_obj["duration"] = hs_info["duration"]
                        changes_count += 1
                if hs_info.get("hotstar_id"):
                    if ep_obj.get("hotstar_id") != hs_info["hotstar_id"]:
                        ep_obj["hotstar_id"] = hs_info["hotstar_id"]
                        changes_count += 1
                
            for q_name, q_links, default_label in [
                ("1080p", q1080, "1080p FHD"),
                ("720p", q720, "720p HD"),
                ("480p", q480, "480p SD")
            ]:
                if q_links.get("hubcloud") or q_links.get("gdflix"):
                    current_q = ep_obj["qualities"].get(q_name, {})
                    old_hub = current_q.get("HubCloud-stream")
                    old_gd = current_q.get("GDFlix-stream")
                    new_hub = q_links.get("hubcloud") or old_hub
                    new_gd = q_links.get("gdflix") or old_gd
                    
                    if old_hub != new_hub or old_gd != new_gd:
                        changes_count += 1
                        print(f"    [UPDATE] Episode {ep_num} {q_name} IDs updated")
                        
                    size_val = current_q.get("size", "")
                    ep_obj["qualities"][q_name] = {
                        "label": current_q.get("label", default_label),
                        "size": size_val,
                        "HubCloud-stream": new_hub,
                        "GDFlix-stream": new_gd
                    }
                    
            # Set default top-level stream to 1080p (fallback 720p -> 480p)
            best_q = ep_obj["qualities"].get("1080p") or ep_obj["qualities"].get("720p") or ep_obj["qualities"].get("480p")
            if best_q:
                ep_obj["HubCloud-stream"] = best_q.get("HubCloud-stream")
                ep_obj["GDFlix-stream"] = best_q.get("GDFlix-stream")
                
            updated_eps.append(ep_obj)
        else:
            # Brand new episode found!
            print(f"    [NEW] Found new Episode {ep_num}!")
            changes_count += 1
            
            # Use official Hotstar metadata if available
            ep_title = hs_info.get("title") or f"Bigg Boss Season 20 Episode {ep_num}"
            ep_desc = hs_info.get("description") or f"Catch all the uncut drama, nominations, and weekend action of Bigg Boss Season 20 Episode {ep_num}."
            ep_thumb = hs_info.get("thumbnail") or existing_data.get("show", {}).get("backdrop", "")
            ep_date = hs_info.get("date") or datetime.now().strftime("%d %b %Y")
            ep_dur = hs_info.get("duration") or "1h 30m"
            
            if hs_info:
                print(f"    [HOTSTAR] Attached official title: {ep_title}")
            
            # Fetch sizes
            size_1080 = (get_stream_file_size("hubcloud", q1080.get("hubcloud")) if check_sizes else "") or "909 MB"
            size_720 = (get_stream_file_size("hubcloud", q720.get("hubcloud")) if check_sizes else "") or "398 MB"
            size_480 = (get_stream_file_size("hubcloud", q480.get("hubcloud")) if check_sizes else "") or "186 MB"
            
            new_ep = {
                "id": f"bb-s20-e{ep_num:02d}",
                "title": ep_title,
                "season": 20,
                "episode": ep_num,
                "date": ep_date,
                "duration": ep_dur,
                "description": ep_desc,
                "thumbnail": ep_thumb,
                "qualities": {
                    "1080p": {
                        "label": "1080p FHD",
                        "size": size_1080,
                        "HubCloud-stream": q1080.get("hubcloud"),
                        "GDFlix-stream": q1080.get("gdflix")
                    },
                    "720p": {
                        "label": "720p HD",
                        "size": size_720,
                        "HubCloud-stream": q720.get("hubcloud"),
                        "GDFlix-stream": q720.get("gdflix")
                    },
                    "480p": {
                        "label": "480p SD",
                        "size": size_480,
                        "HubCloud-stream": q480.get("hubcloud"),
                        "GDFlix-stream": q480.get("gdflix")
                    }
                },
                "HubCloud-stream": q1080.get("hubcloud") or q720.get("hubcloud") or q480.get("hubcloud"),
                "GDFlix-stream": q1080.get("gdflix") or q720.get("gdflix") or q480.get("gdflix"),
                "hotstar_id": hs_info.get("hotstar_id", "")
            }
            updated_eps.append(new_ep)
            
    # Preserve any older episodes that might not be on the first page
    for ep in existing_eps:
        if ep.get("episode") not in [e.get("episode") for e in updated_eps]:
            updated_eps.append(ep)
            
    # Sort episodes descending (latest first)
    updated_eps.sort(key=lambda x: x.get("episode", 0), reverse=True)
    existing_data["episodes"] = updated_eps
    
    if dry_run:
        print("\n" + "=" * 50)
        print("  [!] DRY RUN PREVIEW (No changes written to disk)")
        print("=" * 50)
        print(f"[*] Total episodes in result: {len(updated_eps)}\n")
        for ep in updated_eps:
            q_info = []
            for qk in ["1080p", "720p", "480p"]:
                q_data = ep.get("qualities", {}).get(qk, {})
                hub = q_data.get("HubCloud-stream") or "N/A"
                gd = q_data.get("GDFlix-stream") or "N/A"
                sz = q_data.get("size") or "--"
                q_info.append(f"{qk} ({sz}): Hub={hub}, GD={gd}")
            print(f"▶ Episode {ep.get('episode')}: {ep.get('title')}")
            print(f"  ID: {ep.get('id')} | Date: {ep.get('date')} | Duration: {ep.get('duration')}")
            for qi in q_info:
                print(f"    • {qi}")
            print()

        print("--- FULL JSON OUTPUT ---")
        print(json.dumps(existing_data, indent=2, ensure_ascii=False))
        return True
        
    if changes_count > 0 or not os.path.exists(EPISODES_FILE):
        has_fallback_eps = any(
            ep.get("title", "").startswith("Bigg Boss Season 20 Episode") or
            "m.media-amazon.com" in ep.get("thumbnail", "") or
            "astro.com.my" in ep.get("thumbnail", "")
            for ep in updated_eps
        )
        if not has_fallback_eps:
            existing_data["last_scraped_cycle"] = cycle_date
            print(f"[✓] Marked night cycle {cycle_date} as fully completed!")
        else:
            # Clear or do not mark cycle complete so subsequent runs will auto-enrich
            existing_data.pop("last_scraped_cycle", None)
            print(f"[*] Notice: Some episodes still have fallback metadata. Night cycle will stay active for auto-enrichment on next run.")
            
        with open(EPISODES_FILE, "w", encoding="utf-8") as f:
            json.dump(existing_data, f, indent=2, ensure_ascii=False)
        print(f"\n[✓] Successfully updated {EPISODES_FILE} with {len(updated_eps)} episodes ({changes_count} changes)!")
    else:
        print(f"\n[✓] No new episodes or ID changes found. {EPISODES_FILE} is already up to date.")
        
    return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bigg Boss Season 20 Scraper Pipeline")
    parser.add_argument("--dry-run", action="store_true", help="Preview output without writing to episodes.json")
    parser.add_argument("--no-sizes", action="store_true", help="Skip stream-api file size checks for faster scraping")
    parser.add_argument("--force", action="store_true", help="Force scraping even if outside window or already scraped tonight")
    args = parser.parse_args()
    
    success = run_pipeline(dry_run=args.dry_run, check_sizes=not args.no_sizes, force=args.force)
    sys.exit(0 if success else 1)
