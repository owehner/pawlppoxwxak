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
from pipeline_panchayat import resolve_gdflix_streams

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

# Rich guest & episode metadata for Season 9 (2026)
KOFFEE_EPISODE_METADATA = {
    1: {
        "title": "The Megastar Returns: Salman Khan",
        "description": "Superstar Salman Khan returns to the Koffee couch after a decade to kick off Season 9, sharing candid reflections on his life, stardom, and legacy, with a special appearance by Karisma Kapoor.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/t1DTnO8NBSkFQyYBY1IEUdwOnpK.jpg",
        "date": "14 Oct 2026",
        "duration": "58m"
    },
    2: {
        "title": "Dating Confessions: Vijay Deverakonda & Rashmika Mandanna",
        "description": "Vijay Deverakonda and Rashmika Mandanna grace the couch together for the first time, spilling sweet romance secrets, career banter, and witty Rapid Fire answers.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/umckJe6P7wEa6N4ZkuGSvjhg0la.jpg",
        "date": "21 Oct 2026",
        "duration": "53m"
    },
    3: {
        "title": "Bawaal Buddies: Varun Dhawan & Janhvi Kapoor",
        "description": "Varun Dhawan and Janhvi Kapoor bring infectious energy, hilariously chaotic stories, and competitive banter, joined by special guest Arjun Kapoor.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/u3q42h6zVvT1pz26x8BDzSRXXpl.jpg",
        "date": "28 Oct 2026",
        "duration": "55m"
    },
    4: {
        "title": "The Royal Couple: Saif Ali Khan & Kareena Kapoor Khan",
        "description": "Bollywood's regal couple Saif Ali Khan and Kareena Kapoor Khan grace the couch with effortless charm, sharp wit, family stories, and royal confessions.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/rKEarmfnANAtjCV6W72qtrnuqgI.jpg",
        "date": "04 Nov 2026",
        "duration": "54m"
    },
    5: {
        "title": "Mr & Mrs Malhotra: Sidharth Malhotra & Kiara Advani",
        "description": "Sidharth Malhotra and Kiara Advani make their dazzling debut as a married couple on the couch, talking about romance, marriage, and heartwarming personal moments.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/6o9iW7OP4ThUT7LjYyM4a31uWBr.jpg",
        "date": "11 Nov 2026",
        "duration": "52m"
    },
    6: {
        "title": "The Ananya Squad: Ananya Panday & Ananya Birla",
        "description": "Ananya Panday and Ananya Birla light up the couch with music, unfiltered Gen-Z gossip, and hilarious friendship moments, with a special appearance by Shanaya Kapoor.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/lPyY1TZrXa7fdcqi0JJoODv2uxX.jpg",
        "date": "18 Nov 2026",
        "duration": "50m"
    },
    7: {
        "title": "Desi Swag: Akshay Kumar & Ravi Kishan",
        "description": "Khiladi Akshay Kumar teams up with 'Bihar Ka Brad Pitt' Ravi Kishan for non-stop laughter, 4 AM fitness routines, desi swag, and a legendary hookstep dance-off.",
        "thumbnail": "https://image.tmdb.org/t/p/w500/rFNRFml7gT411qjmCskw6BVOkOI.jpg",
        "date": "25 Nov 2026",
        "duration": "56m"
    },
    8: {
        "title": "Next-Gen Stars: Lakshya, Sharvari & Vedang Raina",
        "description": "Young Bollywood powerhouses Lakshya, Sharvari, and Vedang Raina bring youthful energy, academic flexes, and unfiltered debutant stories to the couch.",
        "thumbnail": "https://image.tmdb.org/t/p/original/ixcV23O00ydw6wfCNx1dwYmTRQ3.jpg",
        "date": "02 Dec 2026",
        "duration": "Upcoming"
    },
    11: {
        "title": "Farah Khan, Samay Raina & Tanmay Bhat",
        "description": "Filter Koffee? Not tonight! Farah Khan, Samay Raina and Tanmay Bhat bring roasts, rib-tickling games and cheeky quips, as special guest Malaika Arora judges the Rapid Fire.",
        "thumbnail": "https://i1747.imgvm.com/i/01/03178/2qvoihf1x5ec.jpg",
        "date": "23 Dec 2026",
        "duration": "59m"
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

KOFFEE_GDFLIX_OVERRIDES = {
    11: {
        "1080p": [
            {"id": "cRpdQZPNZeUOguw", "size": "1.23 GB", "tag": "ADDYRIPS"},
            {"id": "iWOfYH508n4GW60", "size": "1.2 GB", "tag": "Movies4u"}
        ],
        "480p": [
            {"id": "E8a9ZYfjorwd49X", "size": "352 MB", "tag": "ADDYRIPS"}
        ]
    }
}

PLAYDESI_SHOW_URL = "https://playdesi.com.pk/tvshows/koffee-with-karan/"
PLAYDESI_EPISODE_URL = "https://playdesi.com.pk/episodes/koffee-with-karan-season-9-episode-{}/"
PLAYDESI_AJAX_URL = "https://playdesi.com.pk/wp-admin/admin-ajax.php"

def fetch_curl(url, extra_args=None, timeout=20, tries=3):
    for _ in range(tries):
        cmd = ["curl", "-s", "-L", "--max-time", str(timeout), "-H", f"User-Agent: {HEADERS['User-Agent']}"]
        if extra_args:
            cmd += extra_args
        cmd.append(url)
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 5)
            if p.stdout and p.stdout.strip():
                return p.stdout
        except Exception:
            pass
    return ""

def resolve_playdesi_stream(ep_num):
    page_url = PLAYDESI_EPISODE_URL.format(ep_num)
    html = fetch_curl(page_url)
    m = re.search(r"data-post=['\"](\d+)['\"]\s+data-nume=['\"](\d+)['\"]", html)
    if not m:
        return None
    post, nume = m.groups()
    ajax = fetch_curl(PLAYDESI_AJAX_URL, [
        "-e", page_url,
        "-X", "POST",
        "--data", f"action=doo_player_ajax&post={post}&nume={nume}&type=tv",
    ])
    try:
        embed_url = json.loads(ajax).get("embed_url")
    except Exception:
        return None
    if not embed_url:
        return None
    m3u8 = embed_url if ".m3u8" in embed_url else None
    if not m3u8:
        embed_html = fetch_curl(embed_url, ["-e", "https://playdesi.com.pk/"])
        mm = re.search(r"file:\s*['\"]([^'\"]+?\.m3u8[^'\"]*)['\"]", embed_html)
        if not mm:
            return None
        m3u8 = mm.group(1)
    return {
        "server": "vidmoly",
        "name": "PlayDesi HD",
        "provider": "PlayDesi",
        "url": m3u8,
        "type": "hls"
    }

def discover_playdesi_episodes():
    html = fetch_curl(PLAYDESI_SHOW_URL)
    return sorted({int(n) for n in re.findall(r"koffee-with-karan-season-9-episode-(\d+)", html)})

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

    existing_eps = {}
    try:
        if os.path.exists(OUTPUT_FILE):
            with open(OUTPUT_FILE, encoding="utf-8") as f:
                old_data = json.load(f)
            existing_eps = {e.get("episode"): e for e in old_data.get("episodes", [])}
    except Exception:
        pass

    try:
        fallback_eps = [n for n in discover_playdesi_episodes() if n not in scraped_data]
        for ep_num in fallback_eps:
            print(f"[*] EP {ep_num} missing on MoviesDrive, resolving PlayDesi fallback...")
            stream = resolve_playdesi_stream(ep_num)
            if not stream:
                old_streams = (existing_eps.get(ep_num) or {}).get("streams") or []
                if old_streams:
                    stream = old_streams[0]
            if stream:
                scraped_data[ep_num] = {"playdesi": stream}
                print(f"    [+] Resolved PlayDesi stream for EP {ep_num}")
    except Exception as e:
        print(f"    [!] PlayDesi fallback error: {e}")

    for ep_num, old_ep in existing_eps.items():
        if ep_num not in scraped_data:
            old_streams = old_ep.get("streams") or []
            if old_streams:
                scraped_data[ep_num] = {"playdesi": old_streams[0]}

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
            "thumbnail": thumb
        }
        if q_info.get("playdesi"):
            stream = q_info["playdesi"]
            ep_obj["qualities"] = {
                "720p": {
                    "label": "720p HD",
                    "size": "",
                    "streams": [stream]
                }
            }
            ep_obj["streams"] = [stream]
            ep_obj["HubCloud-stream"] = None
            ep_obj["GDFlix-stream"] = None
        else:
            ep_obj["qualities"] = {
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
            }
            ep_obj["HubCloud-stream"] = q1080.get("hubcloud") or q720.get("hubcloud") or q480.get("hubcloud")
            ep_obj["GDFlix-stream"] = q1080.get("gdflix") or q720.get("gdflix") or q480.get("gdflix")

        override = KOFFEE_GDFLIX_OVERRIDES.get(ep_num)
        if override:
            for q, entries in override.items():
                q_streams = []
                q_size = ""
                for entry in entries:
                    resolved = resolve_gdflix_streams(entry["id"])
                    for s in resolved:
                        if entry.get("tag"):
                            s["name"] = f"{s['name']} ({entry['tag']})"
                        q_streams.append(s)
                    if resolved and entry.get("size"):
                        q_size = q_size or entry["size"]
                if q_streams:
                    label = {"1080p": "1080p FHD", "720p": "720p HD", "480p": "480p SD"}.get(q, q)
                    ep_obj["qualities"][q] = {
                        "label": label,
                        "size": q_size,
                        "streams": q_streams
                    }
                    if not ep_obj.get("streams"):
                        ep_obj["streams"] = q_streams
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
            "backdrop": "https://image.tmdb.org/t/p/original/qfOxUHGlElgn74ODNoMYfTPR1A.jpg",
            "poster": "https://image.tmdb.org/t/p/original/ixcV23O00ydw6wfCNx1dwYmTRQ3.jpg"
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
