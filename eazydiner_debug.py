import requests
import json

# add ur own build id
BUILD_ID = ""
ZONE = "south-mumbai"

HEADERS = {
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'x-nextjs-data': '1'
}

def debug_structure():

    url = f"https://www.eazydiner.com/_next/data/{BUILD_ID}/en/mumbai/restaurants/{ZONE}.json?page=1"
    
    print(f"[*] Testing URL: {url}")
    
    try:
        response = requests.get(url, headers=HEADERS)
        
        if response.status_code != 200:
            print(f"[-] Failed. Status Code: {response.status_code}")
            print("    (This likely means the BUILD_ID is old or the URL pattern is wrong)")
            return

        data = response.json()
        
        print("\n[+] SUCCESS! JSON Received.")
        print("-" * 30)
        
        props = data.get('pageProps', {})
        print(f"Keys inside 'pageProps': {list(props.keys())}")
        
        # check inside common containers
        if 'searchResult' in props:
            print("Found 'searchResult'. Checking inside...")
            print(f"Keys inside 'searchResult': {list(props['searchResult'].keys())}")
        elif 'data' in props:
            print("Found 'data'. Checking inside...")
            print(f"Keys inside 'data': {list(props['data'].keys())}")
        elif 'initialState' in props:
            print("Found 'initialState'. (Complex Redux structure)")
        
        # save for manual inspection if needed
        with open("debug_response.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        print("-" * 30)
        print("[*] Saved full response to 'debug_response.json'.")

    except Exception as e:
        print(f"[-] Error: {e}")

if __name__ == "__main__":
    debug_structure()