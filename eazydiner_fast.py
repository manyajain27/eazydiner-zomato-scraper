import requests
import json
import pandas as pd
import time
import random
import os

BUILD_ID = "" # add your own build id
OUTPUT_FILE = "eazydiner_mumbai_fast.csv"

ZONES = [
    "south-mumbai", 
    "western-suburbs", 
    "central-mumbai", 
    "navi-mumbai", 
    "thane-region"
]

HEADERS = {
    'authority': 'www.eazydiner.com',
    'accept': '*/*',
    'x-nextjs-data': '1',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'referer': 'https://www.eazydiner.com/mumbai/restaurants/south-mumbai',
}

# your cookies (critical for access)
COOKIES = {
    # Add your cookies here
}

def run_scraper():
    session = requests.Session()
    session.headers.update(HEADERS)
    session.cookies.update(COOKIES)
    
    # resume check
    seen_ids = set()
    if os.path.exists(OUTPUT_FILE):
        try:
            df = pd.read_csv(OUTPUT_FILE)
            if 'res_code' in df.columns:
                seen_ids = set(df['res_code'].tolist())
            print(f"[*] Resuming... skipping {len(seen_ids)} existing records.")
        except: pass

    for zone in ZONES:
        print(f"\n--- FAST SCRAPE: {zone.upper()} ---")
        page = 1
        
        while True:
            url = f"https://www.eazydiner.com/_next/data/{BUILD_ID}/en/mumbai/restaurants/{zone}.json?page={page}"
            
            try:

                time.sleep(0.5) 
                resp = session.get(url, timeout=10)
                
                if resp.status_code == 404:
                    print(" [End of Zone]")
                    break
                
                if resp.status_code != 200:
                    print(f" [Error: {resp.status_code}]")
                    break

                data = resp.json()
                
                try:
                    restaurants = data['pageProps']['dataListing']['data']['data']
                except KeyError:
                    print(" [No Data Found - Zone Complete or Error]")
                    break

                if not restaurants:
                    print(" [No more results]")
                    break

                print(f"--> Page {page}: Saving {len(restaurants)} items.", end="")
                
                batch = []
                for r in restaurants:
                    res_code = r.get('res_code')
                    
                    if not res_code or res_code in seen_ids:
                        continue
                        
                    item = {
                        "name": r.get('name'),
                        "res_code": res_code,
                        "zone": zone,
                        "locality": r.get('location'),
                        "latitude": r.get('lat'),  
                        "longitude": r.get('lng'), 
                        "cost_for_two": r.get('cost_for_two'),
                        "cuisine": r.get('cuisines'),
                        "rating": r.get('critic_review', {}).get('rating', 'N/A'),
                        "rating_count": r.get('ratingCount'),
                        "image_url": r.get('image', [None])[0],
                        "deep_link": "https://www.eazydiner.com/" + res_code
                    }
                    
                    batch.append(item)
                    seen_ids.add(res_code)

                if batch:
                    df = pd.DataFrame(batch)
                    header = not os.path.exists(OUTPUT_FILE)
                    df.to_csv(OUTPUT_FILE, mode='a', header=header, index=False)
                    print(f" (Total Saved: {len(seen_ids)})")
                else:
                    print(" (All duplicates skipped)")
                
                page += 1

            except Exception as e:
                print(f" Error: {e}")
                time.sleep(2)

    print(f"\n[*] DONE. {len(seen_ids)} restaurants saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    run_scraper()