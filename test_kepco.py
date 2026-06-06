import requests
import json

url = "https://bigdata.kepco.co.kr/openapi/v1/EVchargeManage.do"
api_key = "NOYluIFKO4ScIUrvK02LRCe2o81I62jn03VlsSbv"

params = {
    "apiKey": api_key,
    "returnType": "json",
    "csId": "1936"
}

response = requests.get(url, params=params)
if response.status_code == 200:
    data = response.json()
    items = data.get("data", [])
    if items:
        print(f"Total items: {len(items)}")
        print("Sample item:")
        print(json.dumps(items[0], ensure_ascii=False, indent=2))
    else:
        print("No items found.")
else:
    print(f"Error {response.status_code}: {response.text}")
