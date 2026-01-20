#!/usr/bin/env python3
"""
Test Lighter API connectivity directly without full Hummingbot.

This tests that Lighter's API is accessible and returns expected data.
No wallet or authentication required for these read-only tests.
"""

import asyncio
import sys
from decimal import Decimal

# Add local path to import our constants
sys.path.insert(0, 'hummingbot/connector/derivative/lighter_perpetual')

# Import just the constants (no Hummingbot dependencies)
from lighter_perpetual_constants import (
    REST_URL,
    ORDER_BOOK_PATH,
    FUNDINGS_PATH,
    ORDER_BOOK_DETAILS_PATH,
)

# Use aiohttp for async HTTP requests
import aiohttp

print("=" * 70)
print("LIGHTER API DIRECT CONNECTIVITY TEST")
print("=" * 70)
print(f"\nAPI Base URL: {REST_URL}")


async def test_order_books():
    """Test fetching order books (no auth required)."""
    print("\n1. Testing order book fetch...")

    url = f"{REST_URL}{ORDER_BOOK_PATH}"
    print(f"   URL: {url}")

    try:
        async with aiohttp.ClientSession() as session:
            # Try to get BTC market (market_id=0 is usually BTC)
            async with session.get(f"{url}?market_id=0") as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"   ✅ Status: {response.status}")
                    print(f"   ✅ Response keys: {list(data.keys())}")

                    # Check if we got bids/asks
                    if 'bids' in data and 'asks' in data:
                        bid_count = len(data['bids'])
                        ask_count = len(data['asks'])
                        print(f"   ✅ Bids: {bid_count}, Asks: {ask_count}")

                        if bid_count > 0:
                            best_bid = data['bids'][0]
                            print(f"   ✅ Best bid: {best_bid}")
                        if ask_count > 0:
                            best_ask = data['asks'][0]
                            print(f"   ✅ Best ask: {best_ask}")
                        return True
                    else:
                        print(f"   ⚠️  Unexpected format: {data}")
                        return False
                else:
                    text = await response.text()
                    print(f"   ❌ Status: {response.status}")
                    print(f"   Response: {text[:200]}")
                    return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_funding_rates():
    """Test fetching funding rates (no auth required)."""
    print("\n2. Testing funding rates fetch...")

    url = f"{REST_URL}{FUNDINGS_PATH}"
    print(f"   URL: {url}")

    try:
        async with aiohttp.ClientSession() as session:
            # Fetch recent funding rates for BTC (market_id=0)
            params = {
                "market_id": 0,
                "count_back": 1,  # Get most recent
                "resolution": "1h"  # Hourly
            }
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"   ✅ Status: {response.status}")
                    print(f"   ✅ Response type: {type(data)}")

                    if isinstance(data, list) and len(data) > 0:
                        latest = data[0]
                        print(f"   ✅ Latest funding: {latest}")

                        # Try to extract rate
                        if 'rate' in latest:
                            rate = Decimal(str(latest['rate']))
                            print(f"   ✅ Funding rate: {rate} ({rate * 100:.4f}%)")
                        return True
                    else:
                        print(f"   ⚠️  Unexpected format: {data}")
                        return False
                else:
                    text = await response.text()
                    print(f"   ❌ Status: {response.status}")
                    print(f"   Response: {text[:200]}")
                    return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_market_details():
    """Test fetching market details (no auth required)."""
    print("\n3. Testing market details fetch...")

    url = f"{REST_URL}{ORDER_BOOK_DETAILS_PATH}"
    print(f"   URL: {url}")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"   ✅ Status: {response.status}")
                    print(f"   ✅ Response type: {type(data)}")

                    if isinstance(data, list):
                        print(f"   ✅ Found {len(data)} markets")

                        # Show first few markets
                        for i, market in enumerate(data[:3]):
                            symbol = market.get('symbol', 'Unknown')
                            market_id = market.get('market_id', 'Unknown')
                            print(f"      {i+1}. {symbol} (ID: {market_id})")
                        return True
                    else:
                        print(f"   ⚠️  Unexpected format: {data}")
                        return False
                else:
                    text = await response.text()
                    print(f"   ❌ Status: {response.status}")
                    print(f"   Response: {text[:200]}")
                    return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all tests."""
    results = []

    results.append(await test_order_books())
    results.append(await test_funding_rates())
    results.append(await test_market_details())

    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)

    passed = sum(results)
    total = len(results)

    tests = ["Order Books", "Funding Rates", "Market Details"]
    for test_name, result in zip(tests, results):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name:20} {status}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 ALL API TESTS PASSED!")
        print("Lighter API is accessible and returning data.")
        print("\nNext: Test with full connector imports.")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed.")
        print("Check Lighter API status or endpoint URLs.")

    return 0 if passed == total else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
