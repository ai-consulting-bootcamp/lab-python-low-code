# Lab Proof: Refactoring the Product Description Generator (Path 2)

## Entry Point & Linked Artifacts
- Refactored code: [LAB_python_low_code_SalvatoreGargiulo.ipynb](./LAB_python_low_code_SalvatoreGargiulo.ipynb)
- Starter code (baseline): Step 1 cell of the same notebook
- Valid input: [products.json](./products.json)
- Invalid product input: [invalid_products.json](./invalid_products.json)
- Malformed JSON input: [malformed.json](./malformed.json)
- Valid run output: [results.json](./results.json)
- API key: stored in `.env` (not committed)

## Lab Goal and Artifact Changed
Goal: refactor the monolithic `generate_product_descriptions()` into small helper functions and make every failure visible (what, where, why), instead of failing silently.

Changed: the starter code, which had `except: pass`, a hardcoded API key and no file or API error handling. It now has:
- Helpers: `load_json_file`, `validate_product_data`, `create_product_prompt`, `parse_api_response`, `format_output`
- Modules: `load_and_validate_products`, `generate_description`, `process_products`, `save_results`
- API key loaded from `.env` with `load_dotenv()`; model set to `gpt-4o-mini`

## Run & Query Details

### Input
Ran the full pipeline on `products.json` (P001 Wireless Bluetooth Headphones, P002 Smart Watch, P003 Laptop Stand):

```python
products = load_and_validate_products("products.json")
results = process_products(products, client)
save_results(results, "results.json")
```

### Evidence Produced
Error tests, each printing function name, error type, location and a suggestion:

| Test | Input | Expected | Observed |
|---|---|---|---|
| Missing file | `does_not_exist.json` | `ERROR in load_json_file(): FileNotFoundError`, path, suggestion | `ERROR in load_json_file(): FileNotFoundError
  Requested file: 'does_not_exist.json'
  Current directory: c:\Users\sgarg\OneDrive\Desktop\Ironhack\Week2_labs\Week2_day2_lab_python_low_code\lab-python-low-code
  Suggestion: Check the file name and location. Relative paths are resolved from the current directory.`

Caught FileNotFoundError as expected.`|
| Invalid JSON | `malformed.json` (missing comma after `"P001"`, line 4) | `JSONDecodeError` with line and column | `ERROR in load_json_file(): JSONDecodeError
  Location: File 'malformed.json', line 5, column 7
  Message: Expecting ',' delimiter
  Suggestion: Check the JSON syntax near line 5.

Caught JSONDecodeError as expected.` |
| Invalid product data | `invalid_products.json` (negative price on P002, missing `name` on P003) | `ValidationError` naming invalid fields; 1 valid product kept | ERROR in validate_product_data(): ValidationError
  Product ID: 'P002'
  Invalid fields:
    - price: Value error, Price must be positive
  Suggestion: Fix the invalid fields above.
ERROR in validate_product_data(): ValidationError
  Product ID: 'P003'
  Invalid fields:
    - name: Field required
  Suggestion: Fix the invalid fields above.

Valid products: 1 |
| API error | client with invalid key | `ERROR in generate_description()`, product name, error type, suggestion | ERROR in generate_description(): AuthenticationError
  Product: Wireless Bluetooth Headphones (ID: P001)
  Status code: 401
  Message: Error code: 401 - Incorrect API key provided: invalid-***********ting. You can find your API key at https://platform.openai.com/account/api-keys.

Caught APIError as expected. |

Assertions in the final test cell also checked: 3 valid products, one description per product, no empty descriptions, and saved JSON equal to the generated results.

### Final Output
`results.json` with 3 entries, each with `product_id`, `name` and `description`. [paste the printed results or one sample]

## Failures and Limitations Hit
- **FileNotFoundError on first run:** `products.json` was not in the notebook's working directory. Fix: moved the file next to the notebook and checked `os.getcwd()`.
- **`NameError: name 'APITimeoutError' is not defined`:** the `except` line used a class that was not imported, so all 3 products failed and 0 results were saved. Fix: import every error class used in `except`.
- **"Missing required arguments" from the API:** the API call was missing the required `model`/`messages` arguments, so 0 of 3 descriptions were generated and my own `assert` stopped the run. Fix: pass `model="gpt-4o-mini"` and `messages=[...]` in `generate_description`, and use the `client` I created instead of a new `OpenAI()`.
- **Limitation:** `process_products` skips a failed product and continues, so one bad product does not stop the batch, but the run can end with fewer results than products. There is no retry logic (optional Step 6 not done).

## One Reusable Rule
Test each helper on its own and print errors with the function name before re-raising. Then the failing function is visible at once, and the missing import, missing argument or missing file takes minutes to find.
