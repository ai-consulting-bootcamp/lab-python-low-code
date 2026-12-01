# Lab Proof — Python for Low Code

## 1. Project Overview

**Path chosen:** Path 2 — Refactor Provided Starter Code

The objective of this lab was to refactor the product description generator into smaller, reusable helper functions, separate responsibilities and implement explicit error handling.

The main principle was to avoid silent failures and make errors clear by showing what went wrong, where it happened and why.

## 2. Code / Workflow

**Main code file:** [`product_description_generator.py`](product_description_generator.py)

The code was refactored into separate helper functions responsible for:

- Loading JSON files
- Validating product data
- Creating product prompts
- Generating product descriptions using the OpenAI API
- Parsing API responses
- Formatting output
- Processing products
- Saving results

Error handling was added for file loading, JSON parsing, product validation, OpenAI API errors and network errors.

## 3. Input

**Input file:** [`products.json`](products.json)

The input contains three products:

- P001 — Wireless Bluetooth Headphones
- P002 — Smart Watch
- P003 — Laptop Stand

The program reads the product information, validates it and generates a description for each valid product.

## 4. Run / Execution

**Command used in VS Code Terminal:**

```bash
python product_description_generator.py
```

The program successfully processed all three products using the valid JSON input.

## 5. Evidence Produced

The following tests were performed:

| Test | Result |
|---|---|
| Missing JSON file | FileNotFoundError displayed |
| Malformed JSON | JSONDecodeError displayed with line and column |
| Invalid product data | Pydantic ValidationError displayed |
| Invalid OpenAI API key | APIError displayed with status code 401 |
| Valid product data | Three products processed successfully |

**Supporting test files:**

- [`invalid_products.json`](invalid_products.json) — contains invalid product data.
- [`malformed.json`](malformed.json) — contains invalid JSON syntax.

The error messages identify the function, error type, relevant context and a suggestion for resolving the problem.

Network connection and timeout error handlers were also implemented, although these two error conditions were not independently triggered during testing.

## 6. Final Output

**Output file:** [`results.json`](results.json)

The final output contains generated product descriptions for all three products:

- P001 — Wireless Bluetooth Headphones
- P002 — Smart Watch
- P003 — Laptop Stand

All three products were successfully processed.

## 7. Failure / Limitation Encountered

During testing, an intentionally invalid OpenAI API key was used to verify the API error handling.

The program returned an authentication error with HTTP status code 401. The error message identified the function (`generate_description()`), the product being processed, the error type and status code, and provided a suggestion to check the API key.

This confirmed that API failures were reported rather than silently ignored.

A Pydantic deprecation warning was also encountered because the original-style `@validator` decorator is deprecated in Pydantic V2. It did not prevent the program from running or generating the final