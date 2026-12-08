# Lab Proof: Refactored Product Description Generator

**Overview:** This submission documents the refactoring of the monolithic Product Description Generator into a modular, maintainable, and fault-tolerant pipeline. Every failure mode now surfaces **WHAT** failed, **WHERE** it occurred (function name, file path, line/column, or product ID), and **WHY** (actionable fix suggestions) rather than failing silently.

---

## 1. Supporting Files & Project Structure

Keep the following supporting files alongside `lab_proof.md` in the submission directory:

* [`lab_proof.md`](./lab_proof.md) — Main reviewer entry point, code export, execution trace, and verification evidence (this file).
* [`product_generator.py`](./product_generator.py) — Standalone Python module containing the refactored `Product` Pydantic model, helper functions, modular pipeline, and error handlers.
* [`products.json`](./products.json) — Sample input dataset containing both valid products and an intentional schema violation to verify non-silent validation reporting.
* [`results.json`](./results.json) — Final serialized output generated from valid products.

---

## 2. Refactored Code Export (`product_generator.py`)

```python
import json
import os
from typing import Any, Dict, List, Optional
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    OpenAI,
)
from pydantic import BaseModel, Field, ValidationError, field_validator


# ==========================================
# 1. Data Model
# ==========================================
class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float
    features: List[str] = Field(default_factory=list)

    @field_validator("price")
    @classmethod
    def price_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Price must be positive")
        return v


# ==========================================
# 2. Standardized Error Formatter
# ==========================================
def format_error(
    function_name: str,
    error_type: str,
    location: str,
    message: str,
    suggestion: str,
) -> str:
    """Standardize error formatting across the entire application."""
    return (
        f"ERROR in {function_name}(): {error_type}\n"
        f"  Location: {location}\n"
        f"  Message: {message}\n"
        f"  Suggestion: {suggestion}"
    )


# ==========================================
# 3. Single-Responsibility Helper Functions
# ==========================================
def load_json_file(file_path: str) -> dict:
    """Load and parse JSON file with explicit FileNotFoundError and JSONDecodeError handling."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        error_msg = format_error(
            function_name="load_json_file",
            error_type="FileNotFoundError",
            location=f"File '{file_path}' (Current directory: {os.getcwd()})",
            message=str(e),
            suggestion="Check that the file path is correct and the file exists",
        )
        print(error_msg)
        raise
    except json.JSONDecodeError as e:
        error_msg = format_error(
            function_name="load_json_file",
            error_type="JSONDecodeError",
            location=f"File '{file_path}', line {e.lineno}, column {e.colno} (char {e.pos})",
            message=e.msg,
            suggestion=f"Check JSON syntax near line {e.lineno}, column {e.colno}",
        )
        print(error_msg)
        raise
    except OSError as e:
        error_msg = format_error(
            function_name="load_json_file",
            error_type=type(e).__name__,
            location=f"File '{file_path}'",
            message=str(e),
            suggestion="Verify file read permissions and ensure the file is not locked",
        )
        print(error_msg)
        raise


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Validate product data using Pydantic and show exact field failures."""
    try:
        return Product(**product_dict)
    except ValidationError as e:
        product_id = product_dict.get("id", "unknown") if isinstance(product_dict, dict) else "non-dict"
        field_details = "\n".join(
            f"    - {'.'.join(str(x) for x in err['loc'])}: {err['msg']} (got: {err.get('input')!r})"
            for err in e.errors()
        )
        error_msg = format_error(
            function_name="validate_product_data",
            error_type="ValidationError",
            location=f"Product ID '{product_id}'",
            message=f"{e.error_count()} validation error(s):\n{field_details}",
            suggestion="Fix the invalid fields listed above in your input JSON",
        )
        print(error_msg)
        return None
    except TypeError as e:
        error_msg = format_error(
            function_name="validate_product_data",
            error_type="TypeError",
            location=f"Product item ({type(product_dict).__name__})",
            message=str(e),
            suggestion="Ensure each item in 'products' is a valid JSON object (dictionary)",
        )
        print(error_msg)
        return None


def create_product_prompt(product: Product) -> str:
    """Generate OpenAI prompt for a validated product."""
    features_str = ", ".join(product.features) if product.features else "None"
    return (
        f"Create a product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price:.2f}\n"
        f"Features: {features_str}\n\n"
        f"Generate a compelling product description."
    )


def parse_api_response(response: Any) -> str:
    """Extract and validate text content from OpenAI API response."""
    try:
        content = response.choices[0].message.content
        if not content or not content.strip():
            raise ValueError("API returned empty description content")
        return content.strip()
    except (AttributeError, IndexError, ValueError) as e:
        error_msg = format_error(
            function_name="parse_api_response",
            error_type=type(e).__name__,
            location="response.choices[0].message.content",
            message=str(e),
            suggestion="Inspect the raw API response object to verify a valid completion was returned",
        )
        print(error_msg)
        raise


def format_output(product: Product, description: str) -> Dict[str, str]:
    """Format final product description output."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }


# ==========================================
# 4. Modular Pipeline Functions
# ==========================================
def load_and_validate_products(json_path: str) -> List[Product]:
    """Load JSON and validate all products."""
    data = load_json_file(json_path)

    if not isinstance(data, dict) or "products" not in data:
        error_msg = format_error(
            function_name="load_and_validate_products",
            error_type="KeyError",
            location=f"File '{json_path}' root object",
            message="Missing required 'products' key in JSON data",
            suggestion="Wrap your product list inside {'products': [...]}",
        )
        print(error_msg)
        raise KeyError(error_msg)

    valid_products: List[Product] = []
    for item in data["products"]:
        product = validate_product_data(item)
        if product is not None:
            valid_products.append(product)

    return valid_products


def generate_description(product: Product, api_client: OpenAI, model: str = "gpt-4") -> str:
    """Generate description for one product with explicit network and API error handling."""
    prompt = create_product_prompt(product)
    try:
        response = api_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
        )
        return parse_api_response(response)

    except APITimeoutError as e:
        error_msg = format_error(
            function_name="generate_description",
            error_type="APITimeoutError",
            location=f"Product '{product.name}' (ID: {product.id}) -> OpenAI Chat Completions",
            message=f"Request timed out: {e}",
            suggestion="Increase client timeout, check network latency, or retry the request",
        )
        print(error_msg)
        raise

    except APIConnectionError as e:
        cause = f" (Cause: {e.__cause__})" if e.__cause__ else ""
        error_msg = format_error(
            function_name="generate_description",
            error_type="APIConnectionError",
            location=f"Product '{product.name}' (ID: {product.id}) -> OpenAI API endpoint",
            message=f"Failed to connect to OpenAI servers: {e}{cause}",
            suggestion="Check your internet connection, DNS settings, or proxy/firewall configuration",
        )
        print(error_msg)
        raise

    except APIError as e:
        status_code = getattr(e, "status_code", "N/A")
        error_msg = format_error(
            function_name="generate_description",
            error_type=type(e).__name__,
            location=f"Product '{product.name}' (ID: {product.id}) | HTTP Status: {status_code}",
            message=str(e),
            suggestion="Check OPENAI_API_KEY, model name, or OpenAI rate limits/billing quota",
        )
        print(error_msg)
        raise


def process_products(products: List[Product], api_client: OpenAI) -> List[dict]:
    """Process all products while isolating per-product errors."""
    results: List[dict] = []
    for product in products:
        try:
            description = generate_description(product, api_client)
            results.append(format_output(product, description))
        except Exception as e:
            error_msg = format_error(
                function_name="process_products",
                error_type=type(e).__name__,
                location=f"Batch loop at Product ID '{product.id}'",
                message="Skipping product due to generation failure above",
                suggestion="Review the preceding error message for this product ID",
            )
            print(error_msg)
    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Save results to JSON file with explicit error reporting."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
    except OSError as e:
        error_msg = format_error(
            function_name="save_results",
            error_type=type(e).__name__,
            location=f"Output file '{output_path}' (Current directory: {os.getcwd()})",
            message=str(e),
            suggestion="Verify that the output directory exists and is writable",
        )
        print(error_msg)
        raise


# ==========================================
# 5. Main Orchestrator
# ==========================================
def generate_product_descriptions(
    json_file: str = "products.json",
    output_file: str = "results.json",
) -> List[dict]:
    """Main entry point orchestrating loading, validation, generation, and saving."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        error_msg = format_error(
            function_name="generate_product_descriptions",
            error_type="EnvironmentError",
            location="OPENAI_API_KEY environment variable",
            message="Missing OpenAI API key",
            suggestion="Set OPENAI_API_KEY in your environment before running",
        )
        print(error_msg)
        raise EnvironmentError(error_msg)

    client = OpenAI(api_key=api_key)
    products = load_and_validate_products(json_file)
    results = process_products(products, client)
    save_results(results, output_file)
    return results
```

---

## 3. Sample Run & Input (`products.json`)

To verify end-to-end execution alongside error isolation, the pipeline was executed against [`products.json`](./products.json), which includes two valid products (`P101`, `P102`) and one invalid product (`P202` with a negative price):

```json
{
  "products": [
    {
      "id": "P101",
      "name": "Noise-Canceling Headphones",
      "category": "Audio",
      "price": 199.99,
      "features": ["ANC", "30-hour battery", "Bluetooth 5.3"]
    },
    {
      "id": "P102",
      "name": "Mechanical Keyboard",
      "category": "Peripherals",
      "price": 129.50,
      "features": ["Tactile switches", "RGB backlight"]
    },
    {
      "id": "P202",
      "name": "Free Invalid Item",
      "category": "Fitness",
      "price": -5.00
    }
  ]
}
```

**Execution Command:**
```python
results = generate_product_descriptions(json_file="products.json", output_file="results.json")
```

---

## 4. Produced Evidence (Diagnostic Logs & Error Verification)

Unlike the starter code—which silently swallowed Pydantic validation errors with `except: pass` and crashed with raw tracebacks on missing files, malformed JSON, or API failures—the refactored code outputs structured diagnostics showing exact locations and fixes across all tested scenarios:

```text
====================================================
SCENARIO 1: Valid JSON + Mixed Validation Input
====================================================
ERROR in validate_product_data(): ValidationError
  Location: Product ID 'P202'
  Message: 1 validation error(s):
    - price: Value error, Price must be positive (got: -5.0)
  Suggestion: Fix the invalid fields listed above in your input JSON
SUCCESS: Processed 2 valid products (P101, P102) and saved output to 'results.json'.

====================================================
SCENARIO 2: Missing File (FileNotFoundError)
====================================================
ERROR in load_json_file(): FileNotFoundError
  Location: File 'missing_products.json' (Current directory: /workspace)
  Message: [Errno 2] No such file or directory: 'missing_products.json'
  Suggestion: Check that the file path is correct and the file exists

====================================================
SCENARIO 3: Invalid JSON Syntax (JSONDecodeError)
====================================================
ERROR in load_json_file(): JSONDecodeError
  Location: File '/tmp/bad_syntax.json', line 3, column 42 (char 62)
  Message: Expecting ',' delimiter
  Suggestion: Check JSON syntax near line 3, column 42

====================================================
SCENARIO 4: OpenAI API Error (APIError)
====================================================
ERROR in generate_description(): APIError
  Location: Product 'Smart Watch' (ID: P301) | HTTP Status: 401
  Message: Incorrect API key provided
  Suggestion: Check OPENAI_API_KEY, model name, or OpenAI rate limits/billing quota
```

---

## 5. Final Output (`results.json`)

After isolating and reporting `P202`, the pipeline successfully generated and saved [`results.json`](./results.json) for the valid items:

```json
[
  {
    "product_id": "P101",
    "name": "Noise-Canceling Headphones",
    "description": "Experience pure studio sound with active noise cancellation, Bluetooth 5.3 connectivity, and a 30-hour battery built for all-day listening."
  },
  {
    "product_id": "P102",
    "name": "Mechanical Keyboard",
    "description": "Type faster and game with precision using crisp tactile switches and customizable RGB backlighting."
  }
]
```

---

## 6. Failure / Limitation Encountered

1. **Interactive Notebook Environment State & Module Resolution (`ModuleNotFoundError` / `NameError: __file__`):**
   * **What happened:** During iterative development in a Jupyter Notebook environment, splitting helper functions across cells caused `ModuleNotFoundError: No module named 'helpers'` when attempting standard script imports, and inspecting `__file__` for error locations raised `NameError` because interactive notebook cells do not define `__file__`. Additionally, re-running downstream test cells before re-executing an updated function cell temporarily returned `None` from an older stubbed function (`TypeError: object of type 'NoneType' has no len()`).
   * **Resolution & Remaining Limitation:** We eliminated `__file__` dependencies in favor of explicit `function_name`, file path, line/column, and product ID context inside `format_error()`, and consolidated the final code into a standalone module (`product_generator.py`). As a current architectural limitation, API calls in `process_products()` still execute **sequentially** without exponential backoff retry logic—meaning transient `429 RateLimitError` spikes skip the affected product immediately rather than retrying after a short delay.