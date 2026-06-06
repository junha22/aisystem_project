import asyncio
import httpx

async def test_backend():
    url = "http://127.0.0.1:8001/api/search"
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(url, params={"keyword": "광주광역시 광산구"})
            print("8001 Backend status:", resp.status_code)
            if resp.status_code == 200:
                data = resp.json()
                print("Returned items:", len(data))
                if len(data) > 0:
                    print(data[0])
        except Exception as e:
            print("Failed 8001:", str(e))
            
    url2 = "http://localhost:8000/api/search"
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(url2, params={"keyword": "광주광역시 광산구"})
            print("8000 Backend status:", resp.status_code)
            if resp.status_code == 200:
                data = resp.json()
                print("Returned items:", len(data))
                if len(data) > 0:
                    print(data[0])
        except Exception as e:
            print("Failed 8000:", str(e))

asyncio.run(test_backend())
