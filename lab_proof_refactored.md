# Lab Proof — Path 1: Modular Refactoring (`product_generator_refactored.py`)

## Overview & Links
- Refactored script: `./product_generator_refactored.py`
- Generated output JSON: `./outputs/refactored_product_listings.json`
- Original notebook proof: `./lab_proof.md`

## Summary
Refactored the **Calling API with JSON** workflow into a standalone, modular Python script (`product_generator_refactored.py`) with single-purpose helpers, Pydantic validation (`ProductRequest`, `ProductListing`), retry logic, and explicit error messages showing the function name, context, and fix steps.

## Refactoring Checklist (Issues & Priority)

- **High — input validation:** Validate required fields, prices, and image data before making an API call.
- **High — output validation:** Parse and validate every model response against `ProductListing`.
- **Medium — reliability:** Keep failures isolated per product and retry transient API errors.
- **Medium — CLI cleanup:** Remove notebook-only syntax and make paths/configuration explicit.
- **Low — maintainability:** Keep encoding, prompting, parsing, batching, and persistence in separate helpers.

### Failure / Limitation Example

If the configured Parquet dataset is missing, `load_products_dataframe()` raises a
`FileNotFoundError` before processing begins and reports the expected path plus a
fix instruction. Likewise, the refactored script cannot complete API generation
without a valid `OPENAI_API_KEY`, network access, and available API credits.

## Refactoring Changes
- **Notebook cleanup:** Removed Jupyter artifacts (`%pip` magic commands and `display()` calls) so the script runs cleanly from the CLI.
- **Extracted helpers:** `encode_image_to_base64()`, `strip_markdown_fences()`, `create_product_prompt()`, and `parse_and_validate_listing()`.
- **Modular pipeline functions:** `init_openai_client()`, `load_products_dataframe()`, `build_product_request()`, `generate_listing_for_product()`, `process_product_batch()`, and `save_results_to_json()`.
- **Schema validation:** Validated inputs with `ProductRequest` and model outputs with `ProductListing` using Pydantic.
- **Reliability & error handling:** Added retry logic and explicit `ERROR in <function>():` messages with actionable `Fix:` guidance, isolating per-product failures so batch runs continue.
- **Configuration:** Parameterized model name (`gpt-4.1-mini`), batch size (`3`), dataset path, and output path.

## Test Run & Output

Command run:
```bash
python product_generator_refactored.py
```

The verified run processed three products successfully:

```text
Processing product 1/3: Turtle Check Men Navy Blue Shirt
Status: success
Processing product 2/3: Peter England Men Party Blue Jeans
Status: success
Processing product 3/3: Titan Women Silver Watch
Status: success
Saved 3 results to outputs/refactored_product_listings.json
```

The structured listings are saved in
[`outputs/refactored_product_listings.json`](./outputs/refactored_product_listings.json).

## Sample JSON & Test Data
- **Dataset & JSON mapping:** While the main batch reads from the Parquet dataset (`data/train-00000-of-00002-6cff4c59f91661c3.parquet`) and writes JSON output to `./outputs/refactored_product_listings.json`, product records map to JSON objects like:
```json
{
  "products": [
    {
      "id": "15970",
      "name": "Sample Product",
      "category": "Apparel",
      "price": 49.99,
      "features": ["Feature A", "Feature B"]
    }
  ]
}
