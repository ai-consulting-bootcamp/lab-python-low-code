# Lab Proof: Refactor Provided Starter Code (Product Description Generator)

**Goal:** refactor a working but fragile script that generates product descriptions with OpenAI, so that it uses helper functions, is modular, and shows WHERE every error happens instead of failing silently.

## Files

| File | What it is |
|---|---|
| [starter_code.py](starter_code.py) | Original starter code, unchanged (the "before") |
| [refactor.py](refactor.py) | Refactored code (the "after") |
| [products.json](products.json) | Valid sample input (3 products) |
| [results.json](results.json) | Output of the real run |
| [invalid_products.json](invalid_products.json) | Test input with validation errors |
| [malformed.json](malformed.json) | Test input with broken JSON syntax |

**Run it:** `python refactor.py` (defaults: `products.json` in, `results.json` out) or `python refactor.py other.json out.json`.

The API key is read from the `OPENAI_API_KEY` environment variable (or a `.env` file, which is not submitted). Model: `gpt-4o-mini`.

---

## Before: running the starter code

Running `starter_code.py` fails, which confirms several issues found in Step 1:

```
PydanticDeprecatedSince20: Pydantic V1 style `@validator` validators are deprecated.
...
openai.AuthenticationError: Error code: 401 - Incorrect API key provided: your-api*****here.
```

After replacing the placeholder key, a second error appeared:

```
openai.NotFoundError: Error code: 404 - The model `gpt-4` has been deprecated
```

---

## Step 1: Analysis of the starter code

**Analysis questions**

1. **products.json doesn't exist:** the program crashes with a raw `FileNotFoundError` and no helpful message.
2. **Invalid JSON:** it crashes with `JSONDecodeError`, without saying which line is broken.
3. **Product validation fails:** `except: pass` drops the product silently; you never learn which product failed or why.
4. **API call fails:** no `try` around it, so one failure crashes the whole run and all results are lost (they are only saved at the end).
5. **Functions doing several jobs:** `generate_product_descriptions()` loads, validates, builds the prompt, calls the API, parses, formats and saves.
6. **Candidates for helpers:** prompt creation, response parsing, output formatting, loading and saving JSON.

**Other issues found**

7. API key hardcoded in the code instead of read from the environment.
8. Bare `except:` catches every error, even Ctrl+C.
9. `@validator` is deprecated Pydantic v1 syntax.
10. Unused imports: `Field`, `os`, `Optional`.
11. `message.content` can be `None`; not checked.
12. No timeout and no retry for network problems.
13. Hardcoded model (`gpt-4`, now deprecated) and output file name.
14. The OpenAI client is created inside the function, so it can't be replaced by a fake client in tests.

---

## Step 2: Helper functions

Created five helper functions, each with one job:

| Helper | Job | Error handling |
|---|---|---|
| `load_json_file()` | Load and parse a JSON file | `FileNotFoundError` (path + current folder), `JSONDecodeError` (line + column) |
| `validate_product_data()` | Validate one product with Pydantic | Prints which fields are invalid and why, returns `None` |
| `create_product_prompt()` | Build the prompt text | — |
| `parse_api_response()` | Extract the text from the API answer | Error if the answer is empty |
| `format_output()` | Build the result dictionary | — |

The price rule now uses Pydantic v2 syntax: `price: float = Field(gt=0)`.

**Test of the helpers** (free: a fake API answer and a deliberately invalid product with `price: -5`):

```
Create a product description for:
Name: Wireless Bluetooth Headphones
Category: Electronics
Price: $99.99
Features: Bluetooth 5.0, Noise Cancelling, 30hr Battery, Comfortable Fit

Generate a compelling product description.
{'product_id': 'P001', 'name': 'Wireless Bluetooth Headphones', 'description': 'A great product.'}
ERROR in validate_product_data(): ValidationError
  Product ID: X1
  Invalid fields:
    - ('price',): Input should be greater than 0
  Suggestion: Fix the invalid fields above
```

---

## Step 3: Modular functions

| Function | Single responsibility |
|---|---|
| `load_and_validate_products()` | Load the file and keep only valid products |
| `generate_description()` | Get one description from OpenAI; shows WHERE API errors occur |
| `process_products()` | Loop over products; a failed product is skipped, the rest continue |
| `save_results()` | Write `results.json`; shows WHERE file errors occur |
| `main()` | Only orchestrates: checks the API key, then calls the functions above |

The OpenAI client is created in `main()` and passed in, so tests can use a fake client.

**Real run** (input: `products.json`, 3 products):

```
Loaded 3 valid product(s) from 'products.json'
OK: Wireless Bluetooth Headphones
OK: Smart Watch
OK: Laptop Stand
Saved 3 result(s) to 'results.json'
```

**Final output:** see [results.json](results.json).

Example from `results.json` (Smart Watch, opening of the description):

```json
{
  "product_id": "P002",
  "name": "Smart Watch",
  "description": "**Product Description: Smart Watch**\n\nElevate your lifestyle with the Smart Watch \u2013 the ultimate companion for fitness enthusiasts and tech-savvy individuals alike. Priced at just $249.99, ... **Key Features:** Heart Rate Monitor, GPS, Water Resistant, Sleep Tracking ..."
}
```

The full file contains 3 results (P001, P002, P003), one description per product, each using the name, price and features from `products.json`.

---

## Final code (Steps 2-4): refactor.py

```python
"""
Product Description Generator - REFACTORED (Steps 2-4: helpers, focused functions, error handling)
The original starter code is kept separately in starter_code.py.
"""

import json
import os
from typing import List, Optional

from dotenv import load_dotenv
from openai import APIConnectionError, APIError, APITimeoutError, OpenAI
from pydantic import BaseModel, Field, ValidationError

load_dotenv()  # reads OPENAI_API_KEY from the .env file

# gpt-4 is deprecated: use a current model (check platform.openai.com/docs/models)
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


# ---------- Data model ----------

class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float = Field(gt=0)  # gt=0 means "greater than 0"
    features: List[str] = Field(default_factory=list)


# ---------- Step 2: helper functions ----------

def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file with clear error messages."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(
            f"ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: File '{file_path}' not found\n"
            f"  Current directory: {os.getcwd()}\n"
            f"  Suggestion: Check that the file path is correct"
        )
        raise
    except json.JSONDecodeError as e:
        print(
            f"ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: File '{file_path}', line {e.lineno}, column {e.colno}\n"
            f"  Message: {e.msg}\n"
            f"  Suggestion: Check JSON syntax at line {e.lineno}"
        )
        raise


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Check one product with Pydantic. Returns None if it is invalid."""
    try:
        return Product(**product_dict)
    except ValidationError as e:
        msg = (
            f"ERROR in validate_product_data(): ValidationError\n"
            f"  Product ID: {product_dict.get('id', 'unknown')}\n"
            f"  Invalid fields:\n"
        )
        for error in e.errors():
            msg += f"    - {error['loc']}: {error['msg']}\n"
        msg += "  Suggestion: Fix the invalid fields above"
        print(msg)
        return None


def create_product_prompt(product: Product) -> str:
    """Build the prompt text for one product."""
    features = ", ".join(product.features) or "No features listed"
    return (
        "Create a product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price:.2f}\n"
        f"Features: {features}\n\n"
        "Generate a compelling product description."
    )


def parse_api_response(response) -> str:
    """Take the description text out of the OpenAI answer."""
    if not response.choices or not response.choices[0].message.content:
        print(
            "ERROR in parse_api_response(): ValueError\n"
            "  Message: The API returned an empty description\n"
            "  Suggestion: Try again or check the prompt"
        )
        raise ValueError("The API returned an empty description")
    return response.choices[0].message.content.strip()


def format_output(product: Product, description: str) -> dict:
    """Put one result into the final output format."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }


# ---------- Step 3: focused functions, one job each ----------

def load_and_validate_products(json_path: str) -> List[Product]:
    """Load the JSON file and keep only the valid products."""
    data = load_json_file(json_path)
    products = []
    for item in data.get("products", []):
        product = validate_product_data(item)
        if product is not None:
            products.append(product)
    print(f"Loaded {len(products)} valid product(s) from '{json_path}'")
    return products


def generate_description(product: Product, api_client) -> str:
    """Ask OpenAI for a description of one product."""
    prompt = create_product_prompt(product)
    try:
        response = api_client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
    except APITimeoutError as e:
        print(
            f"ERROR in generate_description(): APITimeoutError\n"
            f"  Location: OpenAI API call for '{product.name}' (ID: {product.id})\n"
            f"  Message: No answer within the time limit ({e})\n"
            f"  Suggestion: Check your internet connection or try again later"
        )
        raise
    except APIConnectionError as e:
        print(
            f"ERROR in generate_description(): APIConnectionError\n"
            f"  Location: OpenAI API call for '{product.name}' (ID: {product.id})\n"
            f"  Message: Could not connect to OpenAI ({e})\n"
            f"  Suggestion: Check your internet connection, VPN or firewall"
        )
        raise
    except APIError as e:
        print(
            f"ERROR in generate_description(): APIError\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Error type: {type(e).__name__}\n"
            f"  Status code: {getattr(e, 'status_code', 'N/A')}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check API key, model name, rate limits, or try again later"
        )
        raise
    return parse_api_response(response)


def process_products(products: List[Product], api_client) -> List[dict]:
    """Generate descriptions for all products. One failure does not stop the rest."""
    results = []
    for product in products:
        try:
            description = generate_description(product, api_client)
            results.append(format_output(product, description))
            print(f"OK: {product.name}")
        except (APIError, ValueError) as e:
            # The detailed message was already printed where the error happened
            print(f"SKIPPED in process_products(): {product.name} ({type(e).__name__}), continuing")
    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Save the results to a JSON file."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"Saved {len(results)} result(s) to '{output_path}'")
    except OSError as e:
        print(
            f"ERROR in save_results(): {type(e).__name__}\n"
            f"  Location: File '{output_path}'\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check that the folder exists and the file is not open"
        )
        raise


def main(json_path: str = "products.json", output_path: str = "results.json") -> List[dict]:
    """Orchestrate the steps. It only calls other functions, it does no work itself."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print(
            "ERROR in main(): Missing API key\n"
            "  Location: .env file\n"
            "  Suggestion: Add OPENAI_API_KEY=... to your .env file"
        )
        return []

    try:
        products = load_and_validate_products(json_path)
    except (FileNotFoundError, json.JSONDecodeError):
        # The detailed message was already printed by load_json_file()
        print("Stopped: could not load the products file.")
        return []
    if not products:
        print("No valid products to process.")
        return []

    client = OpenAI(api_key=api_key, timeout=30)  # stop waiting after 30 seconds
    results = process_products(products, client)
    if not results:
        # Do not overwrite an existing results file with an empty list
        print("No descriptions were generated, so the results file was not changed.")
        return []
    save_results(results, output_path)
    return results


# This block must always stay at the very bottom of the file.
if __name__ == "__main__":
    import sys

    # Usage: python refactor.py [input.json] [output.json]
    main(*sys.argv[1:3])
```

---

## Step 4: Error handling

Every error type now prints the function name, where it happened, the message and a suggestion:

| Error | Handled in | Shows |
|---|---|---|
| `FileNotFoundError` | `load_json_file()` | File path, current folder, suggestion |
| `JSONDecodeError` | `load_json_file()` | File, line and column, message |
| Pydantic `ValidationError` | `validate_product_data()` | Product ID, invalid fields and why |
| OpenAI `APIError` | `generate_description()` | Product, error type, status code, message |
| `APITimeoutError` | `generate_description()` | Product, "no answer in time", suggestion |
| `APIConnectionError` | `generate_description()` | Product, connection details, suggestion |

The network errors are caught before the general `APIError`, because Python uses the first matching `except` and a timeout is a more specific kind of `APIError`. The client also has `timeout=30`, so the program never waits forever.

The timeout and connection handlers are implemented, but I did not test them live with the internet switched off (see the limitation below).

---

## Step 5: Testing all error scenarios

Five tests, each one command. Real outputs are pasted below each one.

| # | Test | Command | Expected message |
|---|---|---|---|
| 1 | Valid file | `python refactor.py` | 3 descriptions saved |
| 2 | Missing file | `python refactor.py missing.json` | `FileNotFoundError`, path and current folder |
| 3 | Invalid JSON | `python refactor.py malformed.json` | `JSONDecodeError`, line and column |
| 4 | Invalid product data | `python refactor.py invalid_products.json` | `ValidationError`, which fields and why |
| 5 | API error | wrong API key, then `python refactor.py` | `APIError`, product, status code, suggestion |

`invalid_products.json` has one valid product, one with a negative price (P002) and one with a missing `category` (P003). `malformed.json` has a trailing comma on line 7.

### Test 1: valid file

```
Loaded 3 valid product(s) from 'products.json'
OK: Wireless Bluetooth Headphones
OK: Smart Watch
OK: Laptop Stand
Saved 3 result(s) to 'results.json'
```

### Test 2: missing file

```
ERROR in load_json_file(): FileNotFoundError
  Location: File 'missing.json' not found
  Current directory: C:\Users\Anca\Desktop\Ironhack LABS\week 2\day 2\lab-python-low-code
  Suggestion: Check that the file path is correct
Stopped: could not load the products file.
```

### Test 3: invalid JSON

```
ERROR in load_json_file(): JSONDecodeError
  Location: File 'malformed.json', line 7, column 21
  Message: Illegal trailing comma before end of object
  Suggestion: Check JSON syntax at line 7
Stopped: could not load the products file.
```

VS Code's Problems panel flags the same position (Ln 7, Col 21: trailing comma), which confirms the error message points to the real location.

### Test 4: invalid product data

```
ERROR in validate_product_data(): ValidationError
  Product ID: P002
  Invalid fields:
    - ('price',): Input should be greater than 0
  Suggestion: Fix the invalid fields above
ERROR in validate_product_data(): ValidationError
  Product ID: P003
  Invalid fields:
    - ('category',): Field required
  Suggestion: Fix the invalid fields above
Loaded 1 valid product(s) from 'invalid_products.json'
OK: Wireless Bluetooth Headphones
Saved 1 result(s) to 'results.json'
```

The two invalid products are reported with the exact fields and reasons, and the one valid product is still processed.

### Test 5: API error (wrong key)

Run with `OPENAI_API_KEY` set to `wrong-key`:

```
Loaded 3 valid product(s) from 'products.json'
ERROR in generate_description(): APIError
  Product: Wireless Bluetooth Headphones (ID: P001)
  Error type: AuthenticationError
  Status code: 401
  Message: Error code: 401 - Incorrect API key provided: wrong-key. You can find your API key at https://platform.openai.com/account/api-keys.
  Suggestion: Check API key, model name, rate limits, or try again later
SKIPPED in process_products(): Wireless Bluetooth Headphones (AuthenticationError), continuing
ERROR in generate_description(): APIError
  Product: Smart Watch (ID: P002)
  Error type: AuthenticationError
  Status code: 401
  ...
SKIPPED in process_products(): Smart Watch (AuthenticationError), continuing
ERROR in generate_description(): APIError
  Product: Laptop Stand (ID: P003)
  Error type: AuthenticationError
  Status code: 401
  ...
SKIPPED in process_products(): Laptop Stand (AuthenticationError), continuing
Saved 0 result(s) to 'results.json'
```

(The message is the same for each product; the repeated lines are shortened with `...`.)

This test exposed a bug: with 0 results the program **overwrote `results.json` with an empty list**, deleting the good results from the earlier run. Fixed in `main()`: if no descriptions were generated, the results file is left unchanged and the program prints "No descriptions were generated, so the results file was not changed."

**Test 5 again after the fix** (still with the wrong key). The three errors are the same as above, and the last line is now:

```
No descriptions were generated, so the results file was not changed.
```

The fix works: a failed run no longer deletes the results.

**Result:** every error names the function where it happened, the error type, the location and a suggestion. One bad product or one failed API call no longer stops the other products.

---

## Refactoring principles applied

| Principle | Where it shows in the code |
|---|---|
| Helper functions (DRY) | Prompt creation, response parsing, output formatting and JSON loading each live in one function |
| Refactor incrementally | Done in steps 2, 3 and 4, running the code after each step |
| Abstract complexity | `main()` only orchestrates; the OpenAI client is created once and passed into the functions that need it; the model and the API key are settings, not hardcoded |
| Test edge cases | Missing file, broken JSON, invalid products, wrong API key (Step 5) |
| Unit tests | Not written as `pytest` tests (the lab does not ask for them). The helpers take plain inputs, so they can be tested with a fake OpenAI client |

**Optional steps (API wrapper with retry, logging, refactoring a previous lab):** not done.

---

## Failure / limitation I hit

The starter code used the model `gpt-4`, which OpenAI has deprecated, so the API returned `404 - The model gpt-4 has been deprecated`. Hardcoded model names break when providers retire models. In the refactored code the model is a single setting (`MODEL`, overridable with the `OPENAI_MODEL` environment variable), so it can be changed in one place.

A second limitation: the network error handlers (`APITimeoutError`, `APIConnectionError`) were not tested live. They follow the same pattern as the tested `APIError` handler, but a test with the internet switched off is still missing.
