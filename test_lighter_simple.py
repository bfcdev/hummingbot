#!/usr/bin/env python3
"""
Simple test: just verify our connector files exist and have valid syntax.
Doesn't require Hummingbot dependencies to be installed.
"""

import sys
from pathlib import Path

print("=" * 70)
print("LIGHTER CONNECTOR - SIMPLE VALIDATION")
print("=" * 70)

connector_path = Path("hummingbot/connector/derivative/lighter_perpetual")

print("\n1. Checking connector directory...")
if connector_path.exists():
    print(f"✅ Connector directory exists: {connector_path}")
else:
    print(f"❌ Connector directory NOT found: {connector_path}")
    sys.exit(1)

print("\n2. Checking required files...")
required_files = [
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
for filename in required_files:
    filepath = connector_path / filename
    if filepath.exists():
        size = filepath.stat().st_size
        print(f"   ✅ {filename:50} ({size:>7} bytes)")
    else:
        print(f"   ❌ {filename:50} (MISSING)")
        all_exist = False

if not all_exist:
    print("\n❌ Some files are missing!")
    sys.exit(1)

print("\n3. Checking Python syntax...")
import py_compile

errors = []
for filename in required_files:
    filepath = connector_path / filename
    try:
        py_compile.compile(str(filepath), doraise=True)
        print(f"   ✅ {filename}")
    except py_compile.PyCompileError as e:
        print(f"   ❌ {filename}: {e}")
        errors.append(filename)

if errors:
    print(f"\n❌ {len(errors)} file(s) have syntax errors!")
    sys.exit(1)

print("\n4. Checking utils.py has required attributes...")
utils_path = connector_path / "lighter_perpetual_utils.py"
with open(utils_path, 'r') as f:
    utils_content = f.read()

required_attrs = ["DEFAULT_FEES", "CENTRALIZED", "EXAMPLE_PAIR", "KEYS"]
missing_attrs = []

for attr in required_attrs:
    if attr in utils_content:
        print(f"   ✅ {attr}")
    else:
        print(f"   ❌ {attr} (MISSING)")
        missing_attrs.append(attr)

if missing_attrs:
    print(f"\n❌ Missing {len(missing_attrs)} required attribute(s) in utils.py!")
    sys.exit(1)

print("\n" + "=" * 70)
print("🎉 ALL SIMPLE VALIDATION TESTS PASSED!")
print("=" * 70)
print("\nConnector files are in place with valid syntax.")
print("Next: Install Hummingbot dependencies to test full integration.")
print("\nRun: pip3 install -e .")
print()
