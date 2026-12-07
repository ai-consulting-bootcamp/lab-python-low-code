# Lab Proof: From hacky script to "we could ship this"

## Lab Goal & Changed Artifact
* **Goal:** Refactor the product description generator (`product_generator_refactored.py`) into modular, reusable helper functions with explicit error handling that shows **what**, **where**, and **why** something failed.
* **Artifact:** `product_generator_refactored.py` (based on the starter code).

## Baseline Run & Evidence (Missing `products.json`)
* **Input / Action:** Ran `product_generator_refactored.py` before creating `products.json`.
* **Observed Output / Evidence:**
  * Raised `FileNotFoundError: [Errno 2] No such file or directory: 'products.json'` in `generate_product_descriptions`.
  * Also triggered a `PydanticDeprecatedSince20` warning due to using v1 `@validator('price')`.
  * *Limitation noticed:* The raw error shows the traceback, but does not print the current working directory or a clear hint on how to fix it.

## Step 1 – Analysis Questions (Starter Code)
1. **What happens if `products.json` doesn't exist?**
   * `open(json_file, 'r')` raises an unhandled `FileNotFoundError` without custom context or a helpful suggestion.
2. **What happens if JSON is invalid?**
   * `json.load(f)` raises a `JSONDecodeError` without a structured message highlighting line/column context and a fix suggestion.
3. **What happens if product validation fails?**
   * In the starter code, `except: pass` swallows validation errors silently—invalid items are skipped without showing which product or field failed.
4. **What happens if API call fails?**
   * `client.chat.completions.create(...)` has no error handling around API/network/timeout issues, so failures are not clearly contextualized per product.
5. **What functions do multiple things?**
   * `generate_product_descriptions()` handles file loading, validation, prompt creation, API calls, response parsing, and file saving all in one place.
6. **Where is code repeated that could be a helper function?**
   * File loading/JSON parsing, product validation, prompt building, response extraction, and output dictionary formatting can each be separated into dedicated helper functions.

## Step 2a – Helper Functions (`load_json_file` & `validate_product_data`)

### What Was Implemented
- Migrated Pydantic validation from `@validator` to `@field_validator('price')` and added `ValidationError` import to avoid deprecation warnings and `NameError` issues.
- Implemented `load_json_file(file_path: str) -> dict` with explicit error context (`FileNotFoundError` and `json.JSONDecodeError`, including file path, working directory, line/column info, and fix suggestions).
- Implemented `validate_product_data(product_dict: dict) -> Optional[Product]` to catch `ValidationError` instead of failing silently, reporting product ID, invalid field path, validation message, and returning `None` on invalid records.

### Verification & Terminal Evidence
- Ran isolated tests on `load_json_file("products.json")` and confirmed `Loaded products count: 3`.
- Tested `validate_product_data` with a valid sample product (`P999`) and confirmed a `Product` instance was returned.
- Tested `validate_product_data` with an invalid negative price (`P998`, `price: -5.0`) and confirmed structured error output (`ERROR in validate_product_data(): ValidationError`, field `price`, `Value error, Price must be positive`) with `None` returned instead of crashing.

## Step 2b – Helper Functions (`create_product_prompt`, `parse_api_response`, `format_output`)

### What Was Implemented
- Implemented `create_product_prompt(product: Product) -> str` to generate structured product description prompts from validated `Product` fields.
- Implemented `parse_api_response(response) -> str` to extract and trim text from `response.choices[0].message.content`, raising and logging explicit errors if structure or content is invalid/empty.
- Implemented `format_output(product: Product, description: str) -> dict` to build the standardized output dictionary (`product_id`, `name`, `description`).

### Verification & Terminal Evidence
- Tested `create_product_prompt`, `parse_api_response` (using a `SimpleNamespace` mock response), and `format_output` with valid product `P999`.
- Confirmed clean output formatting (`{'product_id': 'P999', 'name': 'Test Item', 'description': 'A crisp, reliable test description.'}`).

## Step 3 – Modularize Functions & Orchestrator

### What Was Implemented
- Split monolithic workflow logic into four single-responsibility functions:
  - `load_and_validate_products(json_path)` to load and validate items via `load_json_file` and `validate_product_data`.
  - `generate_description(product, api_client, model)` to build the prompt, call the API client, and parse the response.
  - `process_products(products, api_client, model)` to iterate over valid products, handle per-item errors gracefully, and format outputs.
  - `save_results(results, output_path)` to persist results to JSON with file/serialization error reporting.
- Refactored `generate_product_descriptions` into a clean orchestrator that coordinates these steps without handling low-level implementation details.

### Verification & Terminal Evidence
- Tested the modular orchestrator end-to-end using a `SimpleNamespace` mock client against `products.json`.
- Confirmed `Orchestrated results count: 3` in the terminal and verified that `results.json` was generated in the project folder.

## Step 4 – Error Handling & Diagnostic Context

### What Was Implemented
- Added explicit, contextual error reporting across `load_json_file` (`FileNotFoundError`, `JSONDecodeError`), `validate_product_data` (`ValidationError` with field-level details), `generate_description` (`APIError` with status code/type and `ConnectionError`/`TimeoutError`), `process_products`, and `save_results`.
- Standardised error output around location, error details, and actionable suggestions rather than silent failures.

### Verification & Terminal Evidence
- Tested missing file (`non_existent_products.json`) for `FileNotFoundError` and malformed JSON syntax for `JSONDecodeError` in `load_json_file`.
- Verified `ValidationError` reporting for invalid product schemas and tested `TimeoutError` as well as `APIError` (status code `429`) handling in `generate_description`, confirming clear diagnostic messages and `raise` propagation.

```
ERROR in validate_product_data(): ValidationError
  Location: Product ID 'P998'
  Message: Product failed schema validation
  Suggestion: Fix the invalid fields below:
    - price: Value error, Price must be positive
Invalid product result: None
Orchestrated results count: 3
ERROR in load_json_file(): FileNotFoundError
  Location: File 'non_existent_products.json' (cwd: C:\Users\rebec\Desktop\Ironhack\Week 2\Day 2\lab-python-low-code)
  Message: File does not exist
  Suggestion: Check the file path or create 'non_existent_products.json' in the project folder
ERROR in generate_description(): TimeoutError
  Product: Timeout Test Item (ID: P777)
  Message: Network/timeout error - Connection timed out after 10s
  Suggestion: Check internet connection or try again later
ERROR in load_json_file(): JSONDecodeError
  Location: File 'broken_products_temp.json', line 1, column 15
  Message: Expecting value
  Suggestion: Fix invalid JSON syntax around line 1
ERROR in generate_description(): APIError
  Product: API Error Test Item (ID: P778)
  Error type: APIError
  Status code: 429
  Message: Rate limit exceeded
  Suggestion: Check API key, rate limits, or try again later
  ```

## Step 5 – End-to-End & Error Scenario Verification

### What Was Verified
- **Valid JSON & Output Persistence:** Loaded `products.json`, generated descriptions via the mock client, verified `results.json` creation/content, and confirmed `Orchestrated results count: 3`.
- **Missing File (`FileNotFoundError`):** Verified error message includes file path, current working directory, and recovery suggestion.
- **Invalid JSON (`JSONDecodeError`):** Verified error message reports line number, column number, syntax details, and suggestion.
- **Invalid Product Data (`ValidationError`):** Verified error message identifies the invalid product ID and offending field(s) with validation reasons.
- **API & Network Errors (`APIError` / `TimeoutError`):** Verified error messages include product name/ID, error type, status code (where applicable), message, and suggestion.

### Checkpoint Status
- All valid and invalid test scenarios executed cleanly with clear diagnostic messages and no silent failures.