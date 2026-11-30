#!/usr/bin/env python3
"""
The Great Indian Kapil Show (Season 5 / Season 2) — Automated Scraping Pipeline
---------------------------------------------------------------------------------
Scrapes MoviesDrive archives -> extracts HubCloud & GDFlix IDs for 1080p, 720p, 480p,
and automatically generates public/kapil_episodes.json.
"""

import os
import re
import json
import urllib.request
import subprocess
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(os.path.join(BASE_DIR, "public")):
    OUTPUT_FILE = os.path.join(BASE_DIR, "public", "kapil_episodes.json")
else:
    OUTPUT_FILE = os.path.join(BASE_DIR, "kapil_episodes.json")

ARCHIVES = {
    "1080p": "https://mdrive.lol/archive/21098/",
    "720p": "https://mdrive.lol/archive/21097/",
    "480p": "https://mdrive.lol/archive/21096/"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}

# Rich guest & episode metadata for Season 5 (2026)
KAPIL_EPISODE_METADATA = {
    1: {
        "title": "Hassi Ka Tyohaar - With Ajay Devgn",
        "description": "Superstar Ajay Devgn kicks off Season 5 with high-octane laughter, sharing hilarious behind-the-scenes stories and bantering with Kapil and the crazy crew.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/wnnclP37G1eyEG6ciVnV1Ub9mvI.jpg",
        "date": "26 Sep 2026",
        "duration": "1h 6m"
    },
    2: {
        "title": "Into the Vvan: Sidharth Malhotra & Tamannaah Bhatia",
        "description": "Sidharth Malhotra and Tamannaah Bhatia bring infectious energy, romantic gossip, and dance moves as Kapil and the gang test their wit.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/sJmw7lnVQKutGtNyaFi89ENhgR2.jpg",
        "date": "03 Oct 2026",
        "duration": "1h 6m"
    },
    3: {
        "title": "Beyond the Boundary - Ravi Shastri & Sunil Gavaskar",
        "description": "Cricket royalty Ravi Shastri and Sunil Gavaskar grace the stage with vintage dressing-room tales, unfiltered commentary banters, and boundary-hitting humor.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/fCFbAzzMBgJZnOkwwYywPMg0xH4.jpg",
        "date": "10 Oct 2026",
        "duration": "1h 5m"
    },
    4: {
        "title": "Royally Funny - Saif Ali Khan & Kareena Kapoor Khan",
        "description": "Bollywood royalty Saif Ali Khan and Kareena Kapoor Khan join Kapil for an unforgettable royal night of unfiltered confessions, charm, and top-tier comedy.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/rK0Z9hMxpi0YYXMOnnkxtlk56L7.jpg",
        "date": "17 Oct 2026",
        "duration": "1h 3m"
    },
    5: {
        "title": "Music Ke Dhurandhar - Satinder Sartaaj & Jasmine Sandlas",
        "description": "Punjabi music sensations Satinder Sartaaj and Jasmine Sandlas light up the stage with soulful melodies, energetic folk songs, and pure comedy mayhem.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/mhuJXPN7rYFGDWgT2Rz55APiNwP.jpg",
        "date": "24 Oct 2026",
        "duration": "1h 4m"
    },
    6: {
        "title": "Family Wali Diwali - Shahid Kapoor, Mira Kapoor & Ishaan Khatter",
        "description": "A star-studded festive celebration with Shahid Kapoor, Mira Rajput Kapoor, and Ishaan Khatter spilling sibling secrets, family quirks, and festive laughter.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/vxQ6PxFkudUYAW0rd9R9aR8HhDo.jpg",
        "date": "31 Oct 2026",
        "duration": "1h 10m"
    },
    7: {
        "title": "Yaaron Ki Mehfil - Pankaj Tripathi, Zakir Khan & Dr. Vikas Divyakirti",
        "description": "An intellectual and rib-tickling gathering featuring Pankaj Tripathi, Zakir Khan, and Dr. Vikas Divyakirti sharing philosophy, life lessons, and raw humor.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/3FAfKDdKQT2NU8a1ZbNWXNUaBBS.jpg",
        "date": "07 Nov 2026",
        "duration": "1h 4m"
    },
    8: {
        "title": "Prem Bhara Parivaar - Sooraj Barjatya, Ayushmann Khurrana & Sharvari",
        "description": "Sooraj Barjatya, Ayushmann Khurrana, and Sharvari celebrate timeless family cinema with heartwarming memories, musical trivia, and hilarious sketches.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/ymNqvbcAB65WLXOs8DM1YZ4sBh6.jpg",
        "date": "14 Nov 2026",
        "duration": "1h 7m"
    },
    9: {
        "title": "Sur Ki Rani, Rap Ka Badshah - Shreya Ghoshal & Badshah",
        "description": "Melody queen Shreya Ghoshal and hip-hop hitmaker Badshah join forces for an extraordinary musical showdown, impromptu singing, and hysterical games.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/jsQzyGoUpOTEueHhKGCVL752dQC.jpg",
        "date": "21 Nov 2026",
        "duration": "1h 11m"
    },
    10: {
        "title": "Acting Ke Powerhouse - Ashutosh Rana & Manoj Bajpayee",
        "description": "Acting legends Ashutosh Rana and Manoj Bajpayee join Kapil to share unforgettable theatre memories, intense dialogue showdowns, and boundless laughs.",
        "thumbnail": "https://image.tmdb.org/t/p/original/tTnNTHThvJGwwoCIyeDyIbn9ze9.jpg",
        "date": "28 Nov 2026",
        "duration": "1h 7m"
    }
}

def fetch_url(url, timeout=12):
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

def scrape_archive(archive_url):
    html = fetch_url(archive_url)
    episodes = {}
    parts = re.split(r"(\[?EP\s*0?\d+\]?|Episode\s*0?\d+)", html, flags=re.IGNORECASE)
    for i in range(1, len(parts), 2):
        ep_label = parts[i]
        ep_m = re.search(r"\d+", ep_label)
        if not ep_m:
            continue
        ep_num = int(ep_m.group(0))
        ep_content = parts[i+1] if i+1 < len(parts) else ""
        hub = re.search(r"hubcloud\.[^/]+/drive/([a-zA-Z0-9_-]+)", ep_content)
        gd = re.search(r"gdflix\.[^/]+/file/([a-zA-Z0-9_-]+)", ep_content)
        episodes[ep_num] = {
            "hubcloud": hub.group(1) if hub else None,
            "gdflix": gd.group(1) if gd else None
        }
    return episodes

def run_pipeline():
    print("==================================================")
    print("  The Great Indian Kapil Show — Pipeline Scraper")
    print(f"  Timestamp: {datetime.now().strftime('%Y-%m-%d %I:%M %p')}")
    print("==================================================")

    scraped_data = {}
    for q, arch_url in ARCHIVES.items():
        print(f"[*] Scraping {q} from {arch_url}...")
        try:
            ep_dict = scrape_archive(arch_url)
            print(f"    Found {len(ep_dict)} episodes for {q}")
            for ep_num, links in ep_dict.items():
                if ep_num not in scraped_data:
                    scraped_data[ep_num] = {}
                scraped_data[ep_num][q] = links
        except Exception as e:
            print(f"    [!] Error scraping {q}: {e}")

    if not scraped_data:
        print("[!] No episodes found. Exiting.")
        return False

    all_ep_nums = sorted(scraped_data.keys(), reverse=True)
    print(f"\n[*] Total episodes found: {[f'EP {n}' for n in all_ep_nums]}")

    episodes_list = []
    for ep_num in all_ep_nums:
        q_info = scraped_data[ep_num]
        q1080 = q_info.get("1080p", {})
        q720 = q_info.get("720p", {})
        q480 = q_info.get("480p", {})

        meta = KAPIL_EPISODE_METADATA.get(ep_num, {})
        title = meta.get("title") or f"The Great Indian Kapil Show Episode {ep_num}"
        desc = meta.get("description") or f"Watch Kapil Sharma and celebrity guests bring joy and laughter in Episode {ep_num}."
        thumb = meta.get("thumbnail") or "https://image.tmdb.org/t/p/original/tTnNTHThvJGwwoCIyeDyIbn9ze9.jpg"
        date_str = meta.get("date") or "2026"
        duration_str = meta.get("duration") or "1h 5m"

        ep_obj = {
            "id": f"kapil-s05-e{ep_num:02d}",
            "title": title,
            "season": 5,
            "episode": ep_num,
            "date": date_str,
            "duration": duration_str,
            "description": desc,
            "thumbnail": thumb,
            "qualities": {
                "1080p": {
                    "label": "1080p FHD",
                    "size": "1.31 GB",
                    "HubCloud-stream": q1080.get("hubcloud"),
                    "GDFlix-stream": q1080.get("gdflix")
                },
                "720p": {
                    "label": "720p HD",
                    "size": "580 MB",
                    "HubCloud-stream": q720.get("hubcloud"),
                    "GDFlix-stream": q720.get("gdflix")
                },
                "480p": {
                    "label": "480p SD",
                    "size": "240 MB",
                    "HubCloud-stream": q480.get("hubcloud"),
                    "GDFlix-stream": q480.get("gdflix")
                }
            },
            "HubCloud-stream": q1080.get("hubcloud") or q720.get("hubcloud") or q480.get("hubcloud"),
            "GDFlix-stream": q1080.get("gdflix") or q720.get("gdflix") or q480.get("gdflix")
        }
        episodes_list.append(ep_obj)

    show_data = {
        "show": {
            "id": "kapil",
            "title": "The Great Indian Kapil Show",
            "season": 5,
            "year": "2024-2026",
            "network": "Netflix",
            "genre": "Comedy, Talk Show",
            "host": "Kapil Sharma",
            "backdrop": "https://image.tmdb.org/t/p/original/w8L2oVjsSRZdZ1Wcszot9cKZMRO.jpg",
            "poster": "https://image.tmdb.org/t/p/original/tTnNTHThvJGwwoCIyeDyIbn9ze9.jpg"
        },
        "episodes": episodes_list,
        "last_scraped_cycle": datetime.now().strftime("%Y-%m-%d")
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(show_data, f, indent=2, ensure_ascii=False)

    print(f"\n[✓] Successfully generated {OUTPUT_FILE} with {len(episodes_list)} episodes!")
    return True

if __name__ == "__main__":
    run_pipeline()
