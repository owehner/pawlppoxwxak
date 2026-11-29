#!/usr/bin/env python3
"""
Koffee with Karan (Season 9 / Season 8) — Automated Scraping Pipeline
---------------------------------------------------------------------
Scrapes MoviesDrive archives -> extracts HubCloud & GDFlix IDs for 1080p, 720p, 480p,
and automatically generates public/koffee_episodes.json.
"""

import os
import re
import json
import urllib.request
import subprocess
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(os.path.join(BASE_DIR, "public")):
    OUTPUT_FILE = os.path.join(BASE_DIR, "public", "koffee_episodes.json")
else:
    OUTPUT_FILE = os.path.join(BASE_DIR, "koffee_episodes.json")

ARCHIVES = {
    "1080p": "https://mdrive.lol/archive/23029/",
    "720p": "https://mdrive.lol/archive/23028/",
    "480p": "https://mdrive.lol/archive/23590/"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}

# Rich guest & episode metadata
KOFFEE_EPISODE_METADATA = {
    1: {
        "title": "Power Couple: Deepika Padukone & Ranveer Singh",
        "description": "Deepika Padukone and Ranveer Singh kick off the season with sizzling revelations, royal wedding memories, proposals, and heartwarming candid confessions.",
        "thumbnail": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg",
        "date": "26 Oct 2023",
        "duration": "57m"
    },
    2: {
        "title": "The Deol Brothers: Sunny Deol & Bobby Deol",
        "description": "Sunny and Bobby Deol celebrate their historic career comebacks with Gadar 2 and Animal, sharing emotional family stories, 90s memories, and brotherly affection.",
        "thumbnail": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg",
        "date": "02 Nov 2023",
        "duration": "51m"
    },
    3: {
        "title": "Gen-Z Fire: Sara Ali Khan & Ananya Panday",
        "description": "Sara Ali Khan and Ananya Panday bring playful banter, hilarious relationship gossip, dating dilemmas, and witty rapid-fire comebacks on the couch.",
        "thumbnail": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg",
        "date": "09 Nov 2023",
        "duration": "53m"
    },
    4: {
        "title": "The Kapoor Sisters: Kareena Kapoor Khan & Alia Bhatt",
        "description": "Bollywood royalty unites! Sister-in-laws Kareena Kapoor Khan and Alia Bhatt grace the couch for an electric session of style, cinema, motherhood, and cheeky gossip.",
        "thumbnail": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg",
        "date": "16 Nov 2023",
        "duration": "55m"
    },
    5: {
        "title": "Student of the Year Reunion: Varun Dhawan & Sidharth Malhotra",
        "description": "Karan Johar reunites with his students! Varun Dhawan and Sidharth Malhotra discuss their decade-long journey, marriages, competitive bromance, and career goals.",
        "thumbnail": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg",
        "date": "23 Nov 2023",
        "duration": "52m"
    },
    6: {
        "title": "KKHH Nostalgia: Rani Mukerji & Kajol",
        "description": "The iconic Kuch Kuch Hota Hai queens Rani Mukerji and Kajol set the couch on fire with 25 years of friendship, industry anecdotes, and unfiltered opinions.",
        "thumbnail": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg",
        "date": "30 Nov 2023",
        "duration": "54m"
    },
    7: {
        "title": "Dashing & Dynamic: Vicky Kaushal & Kiara Advani",
        "description": "Vicky Kaushal and Kiara Advani bring high energy, Punjabi tadka, marriage secrets with Katrina and Sidharth, and an unforgettable rapid-fire showdown.",
        "thumbnail": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg",
        "date": "07 Dec 2023",
        "duration": "54m"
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
    print("  Koffee with Karan — Pipeline Scraper")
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

        meta = KOFFEE_EPISODE_METADATA.get(ep_num, {})
        title = meta.get("title") or f"Koffee with Karan Season 9 Episode {ep_num}"
        desc = meta.get("description") or f"Watch Karan Johar stir up secrets and laughter in Episode {ep_num}."
        thumb = meta.get("thumbnail") or "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg"
        date_str = meta.get("date") or "2023"
        duration_str = meta.get("duration") or "55m"

        ep_obj = {
            "id": f"koffee-s09-e{ep_num:02d}",
            "title": title,
            "season": 9,
            "episode": ep_num,
            "date": date_str,
            "duration": duration_str,
            "description": desc,
            "thumbnail": thumb,
            "qualities": {
                "1080p": {
                    "label": "1080p FHD",
                    "size": "1.2 GB",
                    "HubCloud-stream": q1080.get("hubcloud"),
                    "GDFlix-stream": q1080.get("gdflix")
                },
                "720p": {
                    "label": "720p HD",
                    "size": "550 MB",
                    "HubCloud-stream": q720.get("hubcloud"),
                    "GDFlix-stream": q720.get("gdflix")
                },
                "480p": {
                    "label": "480p SD",
                    "size": "220 MB",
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
            "id": "koffee",
            "title": "Koffee with Karan",
            "season": 9,
            "year": "2023-2026",
            "network": "JioHotstar",
            "genre": "Talk Show, Celebrity, Entertainment",
            "host": "Karan Johar",
            "backdrop": "https://image.tmdb.org/t/p/original/xyaDqO917xzA0iQwtdMPHC5oJVV.jpg"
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
