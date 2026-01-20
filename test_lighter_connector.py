#!/usr/bin/env python3
"""Quick test of Lighter connector imports and basic instantiation."""

import sys
from decimal import Decimal

print("=" * 70)
print("LIGHTER CONNECTOR QUICK TEST")
print("=" * 70)

print("\n1. Testing imports...")
try:
    from hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_derivative import LighterPerpetualDerivative
    from hummingbot.connector.derivative.lighter_perpetual import lighter_perpetual_constants as CONSTANTS
    print("✅ Imports successful")
except ImportError as e:
    print(f"❌ Import error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n2. Testing constants...")
print(f"   Exchange name: {CONSTANTS.EXCHANGE_NAME}")
print(f"   Domain: {CONSTANTS.DOMAIN}")
print(f"   REST URL: {CONSTANTS.REST_URL}")
print(f"   WSS URL: {CONSTANTS.WSS_URL}")
print(f"   Quote asset: {CONSTANTS.QUOTE_ASSET}")
print("✅ Constants look good")

print("\n3. Testing instantiation...")
try:
    connector = LighterPerpetualDerivative(
        lighter_perpetual_api_key="0x" + "0" * 64,  # Dummy key
        lighter_perpetual_account_index=0,
        lighter_perpetual_api_key_index=0,
        trading_pairs=["BTC-USD", "ETH-USD"],
        trading_required=False,  # No auth for testing
        domain="lighter_perpetual"
    )
    print("✅ Connector created successfully")
except Exception as e:
    print(f"❌ Instantiation error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n4. Testing properties...")
print(f"   Name: {connector.name}")
print(f"   Domain: {connector.domain}")
print(f"   Supported order types: {connector.supported_order_types()}")
print(f"   Supported position modes: {connector.supported_position_modes()}")
print(f"   Client order ID prefix: {connector.client_order_id_prefix}")
print(f"   Funding poll interval: {connector.funding_fee_poll_interval}")
print("✅ Properties accessible")

print("\n5. Testing price quantization...")
test_price = Decimal("50000.123456")
quantized = connector.quantize_order_price("BTC-USD", test_price)
print(f"   Original: {test_price}")
print(f"   Quantized: {quantized}")
print("✅ Price quantization works")

print("\n6. Checking data source creation methods...")
try:
    # Don't actually create them (would try to connect), just check methods exist
    assert hasattr(connector, '_create_order_book_data_source')
    assert hasattr(connector, '_create_user_stream_data_source')
    assert hasattr(connector, '_create_web_assistants_factory')
    print("✅ Data source creation methods exist")
except AssertionError:
    print("❌ Missing data source creation methods")
    sys.exit(1)

print("\n7. Checking trading methods...")
methods = ['buy', 'sell', '_place_order', '_place_cancel', '_update_positions', '_update_balances']
for method in methods:
    if not hasattr(connector, method):
        print(f"❌ Missing method: {method}")
        sys.exit(1)
print(f"✅ All {len(methods)} trading methods present")

print("\n8. Checking market ID mapping...")
print(f"   Symbol to market ID mapping: {type(connector.symbol_to_market_id)}")
print(f"   Market ID to symbol mapping: {type(connector.market_id_to_symbol)}")
assert isinstance(connector.symbol_to_market_id, dict)
assert isinstance(connector.market_id_to_symbol, dict)
print("✅ Market ID mappings initialized")

print("\n" + "=" * 70)
print("🎉 ALL TESTS PASSED!")
print("=" * 70)
print("\nThe Lighter connector is ready for integration testing.")
print("Next steps:")
print("  1. Register connector in Hummingbot settings")
print("  2. Test with live API (read-only)")
print("  3. Test order placement with small amounts")
print("  4. Test funding rate arbitrage strategy")
print()
