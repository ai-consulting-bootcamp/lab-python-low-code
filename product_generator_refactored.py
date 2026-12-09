"""
product_generator_refactored.py - my M1.05 product listing generator, being refactored in Lab M2.02.

Progress:
    Step 3 (done): helper functions, Pydantic validation, constants instead of hardcoded values.
    Step 4 (done): small functions with one job each, client passed as a parameter, main().
    Step 5 (done): every error shows WHAT went wrong, WHERE (function, line, product/file) and WHAT TO DO.

Changes from the original (product_generator.py) are marked "# Step 3:", "# Step 4:" and "# Step 5:".

Run:   python product_generator_refactored.py                   (products.json; downloads it the first time)
       python product_generator_refactored.py my_products.json  (any other products file)
Tests: python test_helpers.py                                   (free, no API calls)

Exit codes: 0 = every product worked, 1 = the run stopped, 2 = finished but some products failed.
"""

import argparse
import base64
import inspect
import json
import os
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace
from typing import Optional, Union

import pandas as pd
from dotenv import load_dotenv
from openai import (APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError,
                    OpenAI, OpenAIError, RateLimitError)
from pydantic import BaseModel, Field, ValidationError

# =====================================================================================
# Step 3: CONSTANTS - all the values that were hardcoded inside my code, in one place
# =====================================================================================
N_PRODUCTS = 20                                         # was line 34
DATASET_NAME = "ashraq/fashion-product-images-small"    # was line 37
IMAGES_DIR = Path("product_images")                     # was line 43
MODEL = "gpt-4o-mini"                                   # was line 213
MAX_TOKENS = 800                                        # was line 267
TEMPERATURE = 0.7                                       # was line 231
MAX_RETRIES = 3                                         # was line 231
DELAY_BETWEEN_CALLS = 0.5                               # was line 315
JSON_OUTPUT = "generated_listings.json"                 # was line 328
CSV_OUTPUT = "generated_listings.csv"                   # was line 328
SHOW_DEMO = False                                       # Step 4: True = also print the notebook demo
THIS_FILE = Path(__file__).resolve()                    # Step 5: used to find the line where an error happened
PRODUCTS_FILE = "products.json"                         # Step 5: products are saved here after the first download
PROMPT_MUST_CONTAIN = ["60 characters", "150-200 words", "5-7 items", "10-15",
                       '"title"', '"description"', '"features"', '"keywords"']


# =====================================================================================
# Step 3: DATA MODELS (Pydantic) - check the data instead of trusting it
# =====================================================================================
class Product(BaseModel):
    """One product. Before Step 3, a product without "name" crashed on line 238 with KeyError."""
    id: Union[int, str]                    # the dataset uses numbers, my test product uses text
    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    colour: Optional[str] = None
    gender: Optional[str] = None
    season: Optional[str] = None
    usage: Optional[str] = None
    additional_info: Optional[str] = None
    image_path: Optional[str] = None


class Listing(BaseModel):
    """The listing the model must send back. Before Step 3, I only checked that the keys existed,
    so "features": "abc" went into my CSV as "a | b | c"."""
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    features: list[str] = Field(min_length=1)
    keywords: str = Field(min_length=1)


# =====================================================================================
# Step 5: ERROR REPORTING - one format for every error: WHAT, WHERE, WHAT TO DO
# =====================================================================================
def find_error_origin(error: BaseException, fallback: tuple[str, int]) -> tuple[str, int]:
    """Return (function name, line number) of the line in THIS file where the error happened.

    The traceback also has lines inside libraries (json, openai, ...); I skip those, so the
    answer always points at my own code. An error I create myself with ValueError(...) has
    no traceback yet, so then I use the fallback: the place that reported it.
    """
    my_frames = [frame for frame in traceback.extract_tb(error.__traceback__)
                 if Path(frame.filename).resolve() == THIS_FILE]
    if my_frames:
        return my_frames[-1].name, my_frames[-1].lineno
    return fallback


def format_error(error: BaseException, location: str, suggestion: str,
                 fallback: tuple[str, int] = ("unknown", 0)) -> str:
    """Build the error block in the format from the lab instructions (+ the line of code)."""
    function_name, line = find_error_origin(error, fallback)
    if isinstance(error, ValidationError):  # the field list goes in the location; keep this short
        message = f"{error.error_count()} invalid field(s) in {error.title}"
    else:
        message = str(error)
    return (f"ERROR in {function_name}(): {type(error).__name__}\n"
            f"  Location: {location}\n"
            f"  Code: {THIS_FILE.name}, line {line}\n"
            f"  Message: {message}\n"
            f"  Suggestion: {suggestion}")


def report_error(error: BaseException, location: str, suggestion: str) -> None:
    """Print the error block. Every except block in this file calls this - nothing fails silently."""
    caller = inspect.currentframe().f_back  # the function that called report_error()
    print(format_error(error, location, suggestion, fallback=(caller.f_code.co_name, caller.f_lineno)))


def describe_validation_errors(error: ValidationError) -> str:
    """Turn a Pydantic error into one line per field, e.g. '    - name: Field required'."""
    return "\n".join(f"    - {'.'.join(str(part) for part in item['loc']) or '(whole item)'}: {item['msg']}"
                     for item in error.errors())


# =====================================================================================
# Step 3: HELPER FUNCTIONS - one job each, no API calls, so I can test them for free
# =====================================================================================
def validate_product_data(product_dict: dict) -> Product:
    """Check one product with Pydantic. Raises ValidationError if a field is missing or wrong."""
    return Product.model_validate(product_dict)


def show_product(product: Product) -> None:
    """Print one product. Replaces the 4 copy-pasted 'sample = products[N]' blocks (lines 69-83)."""
    print(product.model_dump())


def load_json_file(file_path: str) -> object:
    """Step 5: load and parse a JSON file. Shows WHERE it fails: the file path, or line + column."""
    try:
        with open(file_path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        report_error(e, f"File '{file_path}' not found (current directory: {os.getcwd()})",
                     "Check that the file path is correct and the file exists")
        raise
    except PermissionError as e:
        report_error(e, f"File '{file_path}'", "Close any program that has the file open, then try again")
        raise
    except json.JSONDecodeError as e:
        report_error(e, f"File '{file_path}', line {e.lineno}, column {e.colno}",
                     f"Check the JSON syntax at line {e.lineno} (missing comma, quote or bracket?)")
        raise


def encode_image_to_base64(image_path: str) -> str:
    """Read an image file and return it as base64 text. (Same as before.)"""
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode("utf-8")


def image_to_data_url(image_path: Optional[str]) -> str:
    """Turn an image file into a data URL the vision API accepts."""
    if not image_path:  # Step 5: a clear message instead of "TypeError: expected str, not NoneType"
        raise ValueError("this product has no image_path")
    return f"data:image/jpeg;base64,{encode_image_to_base64(image_path)}"


def create_product_listing_prompt(product: Product) -> str:
    """Create the prompt for one product.

    Step 3: takes the whole product instead of 7 separate arguments, so callers don't have to
    unpack the product field by field (that was repeated on lines 172-179 and 240-247).
    The prompt text itself is unchanged.
    """
    details = {
        "Name": product.name,
        "Category": product.category,
        "Colour": product.colour,
        "Target customer": product.gender,
        "Season": product.season,
        "Usage": product.usage,
        "Additional Info": product.additional_info,
    }
    product_info = "\n".join(f"- {label}: {value}" for label, value in details.items() if value)

    prompt = f"""You are an expert e-commerce copywriter. Analyze the product image and create a compelling product listing.

Product Information:
{product_info}

Please create a professional product listing that includes:

1. **Product Title** (catchy, SEO-friendly, 60 characters max)
2. **Product Description** (detailed, 150-200 words)
   - Highlight key features and benefits
   - Use persuasive language
   - Include relevant details visible in the image
3. **Key Features** (bullet points, 5-7 items)
4. **SEO Keywords** (comma-separated, 10-15 relevant keywords)

Do not mention a price, discounts or availability - that information is not provided.

Format your response as JSON with the following structure:
{{
    "title": "Product title here",
    "description": "Full description here",
    "features": ["Feature 1", "Feature 2", ...],
    "keywords": "keyword1, keyword2, ..."
}}

Be specific about what you see in the image. Mention colors, materials, design elements, and any distinctive features."""

    return prompt


def check_prompt(prompt: str, product: Product) -> list[str]:
    """Return what is missing from the prompt (empty list = all good).
    Replaces the check I wrote twice in cells 10 and 11."""
    required = [product.name, product.category] + PROMPT_MUST_CONTAIN
    return [item for item in required if item not in prompt]


def print_prompt_check(prompt: str, product: Product) -> None:
    """Print the prompt and the result of check_prompt()."""
    print("=" * 50)
    print("PROMPT TEMPLATE")
    print("=" * 50)
    print(prompt)
    missing = check_prompt(prompt, product)
    print("\n✓ Prompt contains all product info and instructions" if not missing else f"\n⚠ Missing from prompt: {missing}")


def parse_api_response(response) -> str:
    """Get the message text out of the API response.
    Before Step 3, an empty message (None) crashed later with AttributeError: 'NoneType' ... 'strip'."""
    content = response.choices[0].message.content
    if not content:
        raise ValueError("API returned an empty message")
    return content


def parse_listing_json(text: str) -> dict:
    """Parse the model's reply into a dict. Strips markdown code fences if present.

    Step 3: checks the reply with the Listing model. A JSON list or a wrong type now raises
    ValidationError (a kind of ValueError) instead of AttributeError, so my existing
    'except (json.JSONDecodeError, ValueError)' catches it and the batch keeps going.
    """
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    data = json.loads(cleaned)
    return Listing.model_validate(data).model_dump()


def format_output(product: Product, model: str, listing: dict, tokens: int, attempts: int) -> dict:
    """Build the result for a product that worked. (Was built inline on line 274.)"""
    return {"id": product.id, "name": product.name, "model": model, "status": "success",
            "listing": listing, "tokens": tokens, "attempts": attempts}


def format_failure(product: Product, model: str, error: str, raw_response: Optional[str] = None) -> dict:
    """Build the result for a product that failed. (Was copy-pasted on lines 250, 273, 283 and 288.)"""
    result = {"id": product.id, "name": product.name, "model": model, "status": "error", "error": error}
    if raw_response is not None:
        result["raw_response"] = raw_response
    return result


def results_to_csv_rows(results: list[dict]) -> list[dict]:
    """One flat row per successful listing, for the CSV. (Was inside save_results.)"""
    return [{
        "id": r["id"],
        "name": r["name"],
        "title": r["listing"]["title"],
        "description": r["listing"]["description"],
        "features": " | ".join(r["listing"]["features"]),
        "keywords": r["listing"]["keywords"],
        "tokens": r["tokens"],
    } for r in results if r["status"] == "success"]


# =====================================================================================
# Step 3: HELPER CHECKS - test each helper on its own, with made-up data and no API call.
# They run first, so a broken helper stops the script before I pay for any API call.
# (In Step 4 these move to their own test file.)
# =====================================================================================
def check_helpers() -> None:
    good = {"id": "TEST1", "name": "Test Shirt", "category": "Apparel > Topwear > Shirts", "colour": "Blue"}

    # validate_product_data: good product passes, missing name and empty category are caught
    assert validate_product_data(good).name == "Test Shirt"
    for bad in ({"id": "TEST2", "category": "Shoes"}, {"id": "TEST3", "name": "Mug", "category": ""}):
        try:
            validate_product_data(bad)
            raise AssertionError(f"bad product was accepted: {bad}")
        except ValidationError:
            pass

    # create_product_listing_prompt + check_prompt: the prompt has everything
    test_product = validate_product_data(good)
    assert check_prompt(create_product_listing_prompt(test_product), test_product) == []

    # parse_listing_json: good reply, fenced reply, and the 3 bad replies from my Step 2 checklist
    reply = '{"title": "T", "description": "D", "features": ["A", "B"], "keywords": "k1, k2"}'
    assert parse_listing_json(reply)["features"] == ["A", "B"]
    assert parse_listing_json("```json\n" + reply + "\n```")["title"] == "T"
    for bad_reply in ('[1, 2]',                                                                   # a list
                      '{"title": "T", "description": "D", "features": "abc", "keywords": "k"}',   # wrong type
                      '{"title": "T"}'):                                                          # missing keys
        try:
            parse_listing_json(bad_reply)
            raise AssertionError(f"bad reply was accepted: {bad_reply}")
        except ValueError:  # ValidationError is a kind of ValueError
            pass

    # parse_api_response: an empty message is caught
    empty = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None))])
    try:
        parse_api_response(empty)
        raise AssertionError("empty message was accepted")
    except ValueError:
        pass

    # format_output / format_failure / results_to_csv_rows
    ok = format_output(test_product, MODEL, parse_listing_json(reply), tokens=10, attempts=1)
    failed = format_failure(test_product, MODEL, "test error")
    assert ok["status"] == "success" and failed["status"] == "error"
    assert results_to_csv_rows([ok, failed]) == [{"id": "TEST1", "name": "Test Shirt", "title": "T",
                                                  "description": "D", "features": "A | B",
                                                  "keywords": "k1, k2", "tokens": 10}]

    print("✓ All helper checks passed (no API calls)")


# %% ---------- Notebook cell 2 ----------
def create_client() -> OpenAI:
    """Step 4: create the OpenAI client from OPENAI_API_KEY in .env (was a global on line 22).
    Functions that need the client now get it as a parameter."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        error = ValueError("OPENAI_API_KEY not found")
        report_error(error, f"Environment / .env file (current directory: {os.getcwd()})",   # Step 5
                     "Add the line OPENAI_API_KEY=sk-... to the .env file in this folder")
        raise error
    return OpenAI(api_key=api_key)


# %% ---------- Notebook cell 3 ----------
def check_api_key(client) -> None:
    """Step 4: make one cheap call to check the key works and the model exists.
    Step 5: a wrong key or no internet is reported here, BEFORE any product is processed."""
    try:
        models = client.models.list()
    except AuthenticationError as e:
        report_error(e, f"Checking the API key (status code {e.status_code})",
                     "Your API key is wrong or revoked. Check OPENAI_API_KEY in the .env file")
        raise
    except APIConnectionError as e:   # also covers APITimeoutError
        report_error(e, "Connecting to the OpenAI API", "Check your internet connection, then try again")
        raise
    print("✅ Key works. Vision-capable model available:", any(m.id == MODEL for m in models))


# %% ---------- Notebook cell 4 ----------
def download_rows(n: int = N_PRODUCTS) -> list[dict]:
    """Step 4: download the first n products from the Hugging Face dataset."""
    from datasets import load_dataset  # only needed here

    print("Loading product dataset (streaming)...")
    try:
        stream = load_dataset(DATASET_NAME, split="train", streaming=True)
        rows = list(stream.take(n))
    except (OSError, ValueError) as e:  # Step 5: network errors (ConnectionError, HTTPError) are OSErrors
        report_error(e, f"Downloading the Hugging Face dataset '{DATASET_NAME}'",
                     "Check your internet connection. The dataset server sometimes times out, so try again")
        raise
    print(f"✓ Loaded {len(rows)} products")
    return rows


def validate_products(items: list, source: str) -> list[Product]:
    """Step 5: validate every product. An invalid one is printed with its bad fields and skipped -
    it never stops the others, and it is never dropped silently."""
    products = []
    for position, item in enumerate(items):
        try:
            products.append(validate_product_data(item))       # Step 3: checked with Pydantic
        except ValidationError as e:
            product_id = item.get("id", "unknown") if isinstance(item, dict) else "unknown"
            report_error(e, f"{source}, product #{position} (id: {product_id})\n  Invalid fields:\n"
                            f"{describe_validation_errors(e)}",
                         "Fix the invalid fields above. This product is skipped, the others continue")
    print(f"✓ {len(products)} of {len(items)} products are valid")
    return products


# %% ---------- Notebook cell 5 ----------
def prepare_products(rows: list[dict], images_dir: Path = IMAGES_DIR) -> list[Product]:
    """Step 4: save each product image and turn each row into a validated Product."""
    try:
        images_dir.mkdir(exist_ok=True)
        items = []
        for row in rows:
            image_path = images_dir / f"{row['id']}.jpg"
            row["image"].convert("RGB").save(image_path)
            items.append({
                "id": row["id"],
                "name": row["productDisplayName"],
                "category": f"{row['masterCategory']} > {row['subCategory']} > {row['articleType']}",
                "colour": row["baseColour"],
                "gender": row["gender"],
                "season": row["season"],
                "usage": row["usage"],
                "image_path": image_path.as_posix(),   # product_images/15970.jpg (works on every computer)
            })
    except OSError as e:  # Step 5: disk full, no permission, ...
        report_error(e, f"Saving product images to '{images_dir}'",
                     "Check that the folder is writable and the disk is not full")
        raise
    return validate_products(items, source="Hugging Face dataset")   # Step 5: bad products are reported


def load_products_file(file_path: str) -> list[Product]:
    """Step 5: load products from a JSON file like {"products": [...]} and validate them."""
    data = load_json_file(file_path)
    if not (isinstance(data, dict) and isinstance(data.get("products"), list)):
        error = ValueError(f'expected {{"products": [...]}} but found {type(data).__name__}')
        report_error(error, f"File '{file_path}', top level", 'Put the products in a list under a "products" key')
        raise error
    return validate_products(data["products"], source=f"File '{file_path}'")


def save_products_file(products: list[Product], file_path: str = PRODUCTS_FILE) -> None:
    """Step 5: save the downloaded products, so the next run doesn't need to download them again."""
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump({"products": [p.model_dump(exclude_none=True) for p in products]}, f, indent=2)
    except OSError as e:
        report_error(e, f"Output file '{file_path}'", "Check the folder permissions")
        raise
    print(f"✓ Saved {len(products)} products to '{file_path}' (the next run will use this file)")


def get_products(products_file: Optional[str] = None) -> list[Product]:
    """Step 5: use the file I was given, or products.json, or download the dataset the first time."""
    if products_file:                       # python product_generator_refactored.py test_data/x.json
        return load_products_file(products_file)
    if Path(PRODUCTS_FILE).exists():        # second run and later: no download
        print(f"Loading products from '{PRODUCTS_FILE}' (delete it to download the dataset again)")
        return load_products_file(PRODUCTS_FILE)
    products = prepare_products(download_rows())   # first run: download, then save for next time
    save_products_file(products)
    return products



# %% ---------- Notebook cell 12 ----------
def build_messages(prompt: str, image_url: str) -> list[dict]:
    """Build the chat message with the prompt text and the image."""
    return [{
        "role": "user",
        "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": image_url, "detail": "low"}},
        ],
    }]

def call_openai(client, messages: list[dict], model: str = MODEL,
                max_retries: int = MAX_RETRIES, temperature: float = TEMPERATURE):
    """Step 4: send one request to the API. Its only job is talking to the API.

    Retries rate limit / timeout / connection errors. Returns (response, attempt).
    If the last retry still fails, it raises the error, so the caller decides what to do.
    """
    for attempt in range(1, max_retries + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=temperature,
                max_tokens=MAX_TOKENS,
            )
            return response, attempt
        except (RateLimitError, APITimeoutError, APIConnectionError) as e:
            if attempt == max_retries:
                raise
            wait = 2 ** attempt  # 2s, 4s, ...
            print(f"  WARNING in call_openai(): {type(e).__name__} - {e} - "            # Step 5: real message
                  f"retrying in {wait}s (attempt {attempt}/{max_retries})")
            time.sleep(wait)


def generate_product_listing(product: Product, client, model=MODEL):
    """
    Generate the listing for ONE product.

    Returns a dict with status "success" (and the parsed listing) or "error" (and the message).
    Never raises, so it is safe to use inside a batch loop.
    Step 5: every error is printed with WHERE it happened (report_error), then this product is skipped.
    """
    where = f"Product {product.id} '{product.name}'"            # Step 5: used in every error message
    prompt = create_product_listing_prompt(product)            # Step 3: pass the whole product

    # Step 5: one except per error that can happen here, instead of 'except Exception'
    try:
        image_url = image_to_data_url(product.image_path)
    except FileNotFoundError as e:
        report_error(e, f"{where}, image '{product.image_path}'",
                     "Check the image_path of this product, or download the images again")
        return format_failure(product, model, f"FileNotFoundError: {e}")
    except PermissionError as e:
        report_error(e, f"{where}, image '{product.image_path}'", "Check the file permissions of the image")
        return format_failure(product, model, f"PermissionError: {e}")
    except ValueError as e:
        report_error(e, where, "Add an image_path to this product")
        return format_failure(product, model, f"ValueError: {e}")

    messages = build_messages(prompt, image_url)               # Step 4: helper

    try:
        response, attempts = call_openai(client, messages, model)   # Step 4: own function, client passed in
    except AuthenticationError as e:                           # Step 5: a wrong key STOPS the batch
        report_error(e, f"{where}, status code {e.status_code}",
                     "Your API key is wrong or revoked. Check OPENAI_API_KEY in the .env file")
        raise  # every other product would fail the same way, so stop instead of failing them one by one
    except (RateLimitError, APITimeoutError, APIConnectionError) as e:
        report_error(e, f"{where}, gave up after {MAX_RETRIES} attempts",
                     "Check your internet connection and your OpenAI usage limits, then run again")
        return format_failure(product, model, f"{type(e).__name__} after {MAX_RETRIES} attempts: {e}")
    except APIStatusError as e:                                # e.g. 400 bad request, 404 unknown model
        report_error(e, f"{where}, status code {e.status_code}",
                     f"Check the model name ('{model}') and the image of this product")
        return format_failure(product, model, f"{type(e).__name__} (status {e.status_code}): {e}")
    except OpenAIError as e:                                   # anything else from the openai library
        report_error(e, where, "Unexpected OpenAI error - read the message above")
        return format_failure(product, model, f"{type(e).__name__}: {e}")

    raw = None
    try:
        raw = parse_api_response(response)                      # Step 3: helper
        listing = parse_listing_json(raw)                       # Step 3: now also checks types
    # Step 5: one except per kind of bad reply. JSONDecodeError and ValidationError are both
    # kinds of ValueError, so they must come BEFORE 'except ValueError'.
    except json.JSONDecodeError as e:                           # the reply is not valid JSON
        report_error(e, f"{where}, API reply line {e.lineno}, column {e.colno}\n"
                        f"  Reply starts with: {raw[:80]!r}",
                     "The model did not send valid JSON. Try again, or lower TEMPERATURE")
        return format_failure(product, model, f"JSON parse error: {e}", raw_response=raw)
    except ValidationError as e:                                # valid JSON, but wrong fields or types
        report_error(e, f"{where}, API reply has the wrong structure\n  Invalid fields:\n"
                        f"{describe_validation_errors(e)}",
                     "Check the JSON format described in the prompt")
        return format_failure(product, model, f"JSON parse error: {e.error_count()} invalid field(s)",
                              raw_response=raw)
    except ValueError as e:                                     # the empty reply from parse_api_response()
        report_error(e, f"{where}, API reply", "Try again. If it keeps happening, raise MAX_TOKENS")
        return format_failure(product, model, f"ValueError: {e}", raw_response=raw)
    return format_output(product, model, listing, response.usage.total_tokens, attempts)


# %% ---------- Notebook cells 6, 7, 8, 10, 11, 13 (demo) ----------
def show_demo(products: list[Product], client) -> None:
    """Step 4: the checkpoint prints from my notebook, in one function.
    Only runs when SHOW_DEMO = True. Costs 1 extra API call (the single-product preview)."""
    # Cell 6: show the first 4 products
    for sample in products[:4]:                        # Step 3: one loop + helper instead of 4 copies
        show_product(sample)

    # Cells 7 + 8: encode one image and check the round trip
    sample_path = products[0].image_path
    encoded_image = encode_image_to_base64(sample_path)
    print(f"Encoded image length: {len(encoded_image)} characters")
    print(f"Data URL prefix: {image_to_data_url(sample_path)[:45]}...")
    with open(sample_path, "rb") as f:
        original_bytes = f.read()
    assert base64.b64decode(encoded_image) == original_bytes, "Round-trip failed: decoded bytes differ from the file"
    print(f"✓ Round-trip OK: {len(original_bytes)} bytes -> {len(encoded_image)} base64 characters -> same {len(original_bytes)} bytes")

    # Cells 10 + 11: check the prompt for a real product and a made-up one
    print_prompt_check(create_product_listing_prompt(products[0]), products[0])
    headphones = validate_product_data({
        "id": "TEST-HEADPHONES",
        "name": "Wireless Bluetooth Headphones",
        "category": "Electronics",
        "additional_info": "Price: $79.99. Noise cancelling, 30-hour battery",
    })
    print_prompt_check(create_product_listing_prompt(headphones), headphones)

    # Cell 13: generate one listing and show it
    single = generate_product_listing(products[0], client)
    print("API call succeeded:", single["status"] == "success")
    if single["status"] == "success":
        listing = single["listing"]
        print("Response received:  ", single["tokens"], "tokens")
        print("\n" + "=" * 50)
        print(f"Product: {single['name']}")
        print("=" * 50)
        print("TITLE:", listing["title"], f"({len(listing['title'])} chars)")
        print("\nDESCRIPTION:", listing["description"])
        print(f"({len(listing['description'].split())} words)")
        print("\nFEATURES:")
        for feature in listing["features"]:
            print(" -", feature)
        print("\nKEYWORDS:", listing["keywords"])
    else:
        print("Error:", single["error"])


# %% ---------- Notebook cell 14 ----------
def process_products(products, client, delay=DELAY_BETWEEN_CALLS):
    """Generate a listing for each product. One failure does not stop the batch."""
    results = []
    for i, product in enumerate(products, start=1):
        result = generate_product_listing(product, client)
        results.append(result)
        mark = "✓" if result["status"] == "success" else "✗"
        print(f"[{i:>2}/{len(products)}] {mark} {product.name[:50]}"
              + ("" if result["status"] == "success" else "  -> failed, see the ERROR above"))  # Step 5
        time.sleep(delay)
    return results


def save_results(results, json_path=JSON_OUTPUT, csv_path=CSV_OUTPUT):
    """Save all results as JSON and the successful listings as CSV.
    Step 5: the JSON is written first, so if the CSV fails, no paid results are lost."""
    try:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
    except OSError as e:
        report_error(e, f"Output file '{json_path}'", "Close the file if it is open in another program, then run again")
        raise
    try:
        pd.DataFrame(results_to_csv_rows(results)).to_csv(csv_path, index=False, encoding="utf-8")
    except OSError as e:  # e.g. PermissionError when the CSV is open in Excel
        report_error(e, f"Output file '{csv_path}' (all results ARE saved in '{json_path}')",
                     "Close the CSV if it is open in Excel, then run again")
        raise
    return json_path, csv_path


def print_summary(results: list[dict], json_path: str, csv_path: str, seconds: float) -> None:
    """Step 4: print how many products worked and how many tokens were used."""
    succeeded = [r for r in results if r["status"] == "success"]
    failed = [r for r in results if r["status"] == "error"]
    print(f"\nProcessed {len(results)} products in {seconds:.0f}s: "
          f"{len(succeeded)} succeeded, {len(failed)} failed")
    print(f"Total tokens: {sum(r['tokens'] for r in succeeded)}")
    print(f"Saved: {json_path}, {csv_path}")


# %% ---------- Notebook cell 15 ----------
def verify_saved_files(results: list[dict], json_path: str, csv_path: str) -> None:
    """Step 4: read the saved files back and check they match the batch.
    (Cell 15 part 2, the missing-image check, moves to test_helpers.py in step 4.6.)"""
    with open(json_path, encoding="utf-8") as f:
        saved = json.load(f)
    saved_df = pd.read_csv(csv_path)
    succeeded = [r for r in results if r["status"] == "success"]
    print(f"✓ {json_path}: {len(saved)} results (matches batch: {len(saved) == len(results)})")
    print(f"✓ {csv_path}: {len(saved_df)} listings (matches successes: {len(saved_df) == len(succeeded)})")
    print(saved_df[["name", "title", "tokens"]].head())


# =====================================================================================
# Step 4: MAIN - only orchestrates: it calls the other functions in order, does no work itself
# =====================================================================================
def main(argv: Optional[list[str]] = None) -> int:
    """Run the whole program. Step 5: returns the exit code -
    0 = every product worked, 1 = the run stopped, 2 = finished but some products failed."""
    # Step 5: optional products file from the command line (default: products.json)
    parser = argparse.ArgumentParser(description="Generate product listings with the OpenAI API.")
    parser.add_argument("products_file", nargs="?", default=None,
                        help=f"JSON file with products (default: {PRODUCTS_FILE}, downloaded the first time)")
    args = parser.parse_args(argv)

    # Step 5: an error that breaks EVERY product stops the run here. It was already printed
    # with WHERE it happened by the function that hit it, so here I only add one short line.
    try:
        client = create_client()
        print("✅ OpenAI client initialized")
        check_api_key(client)

        products = get_products(args.products_file)             # Step 5: file, products.json, or download
        if not products:
            print("\nRun stopped: no valid products to process - see the ERRORs above.")
            return 1
        if SHOW_DEMO:
            show_demo(products, client)

        start = time.time()
        results = process_products(products, client)
        json_path, csv_path = save_results(results)
    except (OSError, ValueError, OpenAIError) as e:
        print(f"\nRun stopped because of {type(e).__name__} - see the ERROR block above for where and why.")
        return 1

    print_summary(results, json_path, csv_path, time.time() - start)
    verify_saved_files(results, json_path, csv_path)
    return 0 if all(r["status"] == "success" for r in results) else 2


# Only run main() when I start this file myself (python product_generator_refactored.py),
# NOT when another file imports it. That is what makes free testing possible (step 4.6).
# Step 5: sys.exit() gives main()'s number back to the terminal as the exit code.
if __name__ == "__main__":
    sys.exit(main())
