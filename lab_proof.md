# Lab Proof — M2.02: Python for Low Code

**Author:** Soma Deb Das  
**Date:** 8 December 2026  
**Selected path:** Path 2 — Refactor Provided Starter Code

## 1. Goal and Deliverable

Refactor a monolithic AI-powered product description generator into a modular, maintainable and independently testable application with explicit error handling.

The final implementation preserves the original product generation workflow while introducing reusable helper functions, structured validation, fault tolerance, API retries and application logging.

### Main Artifacts

| Artifact | Description |
|---|---|
| [Original starter code](product_generator_starter.py) | Baseline implementation retained for comparison |
| [Refactoring notebook](product_generator_refactoring.ipynb) | Incremental implementation, experiments and learning observations |
| [Final Python application](product_generator_refactored.py) | Consolidated standalone implementation |
| [Automated test suite](test_product_generator.py) | 24 independent automated tests |
| [Refactoring checklist](refactoring_checklist.md) | Identified issues, corrective actions and verification status |

## 2. Refactoring Approach

### Before and After

| Area | Original implementation | Refactored implementation |
|---|---|---|
| Architecture | Single monolithic function | Five prescribed helpers, four modular functions and orchestration |
| Validation | Silent rejection of invalid records | Explicit Pydantic validation diagnostics |
| Error handling | Limited or absent | Contextual exception handling |
| API integration | Direct API invocation | Reusable wrapper with timeout and retries |
| Failure recovery | Processing interrupted by an API failure | Individual failures recorded; remaining products processed |
| Configuration | Hardcoded credential placeholder and output path | Environment credentials and configurable paths |
| Observability | No persistent audit trail | Timestamped application logs |
| Testing | Difficult to isolate operations | Dependency injection, mocks and automated tests |

### Final Workflow

```text
JSON input
    |
    v
Load and validate products
    |
    v
Process valid products individually
    |
    +-- Create product prompt
    +-- OpenAIWrapper
    |      +-- API invocation
    |      +-- Timeout handling
    |      +-- Bounded retries
    |      +-- Parse response
    +-- Format output or record failure
    |
    v
Save JSON results
    |
    v
Verify output and report execution status

Structured logging across all major operations
```

## 3. Actual Execution: Input, Evidence and Output

### 3.1 Input

Input file: [products.json](products.json)

Example input record:

```json
{
  "id": "P001",
  "name": "Wireless Bluetooth Headphones",
  "category": "Electronics",
  "price": 99.99,
  "features": [
    "Bluetooth 5.0",
    "Noise Cancelling",
    "30hr Battery",
    "Comfortable Fit"
  ]
}
```

The input contains three products: Wireless Bluetooth Headphones, Smart Watch and Laptop Stand.

### 3.2 Execution Command

```bash
python product_generator_refactored.py
```

Execution configuration:

| Parameter | Value |
|---|---|
| Execution date | 8 December 2026 |
| Execution type | Live OpenAI API |
| Model | gpt-4o-mini |
| Maximum API attempts | 3 per product |
| Timeout configuration | 30 seconds |
| Input | products.json |
| Output | evidence/final_results.json |

### 3.3 Actual Execution Evidence

The following lines were captured from the successful standalone execution:

```text
Processing summary: Total=3, Successful=3, Failed=0
Saved 3 records to final_results.json
Workflow completed. Total output records: 3
Final execution summary: Total=3, Successful=3,
Failed=0, Output verified=True, Duration=24.39s
OVERALL STATUS: PASS
```

The excerpt has been shortened for readability, removing timestamps and absolute local directory paths.

Full evidence:

- [Final execution trace](evidence/final_execution_trace.txt)
- [Timestamped application log](evidence/product_generator_20261208_171010.log)
- [Automated test results](evidence/final_test_results.txt)

### 3.4 Final Output

### 3.4 Final Output

Output file: [final_results.json](evidence/final_results.json)

The standalone application successfully generated descriptions for all three products.

#### Actual Generated Output — P001

The following JSON record was retrieved directly from the final output file:

```json
{
  "product_id": "P001",
  "name": "Wireless Bluetooth Headphones",
  "description": "**Product Description: Wireless Bluetooth Headphones**\n\nElevate your audio experience with our Wireless Bluetooth Headphones, designed for music lovers and on-the-go listeners alike. Priced at just $99.99, these headphones combine cutting-edge technology with exceptional comfort to provide an unparalleled listening experience.\n\nFeaturing advanced Bluetooth 5.0 technology, you can enjoy seamless connectivity with your devices, ensuring crystal-clear sound quality without the hassle of tangled wires. The noise-cancelling feature allows you to immerse yourself fully in your favorite tracks by blocking out distracting background noise, making these headphones perfect for commuting, working, or simply relaxing at home.\n\nWith an impressive 30-hour battery life, you can count on these headphones to keep the music going all day long\u2014no need to worry about constant recharging. Plus, their comfortable fit means you can wear them for hours without discomfort, whether you're tackling your daily activities or enjoying a long listening session.\n\nUpgrade your audio game with our Wireless Bluetooth Headphones and experience the freedom of wireless listening combined with rich, immersive sound. Don\u2019t miss out on this essential addition to your electronics collection!"
}
```

#### Output Assessment

| Criterion | Observation |
|---|---|
| Product identifier | P001 correctly preserved |
| Product name | Correctly preserved |
| Price | $99.99 correctly retained |
| Bluetooth specification | Bluetooth 5.0 correctly retained |
| Noise cancelling | Included |
| Battery life | 30 hours correctly retained |
| Comfortable fit | Included |
| Output structure | Valid JSON |
| Factual grounding | Partial — unsupported sound-quality claims remain |

The generated description preserves the supplied product specifications. However, phrases such as "crystal-clear sound quality" and "rich, immersive sound" are not substantiated by the input data.

Technical execution success must therefore be distinguished from factual content accuracy.

#### Independent Output Verification

```text
PASS: Final output file exists.
PASS: Three product records generated.
PASS: Correct product identifiers.
PASS: Correct product names.
PASS: All descriptions are non-empty.
PASS: No failed product records.

OVERALL OUTPUT VALIDATION: PASS
```

The complete output for all three products is available in [final_results.json](evidence/final_results.json).

**Result:** Three successful descriptions, zero failed records and six out of six technical output validation checks passed.

### 3.5 Execution Results

| Metric | Actual result |
|---|---:|
| Products processed | 3 |
| Successful descriptions | 3 |
| Failed descriptions | 0 |
| Technical success rate | 100% |
| Execution duration | 24.39 seconds |
| Output verification | PASS |
| Independent output checks | 6/6 passed |
| Automated tests | 24/24 passed |

The complete generated descriptions are available in the linked final output JSON file.

### 3.6 Earlier Notebook Execution

The initial notebook implementation also successfully processed all three products in 12.89 seconds.

- [Initial execution trace](evidence/execution_trace.txt)
- [Initial generated output](evidence/results.json)

The two execution durations are individual observations, not a controlled performance benchmark.

## 4. Testing and Verification

The consolidated standalone application passed all 24 automated tests in 0.120 seconds.

| Test category | Tests passed |
|---|---:|
| Helper functions | 11/11 |
| Modular workflow | 7/7 |
| API wrapper and security | 5/5 |
| Application logging | 1/1 |
| **Total** | **24/24** |

### Failure Scenarios

| Scenario | Expected handling | Evidence |
|---|---|---|
| Missing file | Report location and raise exception | [File validation tests](evidence/file_validation_tests.txt) |
| Malformed JSON | Report line and column | [File validation tests](evidence/file_validation_tests.txt) |
| Invalid product | Report invalid fields and reject record | [File validation tests](evidence/file_validation_tests.txt) |
| API failure | Report context and exception | [API error tests](evidence/api_error_tests.txt) |
| Connection failure and timeout | Explicit error diagnostics | [API error tests](evidence/api_error_tests.txt) |
| Individual product failure | Record failure and continue | [Partial failure test](evidence/partial_failure_test.txt) |
| File-writing failure | Report output location and reason | [File-writing test](evidence/file_writing_test.txt) |
| Retry recovery and exhaustion | Bounded attempts and exponential backoff | [Wrapper tests](evidence/wrapper_retry_test.txt) |

Complete automated test evidence: [final_test_results.txt](evidence/final_test_results.txt).

The API error and network failure scenarios use simulated exceptions. The successful notebook and standalone executions use actual OpenAI API calls.

## 5. Optional Enhancements

### API Wrapper

The reusable OpenAIWrapper implements:

- Three maximum attempts, including the initial request.
- Configurable 30-second SDK timeout.
- Exponential backoff with scheduled waits of one and two seconds.
- Retries for selected temporary API failures.
- Immediate propagation of permanent authentication errors.
- Credential sanitization in API diagnostics.

The integration tests use mocked responses to avoid unnecessary API charges.

### Structured Logging

Logging records file operations, validation results, API attempts, retries, successful processing, output persistence and errors.

An initial logging integration test passed only six of nine checks.

**Root cause:** Runtime diagnostics identified eight functions still using older definitions without logging.

**Corrective action:** Re-executed the updated definitions in the correct dependency order.

| Verification | Initial | Corrected |
|---|---:|---:|
| Functions referencing logger | 2/10 | 10/10 |
| Logging integration checks | 6/9 | 9/9 |

Evidence: [Logging integration audit trail](evidence/product_generator_20261208_162926.log).

This demonstrated the importance of execution order and runtime state when incrementally refactoring Jupyter notebooks.

## 6. Final Output

The final standalone execution generated three successful product descriptions:

- P001 — Wireless Bluetooth Headphones
- P002 — Smart Watch
- P003 — Laptop Stand

Independent output validation confirmed:

- Output file exists.
- Exactly three product records are present.
- Product identifiers are correct.
- Product names are correct.
- All descriptions are non-empty.
- No failed product records are present.

**Final output validation: 6/6 passed.**

See [final_results.json](evidence/final_results.json).

## 7. Limitations and Residual Risks

Successful API execution does not guarantee factual accuracy.

Manual review of the initial live output identified unsupported product claims. For example, the Smart Watch description interpreted water resistance as swimming suitability without supporting technical specifications.

Additional limitations:

- Mock-based failure tests verify application behaviour, not actual external service outages.
- A 24/24 test pass rate does not represent exhaustive code coverage.
- Some rate-limit errors, such as exhausted account quota, cannot be resolved through retries.
- Credential sanitization reduces exposure risk but cannot guarantee removal of every possible sensitive value.
- The application processes products sequentially and has not been evaluated at production scale.

A future enhancement would introduce factual output validation and human approval before publishing product descriptions.

## 8. Reproduction Instructions

Install the required Python packages if they are not already available:

```bash
python -m pip install openai pydantic python-dotenv httpx
```

Configure `OPENAI_API_KEY` securely through an environment variable or an untracked `.env` file.

Run the automated offline tests:

```bash
python -m unittest -v test_product_generator
```

Run the standalone application:

```bash
python product_generator_refactored.py
```

The standalone application requires API credentials and makes live API requests.

## 9. Learning Reflection and CFU

**Goal and artifact:** Transform a difficult-to-maintain script into a modular, independently testable Python application.

**Run evidence:** The final standalone application processed all three supplied products successfully in 24.39 seconds.

**Final output:** Verified JSON descriptions, timestamped execution logs and 24 passing automated tests.

**Failure and limitation:** Initial logging verification failed three checks because older function definitions remained active. Correcting execution order resolved the issue. Generated descriptions may still contain unsupported claims.

**Reusable rule:** Separate responsibilities, validate inputs explicitly, isolate external dependencies, test failure paths and verify actual outputs before declaring success.

## 10. Conclusion

The selected Path 2 implementation addresses the mandatory refactoring objectives and the optional API wrapper and logging enhancements.

Optional Step 8, involving a separate previous lab, was intentionally excluded.

Final results:

- Automated tests: 24/24 passed.
- Logging verification: 9/9 passed.
- Standalone output validation: 6/6 passed.
- Live product generation: 3/3 successful.

The refactored application is more maintainable, observable and independently testable than the original starter implementation.