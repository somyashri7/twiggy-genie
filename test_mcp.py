import asyncio
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    token = os.environ["TWIGGY_TOKEN"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient(headers=headers) as http_client:
        async with streamable_http_client(
            "http://127.0.0.1:8001/mcp",
            http_client=http_client
        ) as (read_stream, write_stream, _):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    "search_restaurants",
                    arguments={
                        "city": "Bengaluru",
                        "diet": "veg",
                        "max_price": 500,
                        "allergens": ["peanut"]
                    }
                )

                print("\nRestaurant search result:")
                print(result)


asyncio.run(main())