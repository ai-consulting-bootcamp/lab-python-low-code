# Lab Proof: Refactoring & Explicit Error Handling (Path 2)

## Selected Path
**Path 2: Refactor Provided Starter Code**  
Notebook: `product_generator_refactored.ipynb`

---

## Step 1: Starter Code Analysis
Before refactoring, the starter script had several reliability and design issues:
1. **Missing File (`FileNotFoundError`):** Opening `products.json` directly without a `try/except` block caused an unhandled crash without showing the current working directory or path suggestion.
2. **Invalid JSON (`JSONDecodeError`):** Calling `json.load()` without error handling crashed without pointing to the exact file, line, or column number.
3. **Silent Validation Failures (`except: pass`):** Invalid product records were silently ignored, making it impossible to know which product failed validation or which field was invalid.
4. **Unhandled API Calls:** Calling OpenAI without exception handling meant invalid API keys, network timeouts, or rate limits crashed the program mid-run without clear diagnostics.
5. **Monolithic Function:** `generate_product_descriptions()` handled file I/O, Pydantic validation, prompt creation, API calls, response parsing, and saving all inside one function.
6. **Repeated/Mixed Logic:** File parsing, prompt formatting, and response extraction were embedded directly inside the main loop instead of reusable helper functions.

---

## Steps 2 & 3: Modular Architecture & Helper Functions
The monolithic script was refactored into single-responsibility helper functions and modular pipeline stages:

### Helper Functions
* `load_json_file(file_path: str) -> dict`: Safely reads and parses JSON input files.
* `validate_product_data(product_dict: dict) -> Optional[Product]`: Validates individual product dictionaries using the Pydantic `Product` model.
* `create_product_prompt(product: Product) -> str`: Builds a clean, structured prompt for a single product.
* `parse_api_response(response) -> str`: Extracts the generated description text (`response.choices[0].message.content`).
* `format_output(product: Product, description: str) -> dict`: Formats the final output dictionary (`product_id`, `name`, `description`).

### Modular Pipeline & Orchestrator
* `load_and_validate_products(json_path: str) -> List[Product]`: Loads raw JSON and filters valid products while logging invalid ones.
* `generate_description(product: Product, api_client) -> str`: Sends the product prompt to OpenAI (`gpt-4o-mini`) and returns the parsed response.
* `process_products(products: List[Product], api_client) -> List[dict]`: Iterates through validated products and builds the formatted results list.
* `save_results(results: List[dict], output_path: str) -> None`: Writes formatted results cleanly to JSON.
* `generate_product_descriptions(json_path: str, output_path: str = "results.json") -> List[dict]`: Loads `OPENAI_API_KEY` securely from `.env` and orchestrates the full workflow.

---

## Steps 4 & 5: Error Handling & Verification Results
All error handlers follow a structured format displaying **WHAT** occurred, **WHERE** it occurred, and a **Suggestion** for fixing it—eliminating silent failures:

1. **Missing File Test (`FileNotFoundError`):**
   * *Input:* `"nonexistent.json"`
   * *Result:* Printed exact function (`load_json_file()`), missing file path, current working directory, and path-check suggestion.
2. **Malformed JSON Test (`JSONDecodeError`):**
   * *Input:* JSON file with trailing comma syntax error
   * *Result:* Printed exact file name, `line 1, column 43`, parser message, and syntax suggestion.
3. **Invalid Product Data Test (`ValidationError`):**
   * *Input:* Product `P-999` / `bad-1` with negative price (`-25.00` / `-5`)
   * *Result:* Printed product ID and exact failing field (`('price',): Value error, Price must be positive`), returned `None`, and skipped the bad record cleanly without halting valid items.
4. **Invalid API Key Test (`APIError` / `AuthenticationError`):**
   * *Input:* Invalid API key (`sk-invalid`)
   * *Result:* Printed product name/ID, error type (`AuthenticationError`), HTTP status code (`401`), and API key suggestion.
5. **End-to-End Valid Run (`products.json` -> `results.json`):**
   * *Input:* `products.json` containing two valid products (`P-101`, `P-103`) and one intentionally invalid product (`P-102`, negative price).
   * *Result:* Logged the validation error for `P-102` and skipped it, successfully generated AI product descriptions for `P-101` and `P-103`, and saved the final structured output to `results.json`.

---

## Security & Repository Hygiene
* API keys are loaded via `python-dotenv` (`OPENAI_API_KEY`) from `.env` (excluded via `.gitignore`) with zero hardcoded secrets.
* Temporary test artifacts (`broken_test.json`) are excluded from version control.
