"""
Product Description Generator - REFACTORED VERSION

Refactored from starter_code.py following the lab steps:
  Step 2: helper functions (small, reusable, testable)
  Step 3: modular functions (one responsibility each) + main()
  Step 4: error handling that shows WHAT / WHERE / WHY
  Step 6: OpenAI wrapper class with retry logic (in openai_wrapper.py)
  Step 7: logging - every run is recorded with timestamps in logs/*.log

Usage:
  python product_generator_refactored.py                       # data/products.json -> results.json
  python product_generator_refactored.py data/invalid_products.json
  python product_generator_refactored.py <input.json> <output.json>

Core principle: DO NOT FAIL SILENTLY - FAIL AND SHOW US WHERE.
"""

import json
import logging
import os
import sys
import traceback
from datetime import datetime
from typing import List, Optional

from dotenv import load_dotenv
from openai import (
    APIError,             # base class of all OpenAI errors below
    APIConnectionError,   # network problem: no internet, DNS, connection refused
    APITimeoutError,      # network problem: server did not answer in time
    APIStatusError,       # server answered with an error status code (4xx / 5xx)
    AuthenticationError,  # 401: wrong or missing API key
    RateLimitError,       # 429: too many requests or no credit left
)
from pydantic import BaseModel, Field, ValidationError

# Step 6: everything about talking to OpenAI (retries, timeout, parsing the
# response) lives in its own module now.
from openai_wrapper import OpenAIWrapper, parse_api_response

# Step 7: one logger for this module. Instead of print() we now call
# logger.info(...), logger.warning(...), logger.error(...), logger.debug(...).
# Where these messages end up (console, log file) is decided ONCE in setup_logging().
logger = logging.getLogger("product_generator")


# =============================================================================
# CONFIGURATION
# -----------------------------------------------------------------------------
# All values that were hardcoded somewhere inside the starter code now live
# in ONE place at the top. If we want another model or output file, we only
# change it here instead of searching through the code.
# =============================================================================

MODEL = "gpt-4o-mini"            # starter used "gpt-4" (older + much more expensive)
API_TIMEOUT_SECONDS = 30         # give up on one API call after 30 s instead of hanging forever
MAX_ATTEMPTS = 3                 # Step 6: tries per product for temporary errors (1 + 2 retries)
RETRY_BASE_DELAY = 1.0           # Step 6: wait 1 s before the 1st retry, then 2 s, 4 s, ...
LOG_DIR = "logs"                 # Step 7: one log file per run is written into this folder
DEFAULT_INPUT_PATH = "data/products.json"
DEFAULT_OUTPUT_PATH = "results.json"

# The prompt template is a constant now (was an inline f-string in the loop).
# The {placeholders} get filled in by create_product_prompt().
#
# Improved after the first real runs (see evidence/notes_for_lab_proof.md):
# the original prompt ("Generate a compelling product description.") gave
# very long, Markdown-heavy texts and the model invented details that were
# not in the input (e.g. "plush ear cushions"). The rules below fix length,
# format and tell the model to stick to the given facts.
PROMPT_TEMPLATE = """Write a product description for an online shop.

Product information:
Name: {name}
Category: {category}
Price: ${price:.2f}
Features: {features}

Rules:
- 60 to 90 words, one single paragraph
- Plain text only: no Markdown, no headings, no bullet points, no emojis
- Use ONLY the information above. Do not invent materials, sizes or extra features.
- Persuasive but factual tone"""


# =============================================================================
# DATA MODEL
# -----------------------------------------------------------------------------
# Same fields as in the starter code, but written in Pydantic v2 style.
# The starter used the old v1 decorator `@validator`. Instead we use the
# `Field` helper, which puts the rules directly next to each field:
#   - min_length=1 -> empty strings like "" are rejected
#   - gt=0         -> "greater than 0", replaces the custom price validator
# =============================================================================

class Product(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    price: float = Field(gt=0)
    features: List[str] = []


# =============================================================================
# HELPER FUNCTIONS (Step 2)
# -----------------------------------------------------------------------------
# Each helper does exactly ONE small job. That makes them:
#   - reusable: e.g. load_json_file() works for any JSON file, not just products
#   - testable: we can test each one alone, most of them without calling the API
# =============================================================================

def setup_logging(log_dir: Optional[str] = LOG_DIR) -> Optional[str]:
    """
    Configure logging ONCE for the whole program (Step 7).

    Two "handlers" decide where log messages go:
      - Console: level INFO and up, message only -> looks like the old print() output
      - File   : level DEBUG and up (= everything), with timestamp, level,
                 module, function and line number -> full audit trail of the run

    Log levels from least to most important:
      DEBUG   details for troubleshooting (full prompt, response size, tokens)
      INFO    normal progress ("Saved 3 results")
      WARNING something went wrong but the run continues (product skipped, retry)
      ERROR   a step failed (with our WHAT / WHERE / WHY message)

    Pass log_dir=None to log to the console only (used by the test scripts).
    Returns the path of the log file (or None).
    """
    root = logging.getLogger()          # the "root" logger collects messages from ALL loggers
    root.setLevel(logging.DEBUG)
    root.handlers.clear()               # avoid duplicate lines if called twice

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter("%(message)s"))
    root.addHandler(console)

    log_path = None
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
        # new file per run, e.g. logs/product_generator_20261128_150102.log
        log_path = os.path.join(log_dir, f"product_generator_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        # %(funcName)s:%(lineno)d writes the function + line of every log call
        # -> the log file itself shows WHERE each message came from
        file_handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(levelname)-7s - %(name)s - %(funcName)s:%(lineno)d - %(message)s"
        ))
        root.addHandler(file_handler)

    # The openai / HTTP libraries have their own loggers. Their INFO/DEBUG
    # messages would flood our console and file, so we only let warnings through.
    for noisy in ("openai", "httpx", "httpcore", "httpx2", "httpcore2"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    return log_path


def format_error(function_name: str, error_type: str, location: str,
                 message: str, suggestion: str) -> str:
    """
    Build an error message in the ONE standard format used everywhere.

    Having this as a helper means every error in the program looks the same,
    and nobody can "forget" to include the location or a suggestion.
    """
    return (
        f"ERROR in {function_name}(): {error_type}\n"
        f"  Location: {location}\n"
        f"  Message: {message}\n"
        f"  Suggestion: {suggestion}"
    )


def get_error_origin(exc: BaseException) -> str:
    """
    Return WHERE an exception was raised: file name, line number and function.

    Python stores this in the exception's traceback (exc.__traceback__).
    traceback.extract_tb() turns it into a list of frames (one per function
    call). We show two things:
      - "line ..." : the last line in OUR file that was involved
      - "raised in": the line where the error was actually created, if that is
                     somewhere else (e.g. deep inside the openai library)
    Example: "line 268 in generate_description (raised in _base_client.py, line 1024)"
    """
    frames = traceback.extract_tb(exc.__traceback__)
    if not frames:
        return "unknown location"

    this_file = os.path.abspath(__file__)
    own_frames = [f for f in frames if os.path.abspath(f.filename) == this_file]
    raised = frames[-1]
    raised_text = f"{os.path.basename(raised.filename)}, line {raised.lineno}, in {raised.name}"

    if not own_frames:
        return raised_text
    own = own_frames[-1]
    own_text = f"{os.path.basename(own.filename)}, line {own.lineno}, in {own.name}"
    if own is raised:
        return own_text
    return f"{own_text} (raised in {raised_text})"


def load_json_file(file_path: str) -> dict:
    """
    Load and parse a JSON file.

    Returns the parsed data. If the file is missing or the JSON is broken,
    a clear error message is printed AND the exception is re-raised
    (`raise`), so the program does not continue with bad data.
    """
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    except FileNotFoundError:
        logger.error(format_error(
            "load_json_file", "FileNotFoundError",
            location=f"File '{file_path}' (looked in: {os.getcwd()})",
            message="The file does not exist.",
            suggestion="Check the file path and that you run the script from the repo folder.",
        ))
        raise  # re-raise: we SHOWED the error, now we still stop

    except json.JSONDecodeError as e:
        # JSONDecodeError knows exactly where the syntax error is:
        # e.lineno = line, e.colno = column, e.msg = what is wrong
        logger.error(format_error(
            "load_json_file", "JSONDecodeError",
            location=f"File '{file_path}', line {e.lineno}, column {e.colno}",
            message=e.msg,
            suggestion=f"Check the JSON syntax at line {e.lineno} (missing comma or quote? trailing comma?).",
        ))
        raise


def extract_product_list(data: dict, file_path: str) -> list:
    """
    Get the list under the "products" key and check its structure.

    Fixes a hidden silent failure of the starter code:
    `data.get('products', [])` returned an empty list if the key was missing,
    so the program "succeeded" with 0 products and nobody noticed.
    """
    if not isinstance(data, dict) or "products" not in data:
        msg = format_error(
            "extract_product_list", "KeyError",
            location=f"File '{file_path}'",
            message='The top-level key "products" is missing.',
            suggestion='The file must look like: {"products": [ {...}, {...} ]}',
        )
        logger.error(msg)
        raise KeyError("products")

    products = data["products"]
    if not isinstance(products, list):
        msg = format_error(
            "extract_product_list", "TypeError",
            location=f"File '{file_path}', key \"products\"",
            message=f'"products" must be a list, but is a {type(products).__name__}.',
            suggestion='Wrap the products in square brackets: "products": [ ... ]',
        )
        logger.error(msg)
        raise TypeError('"products" must be a list')

    return products


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """
    Validate ONE product with Pydantic.

    Returns a Product if the data is valid, otherwise None.
    Unlike the starter code (`except: pass`), we print WHICH product failed
    and WHICH fields are wrong and WHY. We return None instead of raising,
    because one bad product should not stop all the good ones.
    """
    try:
        return Product(**product_dict)

    except ValidationError as e:
        # e.errors() is a list with one entry per broken field, e.g.
        # {'loc': ('price',), 'msg': 'Input should be greater than 0', ...}
        field_lines = "\n".join(
            f"    - {'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
            for err in e.errors()
        )
        logger.error(format_error(
            "validate_product_data", "ValidationError",
            location=f"Product ID: {product_dict.get('id', 'unknown')}",
            message=f"Invalid fields:\n{field_lines}",
            suggestion="Fix the invalid fields above in the input JSON. This product is skipped.",
        ))
        return None


def create_product_prompt(product: Product) -> str:
    """
    Build the OpenAI prompt for one product from PROMPT_TEMPLATE.

    Pure function: no API call, no file access -> trivially testable.
    """
    return PROMPT_TEMPLATE.format(
        name=product.name,
        category=product.category,
        price=product.price,
        # "None listed" instead of an empty line if a product has no features
        features=", ".join(product.features) if product.features else "None listed",
    )


# parse_api_response() moved to openai_wrapper.py in Step 6 (imported at the top).


def format_output(product: Product, description: str) -> dict:
    """
    Build the final result record for one product.

    Same three fields as in the starter code, so results.json keeps the
    same structure as before the refactoring.
    """
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }


# =============================================================================
# MODULAR FUNCTIONS (Step 3)
# -----------------------------------------------------------------------------
# The starter code had ONE function doing six jobs. Now every job has its own
# function, and each one USES the helpers from Step 2:
#
#   create_client()               -> only: build the API client (OpenAIWrapper) from .env
#   load_and_validate_products()  -> only: file in, list of valid Products out
#   generate_description()        -> only: ONE product in, ONE description out (API)
#   process_products()            -> only: loop over products, collect results
#   save_results()                -> only: write results to a file
#   main()                        -> only: call the steps above in the right order
# =============================================================================

def create_client() -> OpenAIWrapper:
    """
    Create the API client (our OpenAIWrapper) with the key from the .env file.

    Fixes the hardcoded API key of the starter code: the key is no longer
    in the source code, so it can never end up on GitHub.
    """
    load_dotenv()  # reads .env and puts its values into the environment
    api_key = os.getenv("OPENAI_API_KEY", "").strip()  # .strip() removes stray spaces/line breaks

    if not api_key:
        logger.error(format_error(
            "create_client", "MissingAPIKey",
            location=f".env file in {os.getcwd()}",
            message="OPENAI_API_KEY is not set or empty.",
            suggestion="Copy .env.example to .env and add your key: OPENAI_API_KEY=sk-...",
        ))
        raise ValueError("OPENAI_API_KEY missing")

    # Step 6: instead of the raw OpenAI client we return our wrapper, which
    # adds the timeout and the retry logic with exponential backoff.
    return OpenAIWrapper(
        api_key=api_key,
        model=MODEL,
        max_attempts=MAX_ATTEMPTS,
        timeout=API_TIMEOUT_SECONDS,
        base_delay=RETRY_BASE_DELAY,
    )


def load_and_validate_products(json_path: str) -> List[Product]:
    """
    Load the JSON file and return only the VALID products.

    Uses: load_json_file(), extract_product_list(), validate_product_data().
    Invalid products are reported (by validate_product_data) and skipped,
    and we print a short summary so nothing disappears unnoticed.
    """
    logger.info(f"Loading products from '{json_path}'")
    data = load_json_file(json_path)
    raw_products = extract_product_list(data, json_path)

    products = []
    for item in raw_products:
        product = validate_product_data(item)   # prints an error + returns None if invalid
        if product is not None:
            products.append(product)

    skipped = len(raw_products) - len(products)
    logger.info(f"Validation: {len(products)} valid, {skipped} skipped (of {len(raw_products)} in '{json_path}')")
    return products


def generate_description(product: Product, api_client: OpenAIWrapper) -> str:
    """
    Generate the description for ONE product.

    Uses: create_product_prompt() and the OpenAIWrapper (which retries
    temporary errors and parses the response).
    The api_client is passed in as a parameter instead of being created here.
    That way a test can pass in a wrapper around a fake client.

    Errors that reach this function have ALREADY been retried by the wrapper
    (if they were temporary). So here we only REPORT them.
    """
    prompt = create_product_prompt(product)
    product_info = f"Product: {product.name} (ID: {product.id})"

    def attempts_info() -> str:
        # e.g. "after 3 attempts" - shows that the retry logic already tried
        n = getattr(api_client, "last_attempts", 1)
        return f"after {n} attempt{'s' if n != 1 else ''}"

    # Each except block below catches ONE kind of problem and prints a message
    # that says WHAT happened, WHERE (which product, which line) and WHAT TO DO.
    # Then `raise` passes the error on, so process_products() can decide
    # whether to skip this product or stop the whole batch.
    # ORDER MATTERS: Python uses the FIRST matching except block, so the
    # specific errors (e.g. AuthenticationError) must come before the
    # general ones they inherit from (APIStatusError, APIError).
    logger.debug(f"Prompt for {product.id}:\n{prompt}")   # only in the log file (DEBUG level)
    try:
        description = api_client.generate_description(prompt)
        logger.debug(f"Description for {product.id} ({len(description.split())} words): {description}")
        return description

    except AuthenticationError as e:
        logger.error(format_error(
            "generate_description", "AuthenticationError (401)",
            location=f"{product_info} | {attempts_info()} | {get_error_origin(e)}",
            message=str(e),
            suggestion="Your API key is wrong or expired. Check OPENAI_API_KEY in .env.",
        ))
        raise

    except RateLimitError as e:
        logger.error(format_error(
            "generate_description", "RateLimitError (429)",
            location=f"{product_info} | {attempts_info()} | {get_error_origin(e)}",
            message=str(e),
            suggestion="Too many requests or no credit left. Wait a minute or check your OpenAI billing.",
        ))
        raise

    except APITimeoutError as e:
        # must come BEFORE APIConnectionError, because it is a subclass of it
        logger.error(format_error(
            "generate_description", "APITimeoutError (network)",
            location=f"{product_info} | {attempts_info()} | {get_error_origin(e)}",
            message=f"No answer from the API within {API_TIMEOUT_SECONDS} seconds.",
            suggestion="Check your internet connection or try again later.",
        ))
        raise

    except APIConnectionError as e:
        logger.error(format_error(
            "generate_description", "APIConnectionError (network)",
            location=f"{product_info} | {attempts_info()} | {get_error_origin(e)}",
            message=f"{str(e)} Cause: {type(e.__cause__).__name__ if e.__cause__ else 'unknown'}",
            suggestion="Could not reach api.openai.com. Check your WiFi / VPN / firewall.",
        ))
        raise

    except APIStatusError as e:
        # any other error status from the server (400 bad request, 404 model not found, 500 ...)
        logger.error(format_error(
            "generate_description", f"{type(e).__name__} (status {e.status_code})",
            location=f"{product_info} | {attempts_info()} | {get_error_origin(e)}",
            message=str(e),
            suggestion=f"Check the request (e.g. does model '{MODEL}' exist?). For 5xx errors try again later.",
        ))
        raise

    except APIError as e:
        # safety net for any other OpenAI error not covered above
        logger.error(format_error(
            "generate_description", type(e).__name__,
            location=f"{product_info} | {attempts_info()} | {get_error_origin(e)}",
            message=str(e),
            suggestion="Unexpected OpenAI error. Check the message above.",
        ))
        raise

    except ValueError as e:
        # raised by parse_api_response() if the answer is empty / has no choices
        logger.error(format_error(
            "generate_description", "ValueError (bad API response)",
            location=f"{product_info} | {attempts_info()} | {get_error_origin(e)}",
            message=str(e),
            suggestion="The API answered, but without usable text. Try again or adjust the prompt.",
        ))
        raise


def process_products(products: List[Product], api_client: OpenAIWrapper) -> List[dict]:
    """
    Generate descriptions for all products and collect the result records.

    Only ORCHESTRATES: it decides the order, the real work happens in
    generate_description() and format_output().

    Error strategy (Step 4):
      - One product fails (network, rate limit, empty answer ...) -> the error
        was already printed by generate_description(); we note the product
        as failed and CONTINUE with the next one.
      - AuthenticationError -> STOP the batch: with a wrong key every
        following call would fail too, so continuing only wastes time.
      - In both cases we RETURN what we have, so main() can still save
        the successful results. Nothing that was already paid for is lost.
    """
    results = []
    failed = []  # list of (product_id, error type) for the summary at the end

    for i, product in enumerate(products, start=1):
        logger.info(f"[{i}/{len(products)}] Generating description for {product.name} ({product.id}) ...")
        try:
            description = generate_description(product, api_client)
            results.append(format_output(product, description))

        except AuthenticationError:
            failed.append((product.id, "AuthenticationError"))
            logger.warning("  -> Stopping the batch: with an invalid API key all further calls would fail too.")
            break

        except (APIError, ValueError) as e:
            # expected problems: already explained by generate_description()
            failed.append((product.id, type(e).__name__))
            logger.warning(f"  -> Skipping {product.id}, continuing with the next product.")

        except Exception as e:
            # truly UNEXPECTED error (a bug in our code). We still do not fail
            # silently: show type, message and the exact line, then skip.
            failed.append((product.id, type(e).__name__))
            logger.error(format_error(
                "process_products", f"Unexpected {type(e).__name__}",
                location=f"Product {product.id} | {get_error_origin(e)}",
                message=str(e),
                suggestion="This looks like a bug in the code. Check the line shown above.",
            ))

    # Summary: the user always sees how many products worked and which failed
    not_attempted = len(products) - len(results) - len(failed)
    logger.info(f"Summary: {len(results)} succeeded, {len(failed)} failed, {not_attempted} not attempted")
    for product_id, error_type in failed:
        logger.warning(f"  - FAILED: {product_id} ({error_type})")

    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Write the result records to a JSON file (pretty-printed, UTF-8)."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            # ensure_ascii=False keeps characters like "é" or "€" readable in the file
            json.dump(results, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved {len(results)} result(s) to '{output_path}'")

    except OSError as e:
        # OSError covers PermissionError, missing folder (FileNotFoundError),
        # disk full, ... e.strerror is the human-readable reason
        logger.error(format_error(
            "save_results", type(e).__name__,
            location=f"Output file '{os.path.abspath(output_path)}'",
            message=e.strerror or str(e),
            suggestion="Check that the folder exists and that you have write permission.",
        ))
        raise


def main(input_path: str = DEFAULT_INPUT_PATH,
         output_path: str = DEFAULT_OUTPUT_PATH) -> List[dict]:
    """
    Run the whole pipeline: load + validate -> generate -> save.

    Compare with the starter code: main() reads like a table of contents.
    Each line is one step, and the details live in the functions above.
    """
    logger.info(f"Run started | input='{input_path}' | output='{output_path}' | model={MODEL}")
    products = load_and_validate_products(input_path)
    if not products:
        logger.warning("No valid products to process. Nothing was sent to the API.")
        return []

    client = create_client()
    results = process_products(products, client)

    if results:
        save_results(results, output_path)   # also saves PARTIAL results
    else:
        logger.warning("No descriptions were generated, so no output file was written.")
    return results


if __name__ == "__main__":
    # Optional command line arguments: [input.json] [output.json]
    # sys.argv[0] is the script name itself, so the arguments start at index 1.
    input_arg = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT_PATH
    output_arg = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUTPUT_PATH

    log_file = setup_logging()            # Step 7: console + logs/<timestamp>.log
    logger.info(f"Log file: {log_file}")

    try:
        main(input_arg, output_arg)
    except Exception:
        # Every error that reaches this point was already explained by the
        # function where it happened (ERROR in ...). So instead of a second,
        # long traceback we just stop with exit code 1 = "something failed".
        logger.error("Run aborted - see the ERROR message above for what went wrong and where.")
        logger.info(f"Details of this run: {log_file}")
        sys.exit(1)
