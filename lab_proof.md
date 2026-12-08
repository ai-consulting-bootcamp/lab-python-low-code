# Lab Proof — Python for Low Code

**Week 2 — Day 2 | 8 December 2026**

## 1. Goal

Refactor an existing Product Description Generator to make it more modular, readable, maintainable and reliable without changing its core functionality.

I selected Path 2 and worked with the provided starter code.

## 2. Artifacts

- [starter.py](starter.py) — Working baseline
- [refactored.py](refactored.py) — Refactored application
- [products.json](products.json) — Valid input data
- [results.json](results.json) — Generated product descriptions
- [invalid_products.json](invalid_products.json) — Validation test data
- [malformed.json](malformed.json) — JSON syntax test
- [test_api_errors.py](test_api_errors.py) — Simulated API and network errors
- [CHANGELOG.md](CHANGELOG.md) — Development and learning record

## 3. Main Improvements

- Removed the hardcoded API key.
- Replaced the deprecated GPT-4 model with GPT-5-mini.
- Updated the deprecated Pydantic validator.
- Extracted five helper functions.
- Created four modular processing functions.
- Replaced silent failures with explicit error handling.
- Removed unreachable code.

## 4. Execution

Run the application:

```bash
python refactored.py
```

Input: products.json

Output: results.json

The application generates product descriptions for three valid products while preserving the original output structure.

## 5. Testing Evidence

| Test | Result |
|---|---|
| Valid products | Passed |
| Negative price | Passed |
| Missing product name | Passed |
| Missing JSON file | Passed |
| Invalid JSON syntax | Passed |
| Simulated API failure | Passed |
| Simulated network failure | Passed |

Example validation output:

```text
[validate_product_data] ValidationError for product P004:
Value error, Price must be positive
Please check the product data. Skipping product.
```

Example JSON error:

```text
[load_json_file] JSONDecodeError in 'malformed.json'.
Line 6, column 7: Expecting ',' delimiter
Please check the JSON file syntax.
```

## 6. Limitations

API and network failures were tested using a mock client rather than the live service.

API failures stop the application. Invalid individual products are skipped so that valid products can still be processed.

Generated descriptions may vary between runs and may contain unsupported product claims.

## 7. Reusable Rule

Do not fail silently.

Error messages should explain what went wrong, where it happened, why it happened and what the user can do about it.

Refactor incrementally and test after each change.


## Optional Exercise: Reusable API Wrapper

### Implementation

- Created a reusable OpenAIWrapper class.
- Separated API communication from business logic.
- Implemented a maximum of three API attempts.
- Added exponential backoff (1 and 2 seconds).
- Configured a 30-second request timeout.
- Disabled the SDK's built-in retries.

### Additional Artifacts

- [API Wrapper](api_wrapper.py)
- [Live API Test](test_api_wrapper.py)
- [Retry Tests](test_retry.py)

### Final Test Results

- Live API communication: PASSED
- Retry recovery: PASSED
- Complete failure handling: PASSED
- API error handling: PASSED
- Network error handling: PASSED
- Product description generation: PASSED

### Limitations

- Actual timeout behaviour was not explicitly tested.
- Retry failures were simulated using mock objects.
- Generated descriptions may contain unsupported claims.

### Reusable Rule

Separate API communication from business logic.
Retry temporary failures, but always define a limit
and report persistent errors.