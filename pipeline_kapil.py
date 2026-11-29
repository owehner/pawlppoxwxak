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

# Rich guest & episode metadata
KAPIL_EPISODE_METADATA = {
    1: {
        "title": "Jigra Team: Alia Bhatt, Vedang Raina & Karan Johar",
        "description": "Alia Bhatt and Vedang Raina bring the house down with Karan Johar as they share hilarious behind-the-scenes secrets, sisterly banter, and laugh-out-loud moments.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "21 Sep 2024",
        "duration": "1h 5m"
    },
    2: {
        "title": "Devara Magic: Jr. NTR, Janhvi Kapoor & Saif Ali Khan",
        "description": "High-octane entertainment as pan-India superstar Jr. NTR joins Janhvi Kapoor and Saif Ali Khan for an evening of dance, fun roasts, and unmissable comedy.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "28 Sep 2024",
        "duration": "1h 2m"
    },
    3: {
        "title": "T20 World Champions: Rohit Sharma, Surya, Axar, Arshdeep & Dube",
        "description": "The heroes of Indian cricket take the stage! Rohit Sharma leads the World Cup squad in sharing dressing room secrets, celebration stories, and cricket masti.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "05 Oct 2024",
        "duration": "1h 14m"
    },
    4: {
        "title": "Bebo's Unfiltered Glamour: Kareena Kapoor Khan",
        "description": "The queen of Bollywood, Kareena Kapoor Khan, graces the show with witty comebacks, iconic dialogues, and playful revelations with Kapil and the crew.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "12 Oct 2024",
        "duration": "58m"
    },
    5: {
        "title": "Fabulous Lives vs Bollywood Wives Special",
        "description": "Karva Chauth glamour! The Bollywood Wives and Delhi Queens (Maheep, Neelam, Bhavana, Seema, Kalyani, Riddhima) create endless laughter and drama.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "19 Oct 2024",
        "duration": "1h 8m"
    },
    6: {
        "title": "Do Patti Stars: Kriti Sanon, Kajol & Shaheer Sheikh",
        "description": "Kajol's contagious laughter pairs with Kriti Sanon's charm and Shaheer Sheikh's antics for an unforgettable mystery-filled comedy night.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "26 Oct 2024",
        "duration": "1h 6m"
    },
    7: {
        "title": "Bhool Bhulaiyaa 3 Extravaganza: Kartik Aaryan, Vidya Balan & Tripti Dimri",
        "description": "Rooh Baba meets OG Manjulika! Kartik Aaryan, Vidya Balan, Tripti Dimri, Rajpal Yadav, and director Anees Bazmee light up the stage with spooky fun.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "02 Nov 2024",
        "duration": "1h 12m"
    },
    8: {
        "title": "Musical Melody Night: Shreya Ghoshal & Badshah",
        "description": "An electric fusion of soulful melodies and rap hits as singing sensation Shreya Ghoshal teams up with hip-hop superstar Badshah on Kapil's stage.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "09 Nov 2024",
        "duration": "1h 4m"
    },
    9: {
        "title": "Cricket Legends: Sunil Gavaskar & Ravi Shastri",
        "description": "Two iconic voices and legends of Indian cricket, Sunil Gavaskar and Ravi Shastri, trade vintage tales, hilarious commentary anecdotes, and cricket wisdom.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "16 Nov 2024",
        "duration": "1h 5m"
    },
    10: {
        "title": "Folk & Sufi Vibes: Satinder Sartaaj & Jasmine Sandlas",
        "description": "Punjabi music royalty Satinder Sartaaj and Jasmine Sandlas ignite the stage with soulful Sufi poetry, electrifying folk rhythms, and non-stop laughter.",
        "thumbnail": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg",
        "date": "23 Nov 2024",
        "duration": "1h 10m"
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
        thumb = meta.get("thumbnail") or "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg"
        date_str = meta.get("date") or "2024"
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
            "backdrop": "https://cdn.kinocheck.com/i/w=1200/rdq9l3i1fv.jpg"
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
