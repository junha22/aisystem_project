import asyncio
import httpx

async def test_kepco():
    url = "https://bigdata.kepco.co.kr/openapi/v1/EVchargeManage.do"
    api_key = "NOYluIFKO4ScIUrvK02LRCe2o81I62jn03VlsSbv"
    
    # Method 1: Manual string (like current code)
    query_parts = [f"apiKey={api_key}", "returnType=json", "addr=광주광역시 광산구"]
    full_url = f"{url}?{'&'.join(query_parts)}"
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        print("Testing Manual URL...")
        resp1 = await client.get(full_url)
        print("Status:", resp1.status_code)
        if resp1.status_code == 200:
            print("Items:", len(resp1.json().get("data", [])))
            
        print("\nTesting params dict...")
        params = {
            "apiKey": api_key,
            "returnType": "json",
            "addr": "광주광역시 광산구"
        }
        resp2 = await client.get(url, params=params)
        print("Status:", resp2.status_code)
        if resp2.status_code == 200:
            print("Items:", len(resp2.json().get("data", [])))

asyncio.run(test_kepco())
