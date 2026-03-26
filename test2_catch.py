import traceback
from app import generate_response
import asyncio

async def test():
    try:
        async for x in generate_response("Tokyo 3 days"):
            print("Got:", x[:50])
    except Exception as e:
        with open("err.txt", "w") as f:
            traceback.print_exc(file=f)

asyncio.run(test())
