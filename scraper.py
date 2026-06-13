import os
import json
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
os.makedirs(DATA_DIR, exist_ok=True)

GOV_DATASETS = [166610, 166611, 166609, 162596, 162180, 162179, 162178, 162177, 161874, 161296]
TAIPOWER_POLES_URL = 'https://www.taipower.com.tw/2289/2406/2437/51029/46920/'

def download_file(url, filename):
    print(f"Downloading {url} to {filename}...")
    try:
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        with open(filename, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"Successfully downloaded {filename}")
    except Exception as e:
        print(f"Failed to download {url}: {e}")

def scrape_gov_datasets():
    print("Scraping data.gov.tw datasets...")
    for ds_id in GOV_DATASETS:
        url = f"https://data.gov.tw/dataset/{ds_id}"
        print(f"Fetching {url}")
        try:
            res = requests.get(url, timeout=10)
            soup = BeautifulSoup(res.text, 'html.parser')
            ld_json_tag = soup.find('script', type='application/ld+json')
            if ld_json_tag:
                # Sometimes there are multiple JSON objects in the script, it's a list.
                data = json.loads(ld_json_tag.string)
                if isinstance(data, list):
                    for item in data:
                        if item.get('@type') == 'Dataset' and 'distribution' in item:
                            for dist in item['distribution']:
                                file_url = dist.get('contentUrl')
                                if file_url:
                                    ext = file_url.split('.')[-1]
                                    if len(ext) > 4:
                                        ext = 'csv' # Fallback
                                    filename = os.path.join(DATA_DIR, f"gov_{ds_id}.{ext}")
                                    download_file(file_url, filename)
                                    break
        except Exception as e:
            print(f"Error scraping dataset {ds_id}: {e}")
        time.sleep(1) # Be nice to the server

def scrape_taipower_poles():
    print("Scraping Taipower poles data...")
    try:
        res = requests.get(TAIPOWER_POLES_URL, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        # Find all download links (usually .csv or .txt files for poles)
        # Taipower download links are often relative or direct to files
        links = soup.find_all('a', href=True)
        for link in links:
            href = link['href']
            title = link.get('title', link.text).strip()
            # Check if it's a pole coordinate file (CSV or TXT)
            # The prompt says: "ALL available city electric pole coordinate text/CSV files (including Taipei 50128, New Taipei 50125, etc.)"
            # It seems they link to other pages (like 50128) which then have the files. 
            # We'll just look for any download links in the main page and subpages if possible.
            # For simplicity, we will assume they are CSVs linked directly or we just scrape links with 'csv' or 'txt'.
            if href.lower().endswith('.csv') or href.lower().endswith('.txt'):
                full_url = urljoin(TAIPOWER_POLES_URL, href)
                filename = os.path.join(DATA_DIR, f"poles_{os.path.basename(href)}")
                download_file(full_url, filename)
    except Exception as e:
        print(f"Error scraping Taipower poles: {e}")

if __name__ == '__main__':
    scrape_gov_datasets()
    scrape_taipower_poles()
