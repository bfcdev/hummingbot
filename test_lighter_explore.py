#!/usr/bin/env python3
"""
Explore Lighter API responses to understand actual format.
"""

import asyncio
import json
import aiohttp

REST_URL = "https://mainnet.zklighter.elliot.ai"

async def explore():
    async with aiohttp.ClientSession() as session:

        print("=" * 70)
        print("EXPLORING LIGHTER API RESPONSES")
        print("=" * 70)

        # 1. Order Books
        print("\n1. ORDER BOOKS")
        print("-" * 70)
        url = f"{REST_URL}/api/v1/orderBooks?market_id=0"
        async with session.get(url) as resp:
            data = await resp.json()
            print(f"Status: {resp.status}")
            print(f"Response structure:")
            print(json.dumps(data, indent=2)[:1000])  # First 1000 chars

        # 2. Market Details
        print("\n\n2. MARKET DETAILS")
        print("-" * 70)
        url = f"{REST_URL}/api/v1/orderBookDetails"
        async with session.get(url) as resp:
            data = await resp.json()
            print(f"Status: {resp.status}")
            print(f"Response structure:")
            print(json.dumps(data, indent=2)[:1000])  # First 1000 chars

        # 3. Try fundings without params
        print("\n\n3. FUNDINGS (no params)")
        print("-" * 70)
        url = f"{REST_URL}/api/v1/fundings"
        async with session.get(url) as resp:
            data = await resp.json()
            print(f"Status: {resp.status}")
            print(f"Response structure:")
            print(json.dumps(data, indent=2)[:1000])  # First 1000 chars

asyncio.run(explore())
