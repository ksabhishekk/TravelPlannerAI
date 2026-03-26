import asyncio
from app import generate_response

async def main():
    try:
        async for chunk in generate_response("Tokyo 3 days"):
            print(chunk)
    except Exception as e:
        import traceback
        traceback.print_exc()

asyncio.run(main())
