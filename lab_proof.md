# Lab Proof: Automated Product Description Generator Refactoring

## Overview & Entry Point
This document serves as the primary reviewer entry point for the refactored automated product description generator (building on Labs M1.05 and M1.06). The monolithic script (`starter_code.py`) was refactored into single-responsibility modules with explicit **WHAT / WHERE / WHY** error diagnostics, Pydantic schema validation, and isolated unit/scenario tests.

### Supporting Project Files (Located Next to `lab_proof.md`)
* **[`error_handling.py`](./error_handling.py)** — Defines the `Product` Pydantic v2 schema, `format_error_report()`, `load_json_file()`, `validate_product_data()`, `create_product_prompt()`, `parse_api_response()`, and `generate_description()` with explicit error location and remediation tips.
* **[`mono_breakdown.py`](./mono_breakdown.py)** — Orchestrates batch execution via `load_and_validate_products()`, `process_products()`, and `save_results()`, isolating per-item errors so one failed product does not abort the batch.
* **[`main.py`](./main.py)** — Main CLI entry point (`run_pipeline()`) that loads `.env`, validates `OPENAI_API_KEY` upfront, and executes the end-to-end pipeline.
* **[`products.json`](./products.json)** — Clean input catalog used for end-to-end runs.
* **[`error_handling_test.py`](./error_handling_test.py)** — Unit tests verifying helper functions and error formatting in isolation.
* **[`test_step5_scenarios.py`](./test_step5_scenarios.py)** — End-to-end scenario tests covering valid runs, missing files, malformed JSON, invalid product fields, and simulated OpenAI API errors.

---

## Refactored Code Architecture (`main.py` & `error_handling.py`)

### Entry Point (`main.py`)
```python
import logging
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

from error_handling import format_error_report
from mono_breakdown import load_and_validate_products, process_products, save_results

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def run_pipeline(
    input_json: str = "products.json",
    output_json: str = "results.json",
    model: str = "gpt-4o-mini",
    max_tokens: int = 300,
) -> list[dict]:
    """Run the full product description pipeline end-to-end."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        report = format_error_report(
            function_name="run_pipeline",
            error_type="EnvironmentError",
            context="Environment variable OPENAI_API_KEY",
            error_message="OPENAI_API_KEY is not set or is empty.",
            helpful_tip="Add OPENAI_API_KEY=your_key to a .env file or set it in your shell.",
        )
        logger.error("\n%s", report)
        raise EnvironmentError(report)

    client = OpenAI(api_key=api_key)
    products = load_and_validate_products(input_json)
    results = process_products(
        products=products,
        api_client=client,
        model=model,
        max_tokens=max_tokens,
    )
    save_results(results, output_json)
    return results


if __name__ == "__main__":
    try:
        generated = run_pipeline()
        print(f"Done. Generated {len(generated)} product description(s) -> results.json")
    except Exception:
        sys.exit(1)
```

---

## Run & Input

### Command Executed
```powershell
python error_handling_test.py
python test_step5_scenarios.py
python main.py
```

### Input (`products.json`)
```json
{
  "products": [
    {
      "id": "PROD-001",
      "name": "Pour-Over Glass Kettle",
      "category": "Kitchen Appliances",
      "price": 64.0,
      "features": ["gooseneck spout", "temperature hold", "borosilicate glass"]
    },
    {
      "id": "PROD-002",
      "name": "Merino Desk Mat",
      "category": "Workspace",
      "price": 38.5,
      "features": ["natural wool felt", "non-slip base", "spill-resistant"]
    }
  ]
}
```

---

## Evidence Produced (Diagnostic Logs & Test Verification)

Running `python error_handling_test.py` and `python test_step5_scenarios.py` confirmed that every failure mode surfaces the exact function name, file/item location, root message, and fix suggestion rather than failing silently:

```text
PS C:\Users\Helen\Desktop\Chris Ironhack\Week 6\Low Code> python error_handling_test.py
[PASS] format_error_report
[PASS] load_json_file (valid)
ERROR |
ERROR in load_json_file(): FileNotFoundError
  Location: File 'C:\Users\Helen\AppData\Local\Temp\tmpjuj_dz_2\nope.json' (cwd: C:\Users\Helen\Desktop\Chris Ironhack\Week 6\Low Code)
  Message: [Errno 2] No such file or directory: 'C:\\Users\\Helen\\AppData\\Local\\Temp\\tmpjuj_dz_2\\nope.json'
  Suggestion: Check that the file path is correct and exists in the current directory.
[PASS] load_json_file (missing file)
ERROR |
ERROR in load_json_file(): JSONDecodeError
  Location: File 'C:\Users\Helen\AppData\Local\Temp\tmpjuj_dz_2\bad.json', line 1, column 2
  Message: Expecting property name enclosed in double quotes
  Suggestion: Check JSON syntax (commas, quotes, brackets) around line 1.
[PASS] load_json_file (invalid JSON)
ERROR |
ERROR in load_json_file(): ValueError
  Location: File 'C:\Users\Helen\AppData\Local\Temp\tmpjuj_dz_2\list_root.json', root element (list)
  Message: Expected top-level JSON object (dictionary).
  Suggestion: Ensure the JSON file starts with '{' rather than '[' or a primitive.
[PASS] load_json_file (non-dict root)
[PASS] validate_product_data (valid)
ERROR |
ERROR in validate_product_data(): ValidationError
  Location: Product ID: P2
  Message:
  - price: Value error, Price must be greater than 0
  Suggestion: Fix the invalid fields or types listed above in your input JSON.
[PASS] validate_product_data (invalid price)
[PASS] create_product_prompt + parse_api_response
[PASS] generate_description (success)
ERROR |
ERROR in generate_description(): TimeoutError
  Location: Product: Coffee Grinder (ID: P1), model=gpt-4o-mini
  Message: Request timed out
  Suggestion: Inspect response structure or model parameters and try again.
[PASS] generate_description (error propagation)
```

---

## Final Output (`results.json` Schema & Sample Output)

When executed via `main.py` (and verified via `save_results()`), validated products produce structured JSON entries containing `product_id`, `name`, and `description`:

```json
[
  {
    "product_id": "PROD-001",
    "name": "Pour-Over Glass Kettle",
    "description": "Elevate your morning coffee ritual with the Pour-Over Glass Kettle. Crafted from durable borosilicate glass with a precision gooseneck spout and built-in temperature hold, it gives you effortless control over every pour."
  },
  {
    "product_id": "PROD-002",
    "name": "Merino Desk Mat",
    "description": "Upgrade your workspace with the Merino Desk Mat. Made from soft, spill-resistant natural wool felt with a secure non-slip base, it protects your desk while adding clean, tactile comfort to your daily setup."
  }
]
```

---

## Failure / Limitation Encountered During Refactoring

### 1. Module Duplication & Cross-File Import Drift
* **What happened:** While splitting the monolithic script across iterative files (`helpers.py`, `error_handling.py`, `error_handling_2.py`, `error_handling_3.py`, and `mono_breakdown.py`), helper functions (`Product`, `load_json_file`, `validate_product_data`, `generate_description`) were initially duplicated across multiple modules, and test scripts briefly referenced outdated module names (`error_handling_2` vs. `error_handling`). Additionally, pasting markdown fences/citations into a `.py` file caused a syntax error before cleanup.
* **How it was resolved:** Consolidated all shared models, validation, and API call helpers into `error_handling.py` as the single source of truth, updated `mono_breakdown.py` and `main.py` to import directly from `error_handling`, and verified all cross-file imports with `error_handling_test.py` and `test_step5_scenarios.py`.

### 2. Current Design Limitation (Synchronous Batching & No Automatic Backoff)
* **Limitation:** `process_products()` processes items sequentially and immediately logs/skips an item when a `RateLimitError` or transient `APITimeoutError` occurs rather than retrying with exponential backoff or running concurrent requests. For large catalogs (hundreds of SKUs), adding bounded retry logic (`tenacity` or a simple retry loop) and saving a separate `failed_products.json` audit file would make batch recovery even stronger.