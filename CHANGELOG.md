# Changelog & Learning Log

**Week 2 — Day 2 | 8 December 2026**

## 01 — Project Setup

- Forked the Ironhack GitHub repository.
- Cloned the repository into VS Code.
- Created starter.py and products.json.
- Created a shared virtual environment for Week 2.
- Installed the required Python packages.

Learning:
A virtual environment isolates Python packages. A shared weekly environment avoids repeatedly installing the same packages for each daily lab, although separate projects may eventually require different dependencies.

## 02 — API Key and Security

Problem:
The original code contained a hardcoded API key placeholder.

Solution:
- Created a local .env file.
- Used python-dotenv to load environment variables.
- Retrieved the API key using os.getenv().
- Added .env to .gitignore.

Additional problem:
The ignore file was initially named gitignore instead of .gitignore.

Verification:
Used git check-ignore .env to confirm that the file was ignored.

Learning:
Never commit API keys to GitHub. Hidden configuration files require the correct filename.

## 03 — Deprecated AI Model

Problem:
The original GPT-4 model returned a 404 NotFoundError.

Solution:
Replaced gpt-4 with gpt-5-mini.

Result:
Successfully generated descriptions for three products.

Learning:
An API error can be caused by an unavailable model rather than incorrect Python code.

## 04 — Working Baseline

- Established a working version of starter.py.
- Copied starter.py to refactored.py.
- Preserved the working baseline before making structural changes.

Learning:
Always establish a working baseline before refactoring existing code.

## 05 — Pydantic Modernisation

Problem:
The original @validator produced a deprecation warning.

Solution:
Replaced @validator with @field_validator and added @classmethod.

Learning:
A deprecation warning does not necessarily stop a program, but it indicates that an older feature should be replaced.

## 06 — Helper Functions

Extracted five reusable helper functions:

- load_json_file()
- validate_product_data()
- create_product_prompt()
- parse_api_response()
- format_output()

Tested the application incrementally after extracting functions.

Learning:
Small functions with clear responsibilities make code easier to understand, test and reuse.

## 07 — Modularisation

Created four modular functions:

- load_and_validate_products()
- generate_description()
- process_products()
- save_results()

Simplified generate_product_descriptions() into an orchestrating function.

Learning:
An orchestrating function coordinates the workflow instead of performing every individual task itself.

## 08 — Error Handling

Implemented explicit handling for:

- FileNotFoundError
- JSONDecodeError
- ValidationError
- APIError
- APIConnectionError

Removed the original silent exception handling.

Design decisions:
- Skip invalid individual products.
- Stop execution when the input file cannot be loaded.
- Stop execution when an API or network request fails.
- Provide useful error messages before raising exceptions.

Learning:
Different errors require different responses. Not every error needs to stop the entire application.

## 09 — Unreachable Code

Problem:
A duplicate return statement remained after adding API error handling.

Solution:
Identified and removed the redundant statement.

Learning:
Code after an unconditional return or raise cannot be executed.

## 10 — Validation Testing

Created invalid_products.json with three products:

- P004: Negative price — rejected.
- P005: Missing name — rejected.
- P006: Valid product — accepted.

Result:
All three validation scenarios behaved as expected.

Learning:
Test both valid and invalid inputs. Individual functions can be tested without calling an external API.

## 11 — File Error Testing

Tested a nonexistent file:
- FileNotFoundError correctly reported.

Created malformed.json with a missing comma:
- JSONDecodeError correctly reported.
- Error location: line 6, column 7.

Learning:
Useful error messages reduce debugging time by identifying the location and cause of a problem.

## 12 — Mock Testing

Created test_api_errors.py using unittest.mock.

Simulated:
- API failure
- Network connection failure

Additional problem:
ModuleNotFoundError: No module named 'httpx'

Solution:
Installed httpx in the weekly virtual environment.

Result:
Both simulated error tests passed.

Learning:
Mock testing allows external service failures to be simulated without making real API requests or consuming API credits.

## 13 — Final Result

- Five helper functions extracted.
- Four modular functions created.
- Five error categories handled.
- Seven test scenarios passed.
- Original output structure preserved.
- API key kept outside the source code.

## 14 — Remaining Improvement Opportunities

- Add a requirements.txt file for reproducibility.
- Introduce structured logging.
- Implement retry logic for temporary API failures.
- Make the AI model configurable.
- Add automated assertions to the tests.
- Validate the overall JSON structure.
- Improve validation of AI-generated descriptions.

## Key Concepts Learned

- Virtual environments
- Environment variables
- Git ignore rules
- Technical debt
- Refactoring
- Helper functions
- Modularisation
- Type hints
- Pydantic validation
- Exception handling
- Unreachable code
- Mock testing
- Incremental development

## Main Takeaway

Same functionality. Better code.

Make small changes, test each change and make failures visible.

## 15. API Wrapper

- Created `api_wrapper.py` with a reusable
  `OpenAIWrapper` class.
- Separated API communication from the product
  processing logic.
- Centralised API key management and model
  configuration.
- Removed redundant imports and response parsing
  from `refactored.py`.
- Updated existing mock tests to match the new
  architecture.
- Verified live API communication and JSON output.

## 16. Retry Logic

- Implemented a maximum of three API attempts.
- Added exponential backoff with waiting times
  of one and two seconds.
- Disabled the OpenAI SDK's built-in retries
  to avoid duplicate retry mechanisms.
- Limited retries to selected potentially temporary
  connection, rate limit and server errors.
- Preserved error propagation after the final
  failed attempt.

## 17. Retry Testing and Debugging

- Created `test_retry.py` using simulated API
  responses.
- Encountered a TypeError because a standard
  Mock object does not support list indexing.
- Fixed the issue by explicitly creating a
  list of mock choices.
- Used assertions to verify the response and
  number of attempts.
- Successfully tested recovery after two failures.
- Successfully tested complete failure after
  three attempts.

## 18. Timeout Handling

- Configured a 30-second API request timeout.
- Corrected an indentation error in the constructor.
- Verified that normal API communication still works.
- Actual timeout behaviour was not explicitly tested.

## 19. Final Regression Testing

- Live API wrapper test: PASSED.
- Retry recovery test: PASSED.
- Complete failure test: PASSED.
- API error test: PASSED.
- Network error test: PASSED.

## Additional Concepts Learned

- API wrappers and separation of concerns
- Exponential backoff
- Retry limits and timeouts
- Mock response structures
- Assertions and regression testing

**Key takeaway:** A reliable application should
not only work when everything goes right, but
also handle situations when something goes wrong.