# Refactoring Checklist

## 1. Repeated Code

- Problem: Product listing prompts are constructed
  in three different places.
- Impact: Difficult to maintain consistently.
- Solution: Extract a reusable create_product_prompt()
  helper function.
- Priority: High.

## 2. Mixed Responsibilities

- Problem: load_and_validate_product() combines
  file loading, parsing and validation.
- Impact: Difficult to test tasks independently.
- Solution: Separate into load_json_file() and
  validate_product_data().
- Priority: High.

## 3. Insufficient Error Handling

- Problem: Missing file errors are not handled,
  and existing error messages lack context.
- Impact: Difficult to identify and resolve errors.
- Solution: Handle all required error types explicitly
  and include function name, error type, context
  and helpful suggestions.
- Priority: High.

## 4. Monolithic Functions

- Problem: handle_client_request() performs
  multiple operations within one function.
- Impact: Difficult to test and maintain.
- Solution: Extract individual operations into
  smaller functions and call them from the handler.
- Priority: High.

## 5. Hardcoded Values

- Problem: Model names are specified directly
  in API calls.
- Impact: Difficult to update consistently.
- Solution: Define the model name centrally
  and reuse it throughout the code.
- Priority: Medium.

## 6. Silent Failures

- Problem: Dataset loading catches all exceptions
  and falls back without reporting the original error.
- Impact: The root cause is difficult to identify.
- Solution: Catch specific exceptions and provide
  informative error messages.
- Priority: High.