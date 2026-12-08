# Lab M2.02 - Python for Low Code: Refactoring with AI

**Student:** Isata Dionne Koroma
**Course:** AI Consulting & Integration
**Module:** Week 2 - Day 2
**Date:** 8 December 2026
**Selected Path:** Path 2 - Refactor Provided Starter Code

## Lab Goal

Refactor the provided product description generator into
maintainable, reusable, testable, and modular Python code
with comprehensive error handling.

## Step 1: Analyze the Starter Code

Original starter code: [product_generator.py](./product_generator.py)

### Analysis Questions

#### 1. What happens if products.json doesn't exist?

The program raises a FileNotFoundError.
There is no specific error handling or helpful suggestion
explaining how to resolve the problem.

#### 2. What happens if JSON is invalid?

The program raises a JSONDecodeError.
The error is not handled with a custom, helpful message.

#### 3. What happens if product validation fails?

The bare except block catches the error and uses pass.
Invalid products are silently skipped without showing
which fields are invalid or why validation failed.

#### 4. What happens if the API call fails?

The program raises an exception and stops processing.
There is no specific API or network error handling.

#### 5. What functions do multiple things?

The generate_product_descriptions() function handles
multiple responsibilities:

- Loading JSON data
- Validating products
- Creating prompts
- Calling the OpenAI API
- Parsing API responses
- Formatting output
- Saving results

#### 6. Where is code repeated that could be a helper function?

Prompt creation, response parsing, and output formatting
are performed for every product inside the loop.
These operations can be extracted into reusable helper
functions, even though the code is not duplicated.

### Refactoring Checklist

- [ ] Separate the monolithic function into smaller functions.
- [ ] Add file error handling.
- [ ] Add JSON parsing error handling.
- [ ] Replace silent validation failures.
- [ ] Add API and network error handling.
- [ ] Remove hardcoded API key configuration.
- [ ] Extract reusable helper functions.
- [ ] Add independent tests.

### Priority

1. Eliminate silent failures and improve error handling.
2. Separate responsibilities into modular functions.
3. Improve reusability, security, and testability.

## Step 2: Create Helper Functions

The original starter code was refactored into five reusable
helper functions in product_generator_refactored.py.

### Implemented Helper Functions

| Function                | Responsibility                       | Test Result |
| ----------------------- | ------------------------------------ | ----------- |
| load_json_file()        | Load and parse JSON data             | Passed      |
| validate_product_data() | Validate product data using Pydantic | Passed      |
| create_product_prompt() | Generate product prompts             | Passed      |
| parse_api_response()    | Extract API response content         | Passed      |
| format_output()         | Format the final output              | Passed      |

### Independent Testing

Test file: [test_helper_functions.py](./test_helper_functions.py)

Refactored code: [product_generator_refactored.py](./product_generator_refactored.py)

Input data: [products.json](./products.json)

Command executed:

```bash
python test_helper_functions.py
```

### Actual Terminal Output

```text
Test 1 passed: JSON file loaded successfully.
Test 2 passed: Product data validated successfully.
Test 3 passed: Product prompt created successfully.
Test 4 passed: API response parsed successfully.
Test 5 passed: Output formatted successfully.
```

### Results and Observations

All five independent tests passed successfully.

The API response was simulated to test response parsing
without making an external API call.

Additional error scenario testing will be performed
in the following steps.

### Checkpoint

- [x] Helper functions extracted.
- [x] Each helper function tested independently.
- [x] All five initial tests passed.

### Learning Reflection

Helper functions improve reusability, testability,
and maintainability by separating specific tasks
into smaller, focused functions.

## Step 3: Modularize Functions

The original monolithic function was separated into smaller,
focused functions with individual responsibilities.

| Function                     | Responsibility                             |
| ---------------------------- | ------------------------------------------ |
| load_and_validate_products() | Load and validate product data             |
| generate_description()       | Generate descriptions using the OpenAI API |
| process_products()           | Coordinate individual product processing   |
| save_results()               | Save generated descriptions to a JSON file |
| main()                       | Orchestrate the complete workflow          |

The main function coordinates the workflow without performing
all operations itself.

### Checkpoint

- [x] Functions have clear responsibilities.
- [x] API calls are separated from validation and file operations.
- [x] The main function orchestrates the workflow.

## Step 4: Add Error Handling (CRITICAL)

### Critical Principle

DO NOT FAIL SILENTLY - FAIL AND SHOW US WHERE.

The refactored code provides informative error messages
according to Ironhack's three requirements:

- WHAT went wrong: Error type and error message.
- WHERE it went wrong: Function name, file path, line number
  or product identifier, depending on the error.
- WHY it went wrong: Context and helpful suggestions.

### Implemented Error Handling

| Error Type         | Implementation                                                  |
| ------------------ | --------------------------------------------------------------- |
| FileNotFoundError  | Reports missing file, current directory and suggestion          |
| JSONDecodeError    | Reports filename, line, column and syntax error                 |
| ValidationError    | Reports product ID, invalid fields and validation messages      |
| APIError           | Reports product details, error type, status code and suggestion |
| APIConnectionError | Reports connection failure and helpful suggestion               |
| APITimeoutError    | Reports request timeout and helpful suggestion                  |
| OSError            | Reports file-saving errors and permission suggestions           |

Individual product API failures are reported without silently
discarding the error. Processing continues with the remaining
products.

### Secure API Configuration

- Created a local .env file for the API key.
- Added .env to .gitignore.
- Verified the exclusion using git check-ignore.
- Loaded environment variables using load_dotenv().
- Verified API key availability without displaying the key.

Actual verification output:

```text
API key loaded: True
```

The API key is not included in the repository.

### Checkpoint

- [x] Required error handlers implemented.
- [x] Error messages identify WHAT, WHERE and WHY.
- [x] Individual product API failures are handled.

## Step 5: Test Your Refactored Code

### Test Summary

| Test | Input or Scenario                       | Result |
| ---- | --------------------------------------- | ------ |
| 1    | Valid products.json                     | Passed |
| 2    | Missing missing.json file               | Passed |
| 3    | Invalid JSON syntax in malformed.json   | Passed |
| 4    | Invalid data in invalid_products.json   | Passed |
| 5    | Simulated APIError                      | Passed |
| 6    | Simulated connection and timeout errors | Passed |

All six planned test scenarios passed.

### Test 1: Valid JSON File

Command executed:

```bash
python product_generator_refactored.py
```

Input: [products.json](./products.json)

The program successfully generated descriptions for
all three original products:

- P001: Wireless Bluetooth Headphones
- P002: Smart Watch
- P003: Laptop Stand

Final output: [results.json](./results.json)

Result: PASSED.

### Test 2: Missing File

Command executed:

```bash
python -c "from product_generator_refactored import load_json_file; load_json_file('missing.json')"
```

Observed error message:

```text
ERROR in load_json_file(): FileNotFoundError
Location: File 'missing.json' not found
Suggestion: Check that the file path is correct
```

The program also displayed the current directory.

Result: PASSED.

### Test 3: Invalid JSON Syntax

Input: [malformed.json](./malformed.json)

Command executed:

```bash
python -c "import sys; sys.tracebacklimit=0; from product_generator_refactored import load_json_file; load_json_file('malformed.json')"
```

Actual error message:

```text
ERROR in load_json_file(): JSONDecodeError
Location: File 'malformed.json', line 5, column 7
Message: Expecting ',' delimiter
Suggestion: Check JSON syntax at line 5
```

The missing comma was intentional.

Result: PASSED.

### Test 4: Invalid Product Data

Input: [invalid_products.json](./invalid_products.json)

Command executed:

```bash
python -c "from product_generator_refactored import load_and_validate_products; print(load_and_validate_products('invalid_products.json'))"
```

Observed validation results:

- P001: Price must be positive.
- P002: Name field required.

Final output:

```text
[]
```

Both invalid products were correctly rejected.

Result: PASSED.

### Test 5: API Errors

Test file: [test_error_handling.py](./test_error_handling.py)

Command executed:

```bash
python test_error_handling.py
```

Observed error details:

```text
ERROR in generate_description(): APIError
Product: Wireless Bluetooth Headphones (ID: P001)
Error type: APIError
Status code: N/A
Message: Simulated API error
Suggestion: Check API key, rate limits, or try again later
Test 5 passed: API error handled successfully.
```

The API error was simulated using unittest.mock.

Result: PASSED.

### Test 6: Network Errors

Both connection failures and request timeouts were
simulated using unittest.mock.

Actual test confirmation messages:

```text
Passed: APIConnectionError handled successfully.
Passed: APITimeoutError handled successfully.
Test 6 passed: Network errors handled successfully.
```

The program displayed the affected product, error type,
error message and helpful troubleshooting suggestions.

Result: PASSED.

## Technical Troubleshooting

### Failure Encountered

During the initial live API test, the program encountered:

```text
TypeError: process() takes no keyword arguments
```

The traceback indicated a response decompression problem
inside the httpx2 package.

### Investigation

The active Python environment was using Brotli 1.0.9.

### Resolution

Brotli was reinstalled using:

```bash
python -m pip install --no-cache-dir --force-reinstall "brotli==1.2.0"
```

The installed version was verified using:

```bash
python -c "import brotli; print(brotli.__version__)"
```

Actual output:

```text
1.2.0
```

The subsequent live API test successfully generated
descriptions for all three products.

### Technical Adaptations

- Updated Brotli from 1.0.9 to 1.2.0.
- Used gpt-4o-mini instead of the original gpt-4 model.
- Used python-dotenv for secure API key loading.
- Used simulated API and network errors for controlled testing.

### Remaining Limitations

The original Pydantic @validator syntax produces a
deprecation warning. The program still works, but future
maintenance should consider migrating to field_validator.

The malformed.json file intentionally contains invalid JSON
and therefore produces a VS Code formatting error.

The simulated error tests verify the implemented handlers,
but do not reproduce an actual external service outage.

## Final Deliverables

| File                                                                 | Purpose                            |
| -------------------------------------------------------------------- | ---------------------------------- |
| [product_generator.py](./product_generator.py)                       | Original starter code              |
| [product_generator_refactored.py](./product_generator_refactored.py) | Refactored implementation          |
| [products.json](./products.json)                                     | Original input data                |
| [results.json](./results.json)                                       | Generated product descriptions     |
| [invalid_products.json](./invalid_products.json)                     | Validation test data               |
| [malformed.json](./malformed.json)                                   | JSON syntax error test data        |
| [test_helper_functions.py](./test_helper_functions.py)               | Independent helper function tests  |
| [test_error_handling.py](./test_error_handling.py)                   | API and network error tests        |
| [.gitignore](./.gitignore)                                           | Repository security and exclusions |

## Learning Reflection

This lab demonstrated how refactoring improves code
maintainability, reusability, testability and robustness.

Separating responsibilities into smaller functions made
the code easier to understand, test and troubleshoot.

Comprehensive error handling helped identify what failed,
where it failed and why it failed.

Independent testing verified individual functions before
testing the complete workflow.

### Reusable Rule for the Next Lab

Do not fail silently. Separate responsibilities, test each
function independently and always provide informative
error messages.

## Mandatory Path Completion

- [x] Step 1: Analyze the Starter Code
- [x] Step 2: Create Helper Functions
- [x] Step 3: Modularize Functions
- [x] Step 4: Add Error Handling
- [x] Step 5: Test Your Refactored Code

Five independent helper function tests passed.

Six workflow and error-handling test scenarios passed.

Optional advanced exercises are not included in this
mandatory Path 2 implementation.
