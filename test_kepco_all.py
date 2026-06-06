import httpx
import asyncio

async def test():
    url = "https://bigdata.kepco.co.kr/openapi/v1/EVchargeManage.do?apiKey=NOYluIFKO4ScIUrvK02LRCe2o81I62jn03VlsSbv&returnType=json"
    async with httpx.AsyncClient() as client:
        r = await client.get(url)
        print("Status:", r.status_code)
        data = r.json()
        items = data.get("data", [])
        print("Total Count:", len(items))
        if items:
            print("First item:", items[0])

asyncio.run(test())
