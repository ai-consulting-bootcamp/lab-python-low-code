# Lab Proof: Python for Low-Code Refactoring

## Submission path

This is **Path 1: Refactor Your Own Code**. The main implementation is [product_generator_refactored.py](./product_generator_refactored.py). The required one-paragraph summary is [lab_summary.md](./lab_summary.md), and the before/after analysis is [refactoring_checklist.md](./refactoring_checklist.md).

## What was refactored

The product-listing workflow was separated into reusable functions for:

- Loading and saving JSON files
- Validating product data with Pydantic
- Creating prompts
- Calling the API through an `OpenAIWrapper`
- Parsing and validating generated listings
- Formatting client responses
- Processing batches and collecting failures

The refactored workflow reports the function and location of failures instead of silently failing.

## JSON validation evidence

The JSON validation workflow uses [valid_product.json](./valid_product.json), [invalid_product.json](./invalid_product.json), and [product_requests.json](./product_requests.json).

Valid input was accepted:

```text
Accepted: name='Navy Blue Shirt' category='Apparel' price=29.99
```

Invalid input was rejected before API processing:

```text
ERROR in validate_product_data(): ValidationError
  Product: Navy Blue Shirt
  Invalid fields:
    - price: Price must be positive
  Suggestion: Correct the invalid fields and try again
```

Missing-file handling reports the location and suggested action:

```text
ERROR in load_json_file(): FileNotFoundError
  Location: File 'missing.json' was not found
  Suggestion: Check that the file path and filename are correct
```

Malformed JSON is reported with the error location:

```text
ERROR in load_json_file(): JSONDecodeError
  Location: File 'malformed.json', line 1, column 16
  Message: Expecting property name enclosed in double quotes
  Suggestion: Check the JSON syntax near line 1
```

### Actual JSON batch execution

The complete workflow was run with the real API. The batch contained three requests: two valid requests and one invalid negative-price request.

```text
Requests loaded: 3
Request 1 accepted: Navy Blue Shirt
Request 2 rejected: Value error, Price must be positive
Request 3 accepted: Silver Watch
Valid requests: 2
Rejected requests: 1

Product processing completed: 2 successful, 0 failed
File saved to: validated_product_listings.json

{
  "total_requests": 3,
  "listings_generated": 2,
  "rejected_before_api": 1,
  "generation_failures": 0
}
```

The two generated JSON-batch listings are available in [validated_product_listings.json](./validated_product_listings.json). All two batch API requests succeeded on their first attempt.

## API error evidence

The API wrapper was tested with simulated errors and without a real API call:

```text
API error: SimulatedRetryableError. Retrying in 1.25 seconds (attempt 1/3)...
API error: SimulatedRetryableError. Retrying in 2.25 seconds (attempt 2/3)...
PASS: retryable error retried three times with jitter
PASS: non-retryable error was not retried

CHECKPOINT 7 PASSED
```

The wrapper provides standardized error details, controlled retries, exponential backoff, jitter, and duplicate-retry prevention with `max_retries=0` in the SDK client.

Three attempts means one initial API request followed by two retries. The wrapper therefore makes a maximum of three requests per operation.

## Logging evidence

Logging was added as an optional advanced feature. The isolated logging check produced useful entries for successful and failed operations:

```text
INFO - Loading product data
INFO - Product validation succeeded
ERROR - Product validation failed: simulated invalid price
INFO - API request succeeded
ERROR - API request failed: simulated connection error
INFO - Product processing completed
```

**Checkpoint 8 passed.** The log records file operations, validation, API activity, and processing progress. No API key or complete API response is written to the log.

## Requirements and limitations

- Valid product data is accepted and invalid product data is reported with field-level errors.
- Missing files, malformed JSON, validation failures, API failures, and output errors have explicit handling.
- Batch processing records individual failures and can continue with remaining products.
- The API key is loaded from `OPENAI_API_KEY` and is not included in the submission.
- Real API calls require network access and may incur usage costs.
- A circuit breaker was not implemented because it was outside the required lab scope.
- The submitted generated output is the JSON batch in `validated_product_listings.json`.

## Supporting files

- [product_generator_refactored.py](./product_generator_refactored.py)
- [lab_summary.md](./lab_summary.md)
- [refactoring_checklist.md](./refactoring_checklist.md)
- [test_helpers.py](./test_helpers.py)
- [valid_product.json](./valid_product.json)
- [invalid_product.json](./invalid_product.json)
- [product_requests.json](./product_requests.json)
- [validated_product_listings.json](./validated_product_listings.json)
