"""
Error demos: each case triggers ONE expected failure, so you can see that every
error shows WHAT / WHERE / WHY.

Run:  python error_demo.py | tee error_demo_output.txt
"""
from openai import OpenAI

import product_generator_refactored as pg


def run_case(title, action):
    print("\n" + "=" * 70)
    print(f"CASE: {title}")
    print("=" * 70)
    try:
        action()
        print("  (no error was raised)")
    except Exception as error:
        print(f"  -> caught {type(error).__name__}; the message above shows WHERE it happened")


def wrong_key_call():
    client = OpenAI(api_key="sk-this-is-not-a-real-key", max_retries=0, timeout=15)
    pg.call_vision_api(client, "hi", "YWJj", "image/jpeg")


def no_network_call():
    # nothing listens on this address, so the connection fails
    client = OpenAI(api_key="sk-demo", base_url="http://127.0.0.1:9/v1", max_retries=0, timeout=5)
    pg.call_vision_api(client, "hi", "YWJj", "image/jpeg", max_retries=2)


run_case("1. Missing image file", lambda: pg.encode_image("product_images/missing.jpg"))
run_case("2. Missing image folder", lambda: pg.find_images("no_such_folder"))
run_case("3. Invalid JSON from the model",
         lambda: pg.parse_listing_json('{"product_name": "Shirt", "category": "Clothing",}'))
run_case("4. Invalid listing data (Pydantic)",
         lambda: pg.validate_listing(
             {"product_name": "", "description": "short", "category": "Clothing", "keywords": []}, "demo.jpg"))
run_case("5. API error (wrong API key)", wrong_key_call)
run_case("6. Network error (no connection, with retry)", no_network_call)
