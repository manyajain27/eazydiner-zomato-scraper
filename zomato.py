import asyncio
import pandas as pd
import json
import os
import random
from playwright.async_api import async_playwright

INPUT_FILE = "zomato_mumbai_visual.csv"
OUTPUT_FILE = "zomato_mumbai_complete_final.csv"
CONCURRENT_TABS = 4 #parallely processing 4 tabs

async def block_aggressively(route):
    # block everything except the HTML document to make it lightning fast
    if route.request.resource_type in ["image", "media", "font", "stylesheet", "script", "other"]:
        await route.abort()
    else:
        await route.continue_()

async def get_details(context, url):
    page = await context.new_page()
    # Enable aggressive blocking
    await page.route("**/*", lambda route: route.continue_() if route.request.resource_type == "document" else route.abort())
    
    data = {
        "url": url,
        "latitude": "", "longitude": "",
        "phone": "", "address": "",
        "price_range": "", "cuisine": "",
        "rating": "", "votes": "",
        "image_url": ""
    }
    
    try:
        await page.goto(url, timeout=30000, wait_until="domcontentloaded")
  
        json_ld = await page.evaluate("""() => {
            const scripts = document.querySelectorAll('script[type="application/ld+json"]');
            for (let s of scripts) {
                try {
                    const json = JSON.parse(s.innerText);
                    if (json['@type'] === 'Restaurant') return json;
                } catch(e) {}
            }
            return null;
        }""")
        
        if json_ld:
            data['name'] = json_ld.get('name', '')
            data['phone'] = json_ld.get('telephone', '')
            data['price_range'] = json_ld.get('priceRange', '')
            data['image_url'] = json_ld.get('image', '')
            data['cuisine'] = json_ld.get('servesCuisine', '')
            
            address = json_ld.get('address', {})
            if isinstance(address, dict):
                data['address'] = address.get('streetAddress', '')
                data['zipcode'] = address.get('postalCode', '')
                
            geo = json_ld.get('geo', {})
            if isinstance(geo, dict):
                data['latitude'] = geo.get('latitude', '')
                data['longitude'] = geo.get('longitude', '')
                
            rating = json_ld.get('aggregateRating', {})
            if isinstance(rating, dict):
                data['rating'] = rating.get('ratingValue', '')
                data['votes'] = rating.get('ratingCount', '')

    except Exception as e:
        pass
        
    await page.close()
    return data

async def main():
    # 1. Load Input List
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} not found. Run the visual scraper first.")
        return

    df = pd.read_csv(INPUT_FILE)
    # Remove rows with no link
    df = df[df['link'].notna() & (df['link'] != "")]
    all_links = df['link'].unique().tolist()
    
    print(f"[*] Found {len(all_links)} unique restaurants to scrape.")
    
    # 2. Check Resume Status
    scraped_urls = set()
    if os.path.exists(OUTPUT_FILE):
        try:
            existing_df = pd.read_csv(OUTPUT_FILE)
            scraped_urls = set(existing_df['url'].tolist())
            print(f"[*] Resuming... Skipping {len(scraped_urls)} already scraped.")
        except: pass

    links_to_scrape = [l for l in all_links if l not in scraped_urls]
    print(f"[*] Remaining to scrape: {len(links_to_scrape)}")

    # 3. Run Scraper
    async with async_playwright() as p:
        print("[*] Launching Browser Swarm...")
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(viewport={"width": 800, "height": 600})
        
        sem = asyncio.Semaphore(CONCURRENT_TABS)
        
        async def worker(link):
            async with sem:
                # Random delay to prevent banning
                await asyncio.sleep(random.uniform(0.5, 1.5))
                
                details = await get_details(context, link)
                
                if details['latitude']: # Only save if we got data
                    print(f"    + Scraped: {details.get('name', 'Unknown')}")
                    
                    # Append Mode Save
                    res_df = pd.DataFrame([details])
                    header = not os.path.exists(OUTPUT_FILE)
                    res_df.to_csv(OUTPUT_FILE, mode='a', header=header, index=False)
                else:
                    print(f"    x Failed/Empty: {link}")

        # Process in chunks of 50 to manage memory
        chunk_size = 50
        for i in range(0, len(links_to_scrape), chunk_size):
            chunk = links_to_scrape[i:i+chunk_size]
            tasks = [worker(link) for link in chunk]
            await asyncio.gather(*tasks)
            print(f"--- Batch {i}/{len(links_to_scrape)} Completed ---")
            
        await browser.close()

    print(f"\n[*] DONE. Final dataset saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    asyncio.run(main())