#!/usr/bin/env python3
"""
Standalone Lighter API test - NO Hummingbot imports.

Tests Lighter API directly to verify it's accessible and working.
This is the first step before testing the full connector.
"""

import asyncio
import sys
from decimal import Decimal
import aiohttp

# Lighter API endpoints (hardcoded to avoid importing)
REST_URL = "https://mainnet.zklighter.elliot.ai"
ORDER_BOOK_ORDERS_PATH = "/api/v1/orderBookOrders"  # Actual bids/asks (depth data)
ORDER_BOOK_PATH = "/api/v1/orderBooks"  # Metadata only
FUNDINGS_PATH = "/api/v1/fundings"
ORDER_BOOK_DETAILS_PATH = "/api/v1/orderBookDetails"

print("=" * 70)
print("LIGHTER API STANDALONE TEST")
print("=" * 70)
print(f"\nAPI Base: {REST_URL}")
print("\nThis tests Lighter's API without any Hummingbot code.")
print("No wallet or authentication needed - all read-only.\n")


async def test_order_books():
    """Test: Can we fetch order book data?"""
    print("1. Testing Order Book API...")
    url = f"{REST_URL}{ORDER_BOOK_ORDERS_PATH}?market_id=0&limit=100"
    print(f"   GET {url}")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                print(f"   Status: {response.status}")

                if response.status == 200:
                    data = await response.json()

                    # Lighter wraps all responses in envelope
                    # Check structure (bids/asks are at top level of envelope)
                    has_bids = 'bids' in data
                    has_asks = 'asks' in data

                    if has_bids and has_asks:
                        print(f"   ✅ Order book received")
                        print(f"      Bids: {len(data['bids'])}, Asks: {len(data['asks'])}")

                        if data['bids']:
                            print(f"      Best bid: {data['bids'][0]}")
                        if data['asks']:
                            print(f"      Best ask: {data['asks'][0]}")
                        return True
                    else:
                        print(f"   ⚠️  Missing bids/asks. Keys: {list(data.keys())}")
                        print(f"      Note: This endpoint may return metadata, not depth data")
                        return False
                else:
                    text = await response.text()
                    print(f"   ❌ HTTP {response.status}")
                    print(f"      {text[:200]}")
                    return False

    except asyncio.TimeoutError:
        print(f"   ❌ Timeout")
        return False
    except Exception as e:
        print(f"   ❌ Error: {type(e).__name__}: {e}")
        return False


async def test_funding_rates():
    """Test: Can we fetch funding rate data?"""
    print("\n2. Testing Funding Rates API...")
    url = f"{REST_URL}{FUNDINGS_PATH}"
    params = {
        "market_id": 0,
        "resolution": "1h",
        "start_timestamp": 0,
        "end_timestamp": 5000000000000,
        "count_back": 1
    }
    print(f"   GET {url}?market_id=0&resolution=1h&count_back=1")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as response:
                print(f"   Status: {response.status}")

                if response.status == 200:
                    data = await response.json()

                    # Extract from envelope: {"code": 200, "fundings": [...]}
                    fundings = data.get('fundings', [])

                    if fundings and len(fundings) > 0:
                        latest = fundings[0]
                        print(f"   ✅ Funding data received")
                        print(f"      Latest: {latest}")

                        if 'rate' in latest:
                            rate = Decimal(str(latest['rate']))
                            pct = rate * Decimal('100')
                            print(f"      Rate: {rate} ({pct:.4f}%)")
                        return True
                    else:
                        print(f"   ⚠️  No fundings in response. Keys: {list(data.keys())}")
                        return False
                else:
                    text = await response.text()
                    print(f"   ❌ HTTP {response.status}")
                    print(f"      {text[:200]}")
                    return False

    except asyncio.TimeoutError:
        print(f"   ❌ Timeout")
        return False
    except Exception as e:
        print(f"   ❌ Error: {type(e).__name__}: {e}")
        return False


async def test_market_details():
    """Test: Can we fetch market metadata?"""
    print("\n3. Testing Market Details API...")
    url = f"{REST_URL}{ORDER_BOOK_DETAILS_PATH}"
    print(f"   GET {url}")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                print(f"   Status: {response.status}")

                if response.status == 200:
                    data = await response.json()

                    # Extract from envelope: {"code": 200, "order_book_details": [...]}
                    markets = data.get('order_book_details', [])

                    if markets and isinstance(markets, list):
                        print(f"   ✅ Market details received")
                        print(f"      Markets: {len(markets)}")

                        # Show first 3 markets
                        for i, market in enumerate(markets[:3]):
                            symbol = market.get('symbol', '?')
                            mid = market.get('market_id', '?')
                            mark = market.get('mark_price', market.get('markPx', '?'))
                            print(f"      {i+1}. {symbol} (ID {mid}) - Mark: ${mark}")
                        return True
                    else:
                        print(f"   ⚠️  No order_book_details in response. Keys: {list(data.keys())}")
                        return False
                else:
                    text = await response.text()
                    print(f"   ❌ HTTP {response.status}")
                    print(f"      {text[:200]}")
                    return False

    except asyncio.TimeoutError:
        print(f"   ❌ Timeout")
        return False
    except Exception as e:
        print(f"   ❌ Error: {type(e).__name__}: {e}")
        return False


async def main():
    results = []

    results.append(await test_order_books())
    results.append(await test_funding_rates())
    results.append(await test_market_details())

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)

    tests = ["Order Books", "Funding Rates", "Market Details"]
    passed = 0

    for test_name, result in zip(tests, results):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name:20} {status}")
        if result:
            passed += 1

    print(f"\nResult: {passed}/{len(results)} tests passed")

    if passed == len(results):
        print("\n🎉 SUCCESS! Lighter API is accessible and working!")
        print("\nWhat this means:")
        print("  ✅ Lighter's API is online and responding")
        print("  ✅ We can fetch market data without auth")
        print("  ✅ Data format looks correct for our connector")
        print("\nNext step: Test full connector with Hummingbot imports")
    else:
        print(f"\n⚠️  {len(results) - passed} test(s) failed")
        print("This might indicate:")
        print("  - Lighter API is down")
        print("  - Endpoint URLs changed")
        print("  - Network connectivity issues")

    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
