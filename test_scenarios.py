"""Step 5: run every scenario and show the error messages (no silent failures)."""
from openai_wrapper import OpenAIWrapper
from product_generator_refactored import (
    main, load_json_file, generate_description, validate_product_data,
)


def run(title, func):
    print("\n" + "=" * 60)
    print(f"TEST: {title}")
    print("=" * 60)
    try:
        func()
        print("RESULT: ran successfully")
    except Exception as e:
        print(f"RESULT: stopped loudly with {type(e).__name__} (as expected)")


sample = validate_product_data(load_json_file("products.json")["products"][0])

run("1. Valid file (products.json)", lambda: main("products.json", "results.json"))
run("2. Missing file", lambda: main("missing.json", "results_missing.json"))
run("3. Malformed JSON", lambda: main("malformed.json", "results_malformed.json"))
run("4. Invalid product data", lambda: main("invalid_products.json", "results_invalid.json"))
run("5. API error (wrong key)",
    lambda: generate_description(sample, OpenAIWrapper(api_key="wrong-key-for-testing")))
run("6. Network error, retries 3 times (no server)",
    lambda: generate_description(sample, OpenAIWrapper(base_url="http://127.0.0.1:9")))