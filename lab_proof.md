# Lab Proof — From hacky script to "we could ship this"

## 1. Lab goal and artifact

**Goal:** Refactor the automated product listing generator to make it more modular, reusable, testable, and robust when errors occur.

**Original project:** `automated-product-listing-generator`

**Original script:** `script.py`

**Refactored script:** `product_generator_refactored.py`

The original script was preserved. All refactoring work was carried out in a separate working folder.

### Main improvements

- Extracted focused helper functions for image encoding, prompt creation, API calls, response parsing, validation, and saving.
- Separated API communication from product-listing parsing and business logic.
- Added Pydantic validation for generated product listings.
- Added explicit error handling for missing files, invalid JSON, validation errors, API errors, and network errors.
- Added a safe mode and an explicit `--live-api` option.
- Added protection against overwriting existing product listing files.
- Added automated tests using mocked API responses and errors.

## 2. Input, run, and evidence

**Test command:**

```bash
python -m pytest -v -s
```

**Test result:**

```text
11 passed in 3.03s
```

The 11 tests covered:

1. Product prompt creation.
2. Parsing valid product-listing JSON.
3. Handling invalid JSON.
4. Handling invalid product fields.
5. Handling a missing image file.
6. Saving a product listing.
7. Handling an OpenAI API error.
8. Handling an API timeout.
9. Handling a connection error.
10. End-to-end listing generation with a mocked API response.
11. Preventing an existing output file from being overwritten.

### Example successful test output

The end-to-end test used synthetic product data for a silver watch and a mocked API response.

```text
Image saved: .../product_images/12345.jpg
Image encoded successfully

PRODUCT LISTING GENERATED SUCCESSFULLY
Product: Test Silver Watch
Title: Test Silver Watch
Features: 3
Saved to: .../product_listing_12345.json
File exists: True
PASSED
```

### Example error-handling evidence

The tests confirmed that errors identify the function and error type and provide useful context and suggestions.

Examples included:

- `FileNotFoundError` — identifies the missing image path.
- `JSONDecodeError` — identifies the line and column.
- `ValidationError` — identifies invalid product-listing fields.
- `APIError` — reports the API error.
- `APITimeoutError` and `APIConnectionError` — identify network failures.
- `FileExistsError` — prevents an existing listing from being overwritten.

## 3. Final output

The refactored project currently contains:

- `product_generator_refactored.py` — main refactored application.
- `tests/test_product_generator.py` — automated test suite.
- `lab_proof.md` — this evidence and submission document.

The generated listing follows this structure:

```json
{
  "title": "Test Silver Watch",
  "description": "A stylish silver watch for everyday use.",
  "features": [
    "Silver finish",
    "Comfortable design",
    "Suitable for casual occasions"
  ],
  "keywords": "silver watch, casual watch, accessory"
}
```

The end-to-end test confirmed that the image and JSON output were created successfully in a temporary test directory.

## 4. Failure, limitation, or unanswered question

No live OpenAI API request was made during this lab. API behavior was tested using mocked responses and simulated exceptions to avoid unnecessary API costs.

The refactored application has not yet been verified through a complete live run against the original product dataset and OpenAI API. The original saved product listing for product ID 59263 was retained as baseline reference material.

This means the helper functions and mocked end-to-end workflow have been tested, but full live integration remains unverified.

## 5. Reusable rule for the next lab

**Keep external services at the edge of the application.**

Separate API calls from business logic so that parsing, validation, and processing can be tested independently without making external requests.

---

## Supporting files

- [Refactored application](./product_generator_refactored.py)
- [Automated tests](./tests/test_product_generator.py)
