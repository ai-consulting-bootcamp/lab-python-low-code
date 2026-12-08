"""
Product Description Generator - REFACTORED

Pipeline:  load JSON -> validate products -> build prompt -> call OpenAI
           -> parse response -> format output -> save results

Design rules applied:
  * One function = one responsibility (loading, validating, prompting,
    calling the API, parsing, formatting and saving are all separate).
  * External calls live at the edge: only `OpenAIWrapper` talks to the
    network. Everything else can be tested without an API key.
  * Never fail silently: every caught error is reported with WHAT (type +
    message), WHERE (function, file, line) and a suggestion, then either
    re-raised or explicitly counted as a skipped item.

Usage:
    python product_generator.py                       # uses products.json
    python product_generator.py data/other.json -o out.json --model gpt-4o-mini
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional, Tuple

from dotenv import find_dotenv, load_dotenv
from openai import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    InternalServerError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import BaseModel, Field, ValidationError, field_validator

# --------------------------------------------------------------------------
# Configuration (previously hardcoded inside the monolithic function)
# --------------------------------------------------------------------------
DEFAULT_INPUT_PATH = "products.json"
DEFAULT_OUTPUT_PATH = "results.json"
DEFAULT_MODEL = "gpt-4o-mini"  # starter used "gpt-4"; mini is cheaper for a lab
DEFAULT_MAX_RETRIES = 3
DEFAULT_TIMEOUT_SECONDS = 30
LOG_DIR = "logs"

PROMPT_TEMPLATE = """Create a product description for:
Name: {name}
Category: {category}
Price: ${price:.2f}
Features: {features}

Generate a compelling product description in 2-3 sentences."""

# Errors worth retrying: they are usually temporary.
RETRYABLE_API_ERRORS = (APIConnectionError, RateLimitError, InternalServerError)
# Errors that will fail for every product: stop the whole run instead of
# repeating the same failure N times.
FATAL_API_ERRORS = (AuthenticationError, PermissionDeniedError, NotFoundError)

logger = logging.getLogger("product_generator")


# --------------------------------------------------------------------------
# Data model
# --------------------------------------------------------------------------
class Product(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    price: float
    features: List[str] = Field(default_factory=list)

    @field_validator("price")
    @classmethod
    def price_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Price must be positive")
        return v


# --------------------------------------------------------------------------
# Error-reporting helpers
# --------------------------------------------------------------------------
def raised_at(exc: BaseException) -> str:
    """Return 'file.py:line in func()' for the innermost frame of a traceback."""
    if exc.__traceback__ is not None:
        frame = traceback.extract_tb(exc.__traceback__)[-1]
    else:
        # Error object created by our own code and not raised yet:
        # point at the function that called report_error().
        frame = traceback.extract_stack(limit=3)[0]
    return f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}()"


def report_error(
    function_name: str,
    exc: BaseException,
    location: str,
    suggestion: str,
    message: Optional[str] = None,
) -> str:
    """Build the standard error message, log it, and return it (for tests)."""
    error_msg = (
        f"ERROR in {function_name}(): {type(exc).__name__}\n"
        f"  Location: {location}\n"
        f"  Raised at: {raised_at(exc)}\n"
        f"  Message: {message if message is not None else exc}\n"
        f"  Suggestion: {suggestion}"
    )
    logger.error(error_msg)
    return error_msg


def configure_logging(log_dir: str = LOG_DIR, level: int = logging.INFO) -> Path:
    """Log to console and to a timestamped file. Returns the log file path."""
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    log_path = Path(log_dir) / f"product_generator_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.FileHandler(log_path, encoding="utf-8"), logging.StreamHandler()],
        force=True,
    )
    return log_path


# --------------------------------------------------------------------------
# Loading & validation
# --------------------------------------------------------------------------
def load_json_file(file_path: str) -> Any:
    """Load and parse a JSON file. Reports WHERE it failed, then re-raises."""
    logger.info(f"Loading JSON from {file_path}")
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        report_error(
            "load_json_file", e,
            location=f"File '{file_path}' not found (current directory: {os.getcwd()})",
            suggestion="Check that the file path is correct and the file exists",
        )
        raise
    except IsADirectoryError as e:
        report_error(
            "load_json_file", e,
            location=f"'{file_path}' is a directory, not a file",
            suggestion="Pass the path of a .json file",
        )
        raise
    except PermissionError as e:
        report_error(
            "load_json_file", e,
            location=f"File '{file_path}' cannot be read",
            suggestion="Check the file permissions",
        )
        raise
    except json.JSONDecodeError as e:
        report_error(
            "load_json_file", e,
            location=f"File '{file_path}', line {e.lineno}, column {e.colno}",
            message=e.msg,
            suggestion=f"Check JSON syntax at line {e.lineno} (missing comma, quote or bracket?)",
        )
        raise
    except UnicodeDecodeError as e:
        report_error(
            "load_json_file", e,
            location=f"File '{file_path}', byte position {e.start}",
            suggestion="Save the file as UTF-8",
        )
        raise


def extract_product_list(data: Any, source: str = "<data>") -> List[Any]:
    """Return data['products'], failing loudly if the structure is wrong.

    The starter used data.get('products', []), which silently produced
    zero products when the key was misspelled.
    """
    if not isinstance(data, dict):
        e = TypeError(f"expected a JSON object at top level, got {type(data).__name__}")
        report_error("extract_product_list", e, location=f"File '{source}', top level",
                     suggestion='Wrap the list like {"products": [...]}')
        raise e
    if "products" not in data:
        e = KeyError("products")
        report_error("extract_product_list", e, location=f"File '{source}', top level",
                     message=f"missing key 'products' (found keys: {sorted(data)})",
                     suggestion="Add a 'products' key containing a list of products")
        raise e
    products = data["products"]
    if not isinstance(products, list):
        e = TypeError(f"'products' must be a list, got {type(products).__name__}")
        report_error("extract_product_list", e, location=f"File '{source}', key 'products'",
                     suggestion="Make 'products' a JSON array: [ {...}, {...} ]")
        raise e
    return products


def validate_product_data(product_dict: Any, index: Optional[int] = None) -> Optional[Product]:
    """Validate one product. Returns None (after reporting WHY) if invalid."""
    where = f"products[{index}]" if index is not None else "product"
    if not isinstance(product_dict, dict):
        e = TypeError(f"expected an object, got {type(product_dict).__name__}")
        report_error("validate_product_data", e, location=where,
                     suggestion="Each product must be a JSON object")
        return None
    try:
        return Product(**product_dict)
    except ValidationError as e:
        fields = "\n".join(
            f"    - {'.'.join(str(p) for p in err['loc']) or '<root>'}: {err['msg']} "
            f"(got {err.get('input')!r})"
            for err in e.errors()
        )
        report_error(
            "validate_product_data", e,
            location=f"{where}, product ID: {product_dict.get('id', 'unknown')}",
            message=f"{e.error_count()} invalid field(s):\n{fields}",
            suggestion="Fix the invalid fields above; this product is skipped",
        )
        return None


def load_and_validate_products(json_path: str) -> Tuple[List[Product], int]:
    """Load the file and validate every product.

    Returns (valid_products, number_of_skipped_products) so the caller can
    see that something was skipped instead of it disappearing silently.
    """
    data = load_json_file(json_path)
    raw_products = extract_product_list(data, source=json_path)
    valid: List[Product] = []
    for i, item in enumerate(raw_products):
        product = validate_product_data(item, index=i)
        if product is not None:
            valid.append(product)
    skipped = len(raw_products) - len(valid)
    logger.info(f"Validated {len(valid)} of {len(raw_products)} products ({skipped} skipped)")
    return valid, skipped


# --------------------------------------------------------------------------
# Prompt / response / output helpers (pure functions, no API needed)
# --------------------------------------------------------------------------
def create_product_prompt(product: Product) -> str:
    """Build the OpenAI prompt for one product."""
    return PROMPT_TEMPLATE.format(
        name=product.name,
        category=product.category,
        price=product.price,
        features=", ".join(product.features) if product.features else "none listed",
    )


def parse_api_response(response: Any) -> str:
    """Extract the text from a chat completion; fail loudly if it's missing."""
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as e:
        report_error("parse_api_response", e,
                     location="response.choices[0].message.content",
                     suggestion="The API returned an unexpected shape; log the raw response")
        raise ValueError("Unexpected API response format") from e
    if not content or not content.strip():
        e = ValueError("API returned an empty description")
        report_error("parse_api_response", e,
                     location="response.choices[0].message.content",
                     suggestion="Check finish_reason / content filters, or retry")
        raise e
    return content.strip()


def format_output(product: Product, description: str) -> dict:
    """Shape one result record."""
    return {"product_id": product.id, "name": product.name, "description": description}


# --------------------------------------------------------------------------
# API wrapper (the only code that touches the network)
# --------------------------------------------------------------------------
class OpenAIWrapper:
    """Thin wrapper around OpenAI chat completions with retries and backoff."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = DEFAULT_MODEL,
        max_retries: int = DEFAULT_MAX_RETRIES,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        client: Any = None,
        sleep=time.sleep,
    ):
        # The SDK has its own retries; we disable them so the retry policy
        # (and its log lines) live in one visible place: here.
        self.client = client or OpenAI(api_key=api_key, timeout=timeout, max_retries=0)
        self.model = model
        self.max_retries = max_retries
        self._sleep = sleep

    def complete(self, prompt: str) -> Any:
        """Send one prompt, retrying temporary failures with exponential backoff."""
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.debug(f"API request (attempt {attempt}): model={self.model}")
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                )
                logger.debug(f"API response: {response}")
                return response
            except RETRYABLE_API_ERRORS as e:
                if attempt == self.max_retries:
                    raise
                wait = 2 ** (attempt - 1)
                logger.warning(
                    f"OpenAIWrapper.complete(): {type(e).__name__} on attempt "
                    f"{attempt}/{self.max_retries}; retrying in {wait}s"
                )
                self._sleep(wait)


def describe_api_error(e: APIError) -> Tuple[str, str]:
    """Return (status text, suggestion) for an OpenAI error."""
    status = getattr(e, "status_code", None)
    if isinstance(e, APITimeoutError):
        return "timeout", "The request timed out; check your connection or raise the timeout"
    if isinstance(e, APIConnectionError):
        return "no connection", "Network problem; check your internet connection and retry"
    if isinstance(e, AuthenticationError):
        return str(status), "Check OPENAI_API_KEY in your .env file"
    if isinstance(e, RateLimitError):
        return str(status), "Rate limit or quota exceeded; wait, or check billing"
    if isinstance(e, NotFoundError):
        return str(status), "Model not found; check the --model name"
    if isinstance(e, APIStatusError):
        return str(status), "OpenAI returned an error; check the message above"
    return "N/A", "Unexpected OpenAI error; try again later"


# --------------------------------------------------------------------------
# Business logic
# --------------------------------------------------------------------------
def generate_description(product: Product, api_client: OpenAIWrapper) -> str:
    """Generate the description for ONE product. Reports WHERE API errors occur."""
    logger.info(f"Generating description for {product.name} (ID: {product.id})")
    prompt = create_product_prompt(product)
    try:
        response = api_client.complete(prompt)
    except APIError as e:
        status, suggestion = describe_api_error(e)
        report_error(
            "generate_description", e,
            location=f"Product: {product.name} (ID: {product.id}), model: {api_client.model}",
            message=f"[status {status}] {e}",
            suggestion=suggestion,
        )
        raise
    return parse_api_response(response)


def process_products(
    products: List[Product], api_client: OpenAIWrapper
) -> Tuple[List[dict], List[dict]]:
    """Generate descriptions for all products.

    One failing product does not stop the run; it is recorded in `failures`.
    Errors that would hit every product (bad key, unknown model) stop the run.
    """
    results: List[dict] = []
    failures: List[dict] = []
    for product in products:
        try:
            description = generate_description(product, api_client)
        except FATAL_API_ERRORS:
            logger.error("Fatal API error: stopping, the remaining products would fail too")
            raise
        except (APIError, ValueError) as e:
            failures.append({"product_id": product.id, "error": f"{type(e).__name__}: {e}"})
            continue
        results.append(format_output(product, description))
    logger.info(f"Generated {len(results)} descriptions, {len(failures)} failed")
    return results, failures


def save_results(results: List[dict], output_path: str) -> None:
    """Write results as pretty JSON. Reports WHERE file errors occur."""
    try:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
    except (PermissionError, IsADirectoryError, OSError) as e:
        report_error("save_results", e, location=f"Output file '{output_path}'",
                     suggestion="Check the output folder exists and is writable")
        raise
    except TypeError as e:
        report_error("save_results", e, location=f"Output file '{output_path}'",
                     suggestion="A result contains a value that is not JSON-serializable")
        raise
    logger.info(f"Saved {len(results)} results to {output_path}")


def get_api_key() -> str:
    """Read OPENAI_API_KEY from the environment or the nearest .env file."""
    load_dotenv(find_dotenv(usecwd=True))
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        e = EnvironmentError("OPENAI_API_KEY is not set")
        report_error("get_api_key", e, location=f".env lookup from {os.getcwd()}",
                     suggestion="Create a .env file with OPENAI_API_KEY=sk-... (never commit it)")
        raise e
    return key


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------
def generate_product_descriptions(
    json_path: str,
    output_path: str = DEFAULT_OUTPUT_PATH,
    api_client: Optional[OpenAIWrapper] = None,
    model: str = DEFAULT_MODEL,
) -> Tuple[List[dict], List[dict]]:
    """Same entry point as the starter code, but it only orchestrates.

    Returns (results, failures) so callers can tell a partial run from a full one.
    """
    products, _skipped = load_and_validate_products(json_path)
    if not products:
        logger.warning("No valid products to process; nothing to do")
        return [], []
    # Only create the API client once we know there is something to send.
    api_client = api_client or OpenAIWrapper(api_key=get_api_key(), model=model)
    results, failures = process_products(products, api_client)
    save_results(results, output_path)
    for failure in failures:
        logger.warning(f"Not generated: {failure['product_id']} -> {failure['error']}")
    return results, failures


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate product descriptions with OpenAI.")
    parser.add_argument("input", nargs="?", default=DEFAULT_INPUT_PATH)
    parser.add_argument("-o", "--output", default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("-v", "--verbose", action="store_true", help="log API responses")
    args = parser.parse_args(argv)

    log_path = configure_logging(level=logging.DEBUG if args.verbose else logging.INFO)
    logger.info(f"Log file: {log_path}")
    try:
        results, failures = generate_product_descriptions(args.input, args.output, model=args.model)
    except Exception as e:  # every error has already been reported where it happened
        logger.error(f"Run aborted: {type(e).__name__} (see the ERROR block above)")
        return 1
    logger.info(f"Done: {len(results)} descriptions written to {args.output}")
    if failures:
        # Partial failure must not look like success to a scheduler / CI job.
        logger.error(f"{len(failures)} product(s) failed; exiting with code 2")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
