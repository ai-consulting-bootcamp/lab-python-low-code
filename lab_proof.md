# Lab Proof: Python Refactoring for Low Code

## Entry Point & Linked Artifacts
- Refactored code: [product_generator_refactored.py](./product_generator_refactored.py)
- Baseline code: [LAB | API Calling to ChatGPT copy.py](./LAB%20%7C%20API%20Calling%20to%20ChatGPT%20copy.py)
- Refactoring checklist: [refactoring_checklist.md](./refactoring_checklist.md)
- Valid input dataset: [test_data/products.json](./test_data/products.json)
- Sample image: [test_data/sample_product.png](./test_data/sample_product.png)
- Valid run output: [test_data/valid_results.json](./test_data/valid_results.json)
- Invalid product input: [test_data/invalid_products.json](./test_data/invalid_products.json)
- Malformed JSON input: [test_data/malformed.json](./test_data/malformed.json)

## Run & Query Details

### Input
Loaded product records from `test_data/products.json` (`P001`: `Classic Navy Shirt`, `P002`: `Running Sneakers`), attached `test_data/sample_product.png`, and ran `load_and_validate_products`, `process_products`, and `save_results(..., "test_data/valid_results.json")`.

### Evidence Produced
- Modular helper and pipeline functions separated image encoding (`pil_image_to_data_url`), metadata extraction (`extract_product_metadata`), prompt creation (`build_listing_prompt`), schema definition (`get_listing_schema`), Pydantic validation (`ProductRecord`, `ListingOutput`, `validate_product_item`, `parse_listing_response`), orchestration (`process_products`), and file saving (`save_results`).
- Error tests confirmed explicit diagnostics showing function name, context, error details, and suggestions for missing files (`FileNotFoundError`), malformed JSON (`JSONDecodeError`), invalid product fields (`ValidationError` on negative `price`), and API errors (`APIError`).

### Final Output
Saved structured results to `test_data/valid_results.json` with `status: "success"` and validated listing fields (`title`, `description`, `category`, `color`, `features`, `tags`) for each processed product.

## Failure or Limitation Hit
- **Limitation:** `ProductRecord` currently defines `image: Any = None` and expects a PIL image object to be attached in memory before calling `generate_listing_for_product` rather than automatically loading image paths from JSON records. In addition, the verification run used a mock OpenAI client rather than a live network call against the OpenAI API.
