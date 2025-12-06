import requests
import json
import pandas as pd
import time
import random
import os

# --- CONFIGURATION ---
BUILD_ID = "" # add your own build id
OUTPUT_FILE = "eazydiner_mumbai_complete.csv"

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

COOKIES = {
    # Add your cookies here
}

def safe_get_image(r):
    """ Safely extracts the first image or returns N/A """
    try:
        images = r.get('image')
        if images and isinstance(images, list) and len(images) > 0:
            return images[0]
    except:
        pass
    return "N/A"

def safe_get_rating(r):
    """ Safely extracts rating """
    try:
        review = r.get('critic_review')
        if review and isinstance(review, dict):
            return review.get('rating', 'N/A')
    except:
        pass
    return 'N/A'

def get_detail_data(session, slug):
    """
    Fetches the individual restaurant page JSON to get Phone/Full Address
    """
    try:
        url = f"https://www.eazydiner.com/_next/data/{BUILD_ID}/en/mumbai/{slug}.json"
        # Increased timeout slightly for stability
        resp = session.get(url, timeout=8) 
        if resp.status_code == 200:
            data = resp.json()
            # Navigate to detail data
            page_data = data.get('pageProps', {}).get('detailPage', {}).get('data', {})
            
            return {
                "phone": page_data.get('phone', "N/A"),
                "full_address": page_data.get('location', {}).get('address', "N/A"),
                "timings": str(page_data.get('timings', {}).get('today', []))
            }
    except:
        pass
    return {"phone": "N/A", "full_address": "N/A", "timings": "N/A"}

def run_scraper():
    session = requests.Session()
    session.headers.update(HEADERS)
    session.cookies.update(COOKIES)
    
    # Resume check
    seen_ids = set()
    if os.path.exists(OUTPUT_FILE):
        try:
            df = pd.read_csv(OUTPUT_FILE)
            if 'res_code' in df.columns:
                seen_ids = set(df['res_code'].tolist())
            print(f"[*] Resuming... skipping {len(seen_ids)} existing records.")
        except: pass

    for zone in ZONES:
        print(f"\n--- SCRAPING ZONE: {zone.upper()} ---")
        page = 1
        
        while True:
            # The API URL for the List Page
            url = f"https://www.eazydiner.com/_next/data/{BUILD_ID}/en/mumbai/restaurants/{zone}.json?page={page}"
            
            try:
                resp = session.get(url, timeout=10)
                
                # 404 means we reached the end of the pagination for this zone
                if resp.status_code == 404:
                    print(" [End of Zone]")
                    break
                
                if resp.status_code != 200:
                    print(f" [Error: {resp.status_code}]")
                    # If blocked (403), wait longer
                    if resp.status_code == 403: time.sleep(10)
                    break

                data = resp.json()
                
                try:
                    restaurants = data['pageProps']['dataListing']['data']['data']
                except KeyError:
                    print(" [Key Error: Could not find restaurant list in JSON]")
                    break

                if not restaurants:
                    print(" [No more results]")
                    break

                print(f"--> Page {page}: Found {len(restaurants)}.", end=" Processing")
                
                batch = []
                for r in restaurants:
                    try:
                        res_code = r.get('res_code')
                        
                        if not res_code or res_code in seen_ids:
                            continue
                            
                        slug = res_code.replace("mumbai/", "")
                        
                        # 1. Basic Info from List
                        item = {
                            "name": r.get('name'),
                            "res_code": res_code,
                            "zone": zone,
                            "locality": r.get('location'),
                            "latitude": r.get('lat'),
                            "longitude": r.get('lng'),
                            "cost_for_two": r.get('cost_for_two'),
                            "cuisine": r.get('cuisines'),
                            "rating": safe_get_rating(r), # Safe call
                            "rating_count": r.get('ratingCount'),
                            "image": safe_get_image(r)    # Safe call
                        }
                        
                        # 2. Deep Dive for Phone/Address
                        details = get_detail_data(session, slug)
                        item.update(details)
                        
                        batch.append(item)
                        seen_ids.add(res_code)
                        print(".", end="", flush=True)
                        
                    except Exception as inner_e:
                        # Skip bad record without crashing
                        continue

                # Save
                if batch:
                    df = pd.DataFrame(batch)
                    header = not os.path.exists(OUTPUT_FILE)
                    df.to_csv(OUTPUT_FILE, mode='a', header=header, index=False)
                
                print(" Saved.")
                page += 1
                time.sleep(1) 

            except Exception as e:
                print(f" Critical Error: {e}")
                time.sleep(5)

    print("\n[*] DONE. Database saved to", OUTPUT_FILE)

if __name__ == "__main__":
    run_scraper()