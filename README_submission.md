# Product Generator Refactoring

## Overview

This project is the Path 1 solution for the Python for Low-Code refactoring lab. It refactors the product-listing workflow into helper functions and adds explicit error handling.

The main implementation is [product_generator_refactored.py](./product_generator_refactored.py). The reviewer entry point is [lab_proof.md](./lab_proof.md).

## Lab requirements covered

This submission covers the full refactoring workflow:

- Reusable helper functions for file loading, validation, prompt creation, API calls, response parsing, and output formatting
- Pydantic validation for incoming product data and generated listings
- Clear handling for missing files, malformed JSON, invalid product fields, API failures, and output-file errors
- Batch processing that records failures and continues with remaining products
- Comparison evidence showing that the refactored workflow preserves the intended output while improving error messages and organization
- Optional advanced API retry, jitter, standardized errors, and logging features

## API wrapper

`OpenAIWrapper` centralizes the OpenAI Responses API call. It provides:

- A configurable timeout
- A configurable wrapper-level retry limit
- Exponential backoff
- Random jitter to avoid synchronized retries
- Standardized API error details
- Retryable and non-retryable error classification

The OpenAI SDK client is configured with `max_retries=0`. This prevents SDK-level retries from being combined with the wrapper's retry loop. Each wrapper attempt therefore represents one API request.

The wrapper retries connection errors, timeouts, rate-limit errors, and temporary server errors. Other API errors are returned as non-retryable standardized errors.

## Logging

The workflow uses Python's `logging` module for debugging and monitoring. Messages are written to the console and to `product_generator.log` when the workflow runs.

The log records:

- File loading and saving
- Product validation successes and failures
- API attempts, retries, retry delays, and errors
- Product-processing progress and final totals

API keys and complete API prompts or responses are not written to the log.

## Standardized API errors

API failures use a consistent structure:

```json
{
  "type": "RateLimitError",
  "function": "OpenAIWrapper.generate_description()",
  "location": "OpenAI Responses API request",
  "message": "API error details",
  "suggestion": "Check the network, rate limits, or API status.",
  "retryable": true,
  "status_code": 429,
  "attempts": 3
}
```

The API key is loaded from the `OPENAI_API_KEY` environment variable and is not stored in the source code or committed to Git.

## Running the workflow

Install the project dependencies, configure `OPENAI_API_KEY` in the local environment, and run the Python workflow from this directory. API calls may incur usage and cost.

The workflow accepts product data, validates it with Pydantic, creates a prompt, calls the API through `OpenAIWrapper`, validates the generated listing, and saves results to JSON.

The main script is a notebook-style workflow and contains API-related execution cells. Reviewers should use the documented isolated checks for validation, retry, and logging evidence when a real API call is not desired.

For a no-cost verification, use the isolated simulated-error and logging checks documented in [lab_proof.md](./lab_proof.md). These checks do not make real API requests.

## Submission checklist

Before submitting, verify that:

- `lab_proof.md` is included as the reviewer entry point.
- The implementation and supporting JSON examples are in this folder.
- No API key or `.env` file is committed.
- The proof document includes valid-input evidence, invalid-input evidence, error-handling evidence, output evidence, limitations, and optional checkpoint results.
- Runtime log files are treated as generated evidence rather than source files.

## Supporting files

- [lab_proof.md](./lab_proof.md): Submission evidence and links
- [refactoring_checklist.md](./refactoring_checklist.md): Refactoring analysis
- [valid_product.json](./valid_product.json): Valid input example
- [invalid_product.json](./invalid_product.json): Validation failure example
- [product_requests.json](./product_requests.json): Batch input example
- [validated_product_listings.json](./validated_product_listings.json): Real JSON-batch listing output
- [test_helpers.py](./test_helpers.py): Local helper and verification examples

## Scope and limitations

This implementation does not include a circuit breaker. Circuit breakers are useful for long-running production services, but they are beyond the required lab scope. The retry wrapper also does not retry authentication, malformed-request, or permission errors because retrying those errors will not fix the underlying configuration or request.

The generated log file is runtime evidence and may be recreated each time the workflow runs; it is not required as source code for the submission.
