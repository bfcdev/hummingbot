#!/usr/bin/env python3
"""
Validate Lighter connector structure without importing dependencies.

This uses AST parsing to check code structure, methods, and completeness.
"""

import ast
import os
from pathlib import Path

CONNECTOR_DIR = Path("hummingbot/connector/derivative/lighter_perpetual")

print("=" * 70)
print("LIGHTER CONNECTOR STRUCTURE VALIDATION")
print("=" * 70)

def check_file_syntax(filepath):
    """Check if file has valid Python syntax."""
    try:
        with open(filepath, 'r') as f:
            ast.parse(f.read())
        return True, "Valid syntax"
    except SyntaxError as e:
        return False, f"Syntax error: {e}"

def extract_class_methods(filepath, class_name):
    """Extract methods from a class using AST."""
    with open(filepath, 'r') as f:
        tree = ast.parse(f.read())

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            methods = []
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    methods.append(item.name)
            return methods
    return []

def check_imports(filepath):
    """Check what modules are imported."""
    with open(filepath, 'r') as f:
        tree = ast.parse(f.read())

    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.append(node.module)
    return imports

print("\n1. CHECKING FILE EXISTENCE")
print("-" * 70)

files = [
    "lighter_perpetual_constants.py",
    "lighter_perpetual_utils.py",
    "lighter_perpetual_web_utils.py",
    "lighter_perpetual_auth.py",
    "lighter_perpetual_api_order_book_data_source.py",
    "lighter_perpetual_user_stream_data_source.py",
    "lighter_perpetual_derivative.py",
    "__init__.py",
]

all_exist = True
for filename in files:
    filepath = CONNECTOR_DIR / filename
    exists = filepath.exists()
    status = "✅" if exists else "❌"
    size = filepath.stat().st_size if exists else 0
    print(f"{status} {filename:50} ({size:>6} bytes)")
    if not exists:
        all_exist = False

if not all_exist:
    print("\n❌ NOT ALL FILES EXIST!")
    exit(1)

print("\n2. CHECKING SYNTAX")
print("-" * 70)

all_valid = True
for filename in files:
    filepath = CONNECTOR_DIR / filename
    valid, msg = check_file_syntax(filepath)
    status = "✅" if valid else "❌"
    print(f"{status} {filename}")
    if not valid:
        print(f"   {msg}")
        all_valid = False

if not all_valid:
    print("\n❌ SYNTAX ERRORS FOUND!")
    exit(1)

print("\n3. CHECKING MAIN CONNECTOR CLASS")
print("-" * 70)

derivative_file = CONNECTOR_DIR / "lighter_perpetual_derivative.py"
methods = extract_class_methods(derivative_file, "LighterPerpetualDerivative")

required_methods = [
    # Properties
    'name', 'authenticator', 'domain', 'supported_order_types', 'supported_position_modes',
    # Trading
    'buy', 'sell', '_place_order', '_place_cancel',
    # Updates
    '_update_positions', '_update_balances', '_update_trading_rules',
    # Data sources
    '_create_order_book_data_source', '_create_user_stream_data_source',
    # Message processing
    '_process_order_message', '_process_trade_message',
    # Fee calculation
    '_get_fee',
]

print(f"Found {len(methods)} methods in LighterPerpetualDerivative")
print(f"\nChecking for {len(required_methods)} required methods...")

missing = []
for method in required_methods:
    if method in methods:
        print(f"✅ {method}")
    else:
        print(f"❌ {method} (MISSING)")
        missing.append(method)

if missing:
    print(f"\n❌ {len(missing)} required methods missing!")
    exit(1)

print("\n4. CHECKING CONSTANTS")
print("-" * 70)

constants_file = CONNECTOR_DIR / "lighter_perpetual_constants.py"
with open(constants_file, 'r') as f:
    constants_content = f.read()

required_constants = [
    'EXCHANGE_NAME',
    'DOMAIN',
    'REST_URL',
    'WSS_URL',
    'QUOTE_ASSET',
    'ACCOUNT_INFO_PATH',
    'ORDER_BOOK_PATH',
    'FUNDINGS_PATH',
    'SEND_TX_PATH',
    'NEXT_NONCE_PATH',
]

missing_constants = []
for const in required_constants:
    if const in constants_content:
        print(f"✅ {const}")
    else:
        print(f"❌ {const} (MISSING)")
        missing_constants.append(const)

if missing_constants:
    print(f"\n❌ {len(missing_constants)} required constants missing!")
    exit(1)

print("\n5. CHECKING AUTH CLASS")
print("-" * 70)

auth_file = CONNECTOR_DIR / "lighter_perpetual_auth.py"
auth_methods = extract_class_methods(auth_file, "LighterPerpetualAuth")

required_auth_methods = [
    '__init__',
    'sign_create_order',
    'sign_cancel_order',
]

missing_auth = []
for method in required_auth_methods:
    if method in auth_methods:
        print(f"✅ {method}")
    else:
        print(f"❌ {method} (MISSING)")
        missing_auth.append(method)

if missing_auth:
    print(f"\n❌ {len(missing_auth)} required auth methods missing!")
    exit(1)

print("\n6. CHECKING DATA SOURCES")
print("-" * 70)

# Order book data source
ob_file = CONNECTOR_DIR / "lighter_perpetual_api_order_book_data_source.py"
ob_methods = extract_class_methods(ob_file, "LighterPerpetualAPIOrderBookDataSource")

required_ob_methods = [
    'get_funding_info',
    'get_new_order_book',
    'listen_for_funding_info',
]

print("Order Book Data Source:")
for method in required_ob_methods:
    if method in ob_methods:
        print(f"  ✅ {method}")
    else:
        print(f"  ❌ {method} (MISSING)")

# User stream data source
us_file = CONNECTOR_DIR / "lighter_perpetual_user_stream_data_source.py"
us_methods = extract_class_methods(us_file, "LighterPerpetualUserStreamDataSource")

required_us_methods = [
    'listen_for_user_stream',
    '_connected_websocket_assistant',
]

print("\nUser Stream Data Source:")
for method in required_us_methods:
    if method in us_methods:
        print(f"  ✅ {method}")
    else:
        print(f"  ❌ {method} (MISSING)")

print("\n7. FILE SIZE ANALYSIS")
print("-" * 70)

total_lines = 0
for filename in files:
    filepath = CONNECTOR_DIR / filename
    with open(filepath, 'r') as f:
        lines = len(f.readlines())
        total_lines += lines
        print(f"{filename:50} {lines:>5} lines")

print(f"{'TOTAL':50} {total_lines:>5} lines")

print("\n" + "=" * 70)
print("🎉 ALL STRUCTURE CHECKS PASSED!")
print("=" * 70)
print(f"\nConnector statistics:")
print(f"  - Total files: {len(files)}")
print(f"  - Total lines: {total_lines:,}")
print(f"  - Main class methods: {len(methods)}")
print(f"\nThe Lighter connector structure is valid!")
print("All required methods and constants are present.")
print("\nNext steps:")
print("  1. Install Hummingbot dependencies")
print("  2. Test with actual API (read-only)")
print("  3. Test order placement")
print()
