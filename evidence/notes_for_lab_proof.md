# Notes for lab_proof.md (collected while working)

## Setup
- Path 2 (provided starter code); M1.05 code (image -> listing) did not fit the JSON product setup
- Python 3.14, conda env `ironhack`, openai 3.46.0, pydantic 2.14.3, python-dotenv 1.2.4
- Model `gpt-4o-mini` instead of `gpt-4` (starter) -> cheaper; set once in `MODEL` constant
- API key moved from source code to `.env` (ignored by git, checked with `git check-ignore -v .env`)

## Deviations from the lab text
- Lab says a missing file makes the program "just stop with no message". In reality Python prints a
  traceback - but it doesn't say which path was tried or what to do.
- Starter uses Pydantic v1 `@validator` -> replaced by `Field(gt=0, min_length=1)` (Pydantic v2)

## Limitations / failures observed
1. Original prompt -> very long, Markdown-heavy descriptions (`**Introducing ...**`, bullet lists);
   the prompt said nothing about length or format.
2. Hallucinated details: headphones description mentions "plush ear cushions and an adjustable
   headband" - not in the input features (same issue as in lab M1.05).
3. After Step 3 (before Step 4): no per-product error handling -> a network error on product 2
   would crash the run and lose product 1 too (results only saved at the very end).

## Step 4 evidence
- `step4_test_errors_output.txt`: 7 simulated error cases (network, timeout, 429, empty answer,
  401, 404, save into missing folder). Case A = WiFi scenario: P002 skipped, P001 + P003 kept.
- `step4_real_auth_error.txt`: REAL 401 with `OPENAI_API_KEY=sk-wrong`. Location shows both our
  line (`generate_description`, line 352) and where the library raised it (`_base_client.py`).
  Batch stops after the first 401, no empty output file is written.
- Design decisions: skip a failed product and continue; stop the batch only on 401; save partial
  results; `max_retries=0` so the openai library does not retry silently; 30 s timeout.

## Prompt improvement (after Step 4)
- Added rules to PROMPT_TEMPLATE: 60-90 words, one paragraph, plain text, use ONLY given info.
- Only one constant changed -> shows the benefit of the Step 2 refactoring (config in one place).
- Result: 4/4 descriptions 69-87 words, 1 paragraph, no Markdown, no invented features
  (was 223-314 words, 7-12 paragraphs, Markdown). Details + remaining issues: `prompt_comparison.md`.

## Step 5 evidence - all 4 test cases from the lab
| Test case | Result | Evidence |
|---|---|---|
| valid.json | 3/3 descriptions saved | `prompt_v2_runs_output.txt`, `prompt_v2_results_valid.json` |
| invalid_data.json | 3 products reported with ID + field + reason, 1/4 processed | `prompt_v2_runs_output.txt` |
| missing.json | ERROR in load_json_file(): FileNotFoundError, path + cwd, exit code 1 | `step5_end_to_end_errors.txt` |
| malformed.json | ERROR in load_json_file(): JSONDecodeError, line 7 col 7, exit code 1 | `step5_end_to_end_errors.txt` |
| API errors | 7 simulated + 1 real 401 | `step4_test_errors_output.txt`, `step4_real_auth_error.txt` |

## Step 6 evidence - OpenAIWrapper (openai_wrapper.py)
- `step6_retry_tests_output.txt`: retry + exponential backoff (1 s, 2 s) with fake client.
  Temporary errors (network, timeout, 429, 5xx) retried; permanent ones (401, 404, empty answer) not.
- Found while testing: after the 3rd failed attempt no "Attempt 3/3" line was printed (only the
  ERROR "after 3 attempts") -> confusing. Fixed in Step 7: "No attempts left - giving up" /
  "Permanent error - not retrying".

## Step 7 evidence - logging
- `step7_logging_output.txt`: console output with logging (tests + real run)
- `step7_example_run.log`: real log file. Shows timestamp, level, module, function:line for every
  message + DEBUG details only in the file: full prompt, description with word count (75),
  token usage (prompt=99, completion=92), API call duration visible via timestamps (~2.4 s).
- logs/ is in .gitignore (one file per run); this example is kept in evidence/.
