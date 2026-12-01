"""
Step 2 checkpoint: test every helper function ON ITS OWN.

None of these tests calls the OpenAI API (no cost, no key needed).
For parse_api_response() we build a FAKE response object that has the same
shape as a real one (response.choices[0].message.content).

Run with:  python test_helpers.py
"""

from types import SimpleNamespace

from product_generator_refactored import (
    Product,
    load_json_file,
    extract_product_list,
    validate_product_data,
    create_product_prompt,
    parse_api_response,
    format_output,
    setup_logging,
)

# Step 7: the program now uses logging instead of print(). Without this line
# the error messages would not be shown. log_dir=None -> console only, no log file.
setup_logging(log_dir=None)


def fake_response(content):
    """Build an object that looks like an OpenAI response: .choices[0].message.content"""
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# -----------------------------------------------------------------------------
section("1) load_json_file() - valid file")
data = load_json_file("data/products.json")
print(f"OK: loaded {len(data['products'])} products")

section("2) load_json_file() - missing file (error message expected)")
try:
    load_json_file("data/does_not_exist.json")
except FileNotFoundError:
    print("-> OK: FileNotFoundError was shown and re-raised")

section("3) load_json_file() - malformed JSON (error message expected)")
try:
    load_json_file("data/malformed.json")
except Exception as e:  # json.JSONDecodeError
    print(f"-> OK: {type(e).__name__} was shown and re-raised")

# -----------------------------------------------------------------------------
section("4) extract_product_list() - missing 'products' key (error expected)")
try:
    extract_product_list({"items": []}, "fake_file.json")
except KeyError:
    print("-> OK: missing key is no longer silent")

# -----------------------------------------------------------------------------
section("5) validate_product_data() - valid product")
product = validate_product_data({"id": "T1", "name": "Test Product",
                                 "category": "Test", "price": 99.99})
print(f"OK: {product}")

section("6) validate_product_data() - every product in invalid_products.json")
raw = extract_product_list(load_json_file("data/invalid_products.json"),
                           "data/invalid_products.json")
valid = [p for p in (validate_product_data(item) for item in raw) if p is not None]
print(f"\n-> {len(valid)} of {len(raw)} products valid (expected: 1 of 4)")

# -----------------------------------------------------------------------------
section("7) create_product_prompt()")
print(create_product_prompt(product))  # product from test 5 has no features

section("8) parse_api_response() - normal + empty response")
print(f"Normal: {parse_api_response(fake_response('  A great product.  '))!r}")
try:
    parse_api_response(fake_response(None))
except ValueError as e:
    print(f"-> OK: empty response detected: {e}")

section("9) format_output()")
print(format_output(product, "A great product."))

print("\nAll helper tests finished.")
