#!/usr/bin/env python3
"""
Panchayat (Season 5, 2026) — Automated GDFlix Pack Scraping Pipeline
-------------------------------------------------------------------
Scrapes GDFlix pack URL -> extracts per-episode GDFlix file IDs & sizes,
merges official Season 5 metadata + TMDB backdrops, and outputs
public/panchayat_episodes.json.
"""

import os
import re
import json
import argparse
import urllib.parse
import urllib.request
import subprocess
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(os.path.join(BASE_DIR, "public")):
    OUTPUT_FILE = os.path.join(BASE_DIR, "public", "panchayat_episodes.json")
else:
    OUTPUT_FILE = os.path.join(BASE_DIR, "panchayat_episodes.json")

DEFAULT_PACK_URL = "https://dudu.gdflix.vip/pack/mxPvK0YUuT"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}

PANCHAYAT_EPISODE_METADATA = {
    1: {
        "title": "Ghaayal Sher",
        "description": "Kranti Devi officially takes charge as the new Pradhan in Phulera, but real control falls into Bhushan and Madhav's hands—leaving Binod feeling betrayed after being sidelined for Deputy Pradhan.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/iZ8EtGAqKWZdRJPzWfFseNfVxjh.jpg",
        "date": "03 Dec 2026",
        "duration": "42m"
    },
    2: {
        "title": "Thetharai",
        "description": "As Bhushan's faction tries to pacify a disgruntled Binod, a petty office-cleaning dispute spirals into a full-blown ego clash while Abhishek schemes to derail Rinki's sudden marriage proposal.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/nbUL7IsDoqFzer3hUfhFQWnxs1s.jpg",
        "date": "03 Dec 2026",
        "duration": "40m"
    },
    3: {
        "title": "Rang Mein Bhang",
        "description": "Holi brings Abhishek and Rinki emotionally closer while Bhushan mends ties in his camp. At Saansad Ji's gathering, DSP Rakesh emerges as a match for Rinki, unsettling them both.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/A23h4zfYkFMJcJLOThqeQe8XTke.jpg",
        "date": "03 Dec 2026",
        "duration": "45m"
    },
    4: {
        "title": "Jaan-Pehchaan",
        "description": "Balancing CAT/MBA interview prep with a hostile Panchayat office, Abhishek faces shifting village alliances as a public clash deepens the rift with Pradhan Ji's camp.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/zxSgUI6443lUgYEXz2ZZoXHty4m.jpg",
        "date": "03 Dec 2026",
        "duration": "41m"
    },
    5: {
        "title": "Dar",
        "description": "Gripped by the fear of losing Rinki to DSP Rakesh under mounting family pressure, Abhishek is urged by friends to confess his feelings while Rinki grows wary of Rakesh's arrogance.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/sxjyJQLQnLzHq9oh408lE8xSGYT.jpg",
        "date": "03 Dec 2026",
        "duration": "39m"
    },
    6: {
        "title": "Luchha",
        "description": "Ego clashes and political mudslinging escalate across Phulera under Banrakas's administration, testing friendships and pushing Abhishek to his breaking point.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/cNKoTIHRBFAMr7epq1aJEtTCF5p.jpg",
        "date": "03 Dec 2026",
        "duration": "38m"
    },
    7: {
        "title": "Papa Ji",
        "description": "As Rinki openly rebels against her family's rigid marriage plans, a stressed Abhishek spirals into self-doubt, prompting Vikas, Prahlad Chacha, and friends to stage a heartfelt intervention.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/lM9LGo4qnpOl0l94hE0DLXbcaXn.jpg",
        "date": "03 Dec 2026",
        "duration": "43m"
    },
    8: {
        "title": "Dil Dil Dil",
        "description": "Season Finale: Simmering romantic tensions, Phulera politics, and Abhishek's future collide as Sachiv Ji must finally decide between leaving for corporate life or staying for Phulera and Rinki.",
        "thumbnail": "https://image.tmdb.org/t/p/w780/nYaNWrta7kHnmQZnI9o61hAavDM.jpg",
        "date": "03 Dec 2026",
        "duration": "48m"
    }
}


def fetch_url(url, timeout=15):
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


def clean_episode_title(filename, ep_num):
    m = re.search(rf"S0?5E0?{ep_num}\.(.+?)\.(?:1080p|720p|480p|2160p)", filename, re.IGNORECASE)
    if m:
        raw = m.group(1).replace(".", " ").strip()
        return raw
    return f"Episode {ep_num}"


def resolve_gdflix_streams(file_id):
    """
    Resolves direct playable streams (Cloudflare R2, InstantDL GoogleCDN, PixelDrain)
    from new10.gdflix.io / dudu.gdflix.vip so playback works even when CF Worker IPs get 403.
    """
    streams = []
    seen = set()

    def push_stream(server, name, url):
        if not url or url in seen:
            return
        seen.add(url)
        streams.append({
            "server": server,
            "name": name,
            "provider": "GDFlix",
            "url": url,
            "type": "direct_video"
        })

    html = ""
    for base in ["https://dudu.gdflix.vip", "https://new10.gdflix.io"]:
        try:
            html = fetch_url(f"{base}/file/{file_id}", timeout=12)
            if html and len(html) > 1000 and ("instadl" in html or "r2.dev" in html or "pixeldrain" in html):
                break
        except Exception:
            continue

    if not html:
        return streams

    # 1. Cloudflare R2 (fastcdn-dl.pages.dev/?url=...)
    r2_m = re.search(r'fastcdn-dl\.pages\.dev/\?url=([^"\'&\s<>]+)', html, re.IGNORECASE)
    if r2_m:
        decoded_r2 = urllib.parse.unquote(r2_m.group(1))
        if decoded_r2.startswith("http"):
            push_stream("r2_10gbps", "10Gbps Cloudflare R2", decoded_r2)

    # 2. Instant DL (busycdn.instadl.* -> redirect ?url=video-downloads.googleusercontent.com)
    insta_m = re.search(r'href=["\'](https?://busycdn\.instadl\.[^"\']+)["\']', html, re.IGNORECASE)
    if insta_m:
        try:
            p = subprocess.run(
                ["curl", "-sI", "--max-time", "8", "-H", f"User-Agent: {HEADERS['User-Agent']}", insta_m.group(1)],
                capture_output=True, text=True, timeout=10
            )
            for line in p.stdout.splitlines():
                if line.lower().startswith("location:"):
                    loc = line.split(":", 1)[1].strip()
                    u_m = re.search(r'[?&]url=(https?[^&]+)', loc)
                    final_url = urllib.parse.unquote(u_m.group(1)) if u_m else loc
                    if "googleusercontent.com" in final_url or "pages.dev" not in final_url:
                        push_stream("instadl_10gbps", "Instant DL 10Gbps", final_url)
                    break
        except Exception:
            pass

    # 3. PixelDrain Direct API
    pd_m = re.search(r'https?://pixeldrain\.[^/"\']+/u/([a-zA-Z0-9]+)', html, re.IGNORECASE)
    if pd_m:
        push_stream("pixeldrain", "PixelDrain HD", f"https://pixeldrain.dev/api/file/{pd_m.group(1)}")

    return streams


def scrape_pack(pack_url):
    html = fetch_url(pack_url)
    episodes = {}

    pattern = re.compile(r'<a[^>]*href=["\'](?:/file/|https?://[^/]+/file/)([a-zA-Z0-9_-]+)["\'][^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
    for m in pattern.finditer(html):
        file_id = m.group(1).strip()
        label = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        ep_m = re.search(r"S(\d+)E(\d+)", label, re.IGNORECASE)
        if not ep_m:
            continue
        season_num = int(ep_m.group(1))
        ep_num = int(ep_m.group(2))
        sz_m = re.search(r"\[([^\]]+)\]", label)
        file_size = sz_m.group(1).strip() if sz_m else "1.0 GB"
        if file_size.endswith("GB") and " " not in file_size:
            file_size = file_size[:-2] + " GB"
        elif file_size.endswith("MB") and " " not in file_size:
            file_size = file_size[:-2] + " MB"

        episodes[ep_num] = {
            "season": season_num,
            "episode": ep_num,
            "gdflix": file_id,
            "size": file_size,
            "raw_title": clean_episode_title(label, ep_num)
        }
    return episodes


def run_pipeline(pack_url=DEFAULT_PACK_URL):
    print("==================================================")
    print("  Panchayat Season 5 — GDFlix Pack Pipeline")
    print(f"  Pack URL:  {pack_url}")
    print(f"  Timestamp: {datetime.now().strftime('%Y-%m-%d %I:%M %p')}")
    print("==================================================")

    scraped = scrape_pack(pack_url)
    if not scraped:
        print("[!] No episodes extracted from pack URL.")
        return False

    ep_nums_desc = sorted(scraped.keys(), reverse=True)
    print(f"[*] Extracted {len(ep_nums_desc)} episodes: {[f'EP {n}' for n in sorted(scraped.keys())]}")

    episodes_list = []
    for ep_num in ep_nums_desc:
        item = scraped[ep_num]
        meta = PANCHAYAT_EPISODE_METADATA.get(ep_num, {})
        title = meta.get("title") or item["raw_title"]
        desc = meta.get("description") or f"Watch Panchayat Season {item['season']} Episode {ep_num} ({title}) in 1080p HD."
        thumb = meta.get("thumbnail") or "https://image.tmdb.org/t/p/w780/iZ8EtGAqKWZdRJPzWfFseNfVxjh.jpg"
        date_str = meta.get("date") or "03 Dec 2026"
        duration_str = meta.get("duration") or "42m"
        direct_streams = resolve_gdflix_streams(item["gdflix"])
        print(f"    EP {ep_num:02d} ({title}): resolved {len(direct_streams)} direct stream(s)")

        ep_obj = {
            "id": f"panchayat-s{item['season']:02d}-e{ep_num:02d}",
            "title": title,
            "season": item["season"],
            "episode": ep_num,
            "date": date_str,
            "duration": duration_str,
            "description": desc,
            "thumbnail": thumb,
            "qualities": {
                "1080p": {
                    "label": "1080p AMZN WEB-DL",
                    "size": item["size"],
                    "HubCloud-stream": None,
                    "GDFlix-stream": item["gdflix"],
                    "streams": direct_streams
                }
            },
            "streams": direct_streams,
            "HubCloud-stream": None,
            "GDFlix-stream": item["gdflix"]
        }
        episodes_list.append(ep_obj)

    show_data = {
        "show": {
            "id": "panchayat",
            "title": "Panchayat",
            "season": 5,
            "year": "2026",
            "network": "Prime Video",
            "genre": "Comedy, Drama",
            "host": "Jitendra Kumar • Raghubir Yadav • Neena Gupta",
            "backdrop": "https://image.tmdb.org/t/p/original/iZ8EtGAqKWZdRJPzWfFseNfVxjh.jpg",
            "poster": "https://image.tmdb.org/t/p/original/onlyA5opZhiQ1yrIL8y8PwrnY4e.jpg",
            "pack_url": pack_url
        },
        "episodes": episodes_list,
        "last_scraped_cycle": datetime.now().strftime("%Y-%m-%d")
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(show_data, f, indent=2, ensure_ascii=False)

    print(f"[✓] Generated {OUTPUT_FILE} with {len(episodes_list)} episodes!")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Panchayat GDFlix Pack Scraper")
    parser.add_argument("--pack", default=DEFAULT_PACK_URL, help="GDFlix pack URL")
    args = parser.parse_args()
    raise SystemExit(0 if run_pipeline(args.pack) else 1)
