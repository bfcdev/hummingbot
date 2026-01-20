#!/usr/bin/env python3
"""
Test that Lighter connector is recognized by Hummingbot.

This verifies:
1. Connector can be imported
2. Hummingbot auto-discovers it
3. Configuration is properly set up
"""

import sys
from pathlib import Path

print("=" * 70)
print("LIGHTER CONNECTOR REGISTRATION TEST")
print("=" * 70)

print("\n1. Testing direct import...")
try:
    from hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_derivative import LighterPerpetualDerivative
    print("✅ Direct import successful")
except ImportError as e:
    print(f"❌ Import failed: {e}")
    sys.exit(1)

print("\n2. Testing Hummingbot connector discovery...")
try:
    from hummingbot.client.settings import AllConnectorSettings

    # Force recreation of connector settings
    settings = AllConnectorSettings.create_connector_settings()

    if "lighter_perpetual" in settings:
        print("✅ Lighter connector discovered by Hummingbot!")

        lighter_settings = settings["lighter_perpetual"]
        print(f"\n   Connector Details:")
        print(f"   - Name: {lighter_settings.name}")
        print(f"   - Type: {lighter_settings.type}")
        print(f"   - Example pair: {lighter_settings.example_pair}")
        print(f"   - Centralized: {lighter_settings.centralised}")
        print(f"   - Has config keys: {lighter_settings.config_keys is not None}")

        if lighter_settings.config_keys:
            print(f"\n   Required Config Fields:")
            # Get the config model fields
            for field_name in lighter_settings.config_keys.model_fields.keys():
                if not field_name.startswith('_'):
                    print(f"   - {field_name}")
    else:
        print("❌ Lighter connector NOT found in Hummingbot settings")
        print(f"\nAvailable derivative connectors:")
        for name, setting in settings.items():
            if "derivative" in str(setting.type).lower() or "perp" in str(setting.type).lower():
                print(f"   - {name}")
        sys.exit(1)

except Exception as e:
    print(f"❌ Discovery test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n3. Testing testnet domain...")
if "lighter_perpetual_testnet" in settings:
    print("✅ Testnet domain also discovered")
    testnet = settings["lighter_perpetual_testnet"]
    print(f"   - Parent: {testnet.parent_name}")
    print(f"   - Is sub-domain: {testnet.is_sub_domain}")
else:
    print("⚠️  Testnet domain not found (may be optional)")

print("\n4. Testing connector instantiation...")
try:
    connector = LighterPerpetualDerivative(
        lighter_perpetual_api_key="0x" + "0" * 64,
        lighter_perpetual_account_index=0,
        lighter_perpetual_api_key_index=0,
        trading_pairs=["BTC-USD"],
        trading_required=False,
        domain="lighter_perpetual"
    )
    print("✅ Connector instantiation successful")
    print(f"   - Name: {connector.name}")
    print(f"   - Domain: {connector.domain}")
    print(f"   - Supported order types: {connector.supported_order_types()}")
except Exception as e:
    print(f"❌ Instantiation failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 70)
print("🎉 ALL REGISTRATION TESTS PASSED!")
print("=" * 70)
print("\nThe Lighter connector is properly integrated with Hummingbot.")
print("You can now use it in strategies and via the Hummingbot CLI.")
print()
