"""
Product Description Generator - REFACTORED

Each helper does one job and reports errors with WHAT, WHERE and a suggestion.
Built step by step; see refactoring_checklist.md and lab_proof.md.
"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from typing import Any, Optional

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAIError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError, field_validator

from openai_wrapper import OpenAIWrapper

DEFAULT_MODEL = "gpt-4o-mini"

logger = logging.getLogger("product_generator")


class Product(BaseModel):
    """One product as it appears in the input JSON."""

    id: str
    name: str
    category: str
    price: float
    features: list[str] = []

    @field_validator("price")
    @classmethod
    def price_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Price must be positive")
        return v


def format_error(function_name: str, error: Exception, location: str, suggestion: str) -> str:
    """Build an error message in the lab's standard format."""
    return (
        f"ERROR in {function_name}(): {type(error).__name__}\n"
        f"  Location: {location}\n"
        f"  Message: {error}\n"
        f"  Suggestion: {suggestion}"
    )


def load_json_file(file_path: str) -> dict[str, Any]:
    """Load and parse a JSON file. Log where it failed, then re-raise."""
    logger.info(f"Loading products from '{file_path}'")
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        logger.error(format_error(
            "load_json_file", e,
            location=f"File '{file_path}' (current directory: {os.getcwd()})",
            suggestion="Check that the file path is correct and the file exists.",
        ))
        raise
    except json.JSONDecodeError as e:
        logger.error(format_error(
            "load_json_file", e,
            location=f"File '{file_path}', line {e.lineno}, column {e.colno}",
            suggestion=f"Fix the JSON syntax at line {e.lineno} (look for trailing commas or missing quotes).",
        ))
        raise


def validate_product_data(product_dict: Any) -> Optional[Product]:
    """Validate one product. Log which fields are invalid and return None if it fails."""
    try:
        return Product.model_validate(product_dict)
    except ValidationError as e:
        product_id = product_dict.get("id", "unknown") if isinstance(product_dict, dict) else "unknown"
        field_errors = "\n".join(
            f"    - {'.'.join(str(part) for part in err['loc']) or '(product)'}: "
            f"{err['msg']} (got: {err.get('input')!r})"
            for err in e.errors()
        )
        logger.error(
            f"ERROR in validate_product_data(): ValidationError\n"
            f"  Location: product ID '{product_id}'\n"
            f"  Invalid fields:\n{field_errors}\n"
            f"  Suggestion: Fix the fields above in the input JSON. This product is skipped."
        )
        return None


PROMPT_TEMPLATE = """Create a product description for:
Name: {name}
Category: {category}
Price: ${price:.2f}
Features: {features}

Generate a compelling product description."""


def create_product_prompt(product: Product, template: str = PROMPT_TEMPLATE) -> str:
    """Fill the prompt template with one product's data."""
    features = ", ".join(product.features) if product.features else "none listed"
    return template.format(
        name=product.name,
        category=product.category,
        price=product.price,
        features=features,
    )


def parse_api_response(response: Any) -> str:
    """Extract the description text from a chat completion. Raise if it is missing or empty."""
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as e:
        logger.error(format_error(
            "parse_api_response", e,
            location="response.choices[0].message.content",
            suggestion="The API returned an unexpected shape. Print the raw response to inspect it.",
        ))
        raise ValueError("API response has no choices[0].message.content") from e

    if not content or not content.strip():
        error = ValueError("API returned an empty description")
        logger.error(format_error(
            "parse_api_response", error,
            location="response.choices[0].message.content",
            suggestion="Retry the request, or check whether the model refused or hit a token limit.",
        ))
        raise error

    return content.strip()


def format_output(product: Product, description: str) -> dict[str, str]:
    """Build the result record for one product."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }


# ---------------------------------------------------------------------------
# Step 3: modular functions, one responsibility each
# ---------------------------------------------------------------------------

def load_and_validate_products(json_path: str) -> list[Product]:
    """Load the input file and return only the products that pass validation."""
    data = load_json_file(json_path)

    raw_products = data.get("products") if isinstance(data, dict) else None
    if not isinstance(raw_products, list):
        error = KeyError("products")
        logger.error(format_error(
            "load_and_validate_products", error,
            location=f"File '{json_path}', top-level key 'products'",
            suggestion='The file must contain {"products": [ ... ]} with a list of products.',
        ))
        raise error

    products = [p for p in (validate_product_data(item) for item in raw_products) if p is not None]
    logger.info(f"Validated {len(products)} of {len(raw_products)} products from '{json_path}'.")
    return products


def create_api_client() -> OpenAIWrapper:
    """Create the API wrapper from OPENAI_API_KEY (required) and OPENAI_MODEL (optional) in .env."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        error = OSError("OPENAI_API_KEY is not set")
        logger.error(format_error(
            "create_api_client", error,
            location=f"Environment / .env file in {os.getcwd()}",
            suggestion="Add a line OPENAI_API_KEY=sk-... to the .env file in the project folder.",
        ))
        raise error
    model = os.getenv("OPENAI_MODEL", DEFAULT_MODEL)
    logger.debug(f"API client created (model: {model}, key loaded: yes)")  # never log the key itself
    return OpenAIWrapper(api_key=api_key, model=model)


def api_error_suggestion(error: OpenAIError) -> str:
    """Map each OpenAI error type to a concrete next step.

    Order matters: subclasses are checked before their parents
    (APITimeoutError before APIConnectionError, specific status errors before APIStatusError).
    """
    if isinstance(error, AuthenticationError):        # 401
        return "Check OPENAI_API_KEY in .env: it is missing, mistyped or revoked."
    if isinstance(error, PermissionDeniedError):      # 403
        return "The key has no access to this model or project. Check the key's project and permissions."
    if isinstance(error, NotFoundError):              # 404
        return "The model name may be wrong or unavailable to this key. Check OPENAI_MODEL in .env."
    if isinstance(error, RateLimitError):             # 429
        return "Rate limit or quota reached. Wait and retry, or check usage and billing for this key."
    if isinstance(error, BadRequestError):            # 400
        return "The request was rejected. Check the prompt and model parameters."
    if isinstance(error, APIStatusError):             # other 4xx / 5xx
        return "OpenAI returned an error status. If it is 5xx, retry later; see status.openai.com."
    if isinstance(error, APITimeoutError):            # network: no reply in time
        return "The request timed out. Check your connection and retry; consider a longer timeout."
    if isinstance(error, APIConnectionError):         # network: could not connect
        return "Could not reach the OpenAI API. Check your internet connection, VPN or proxy."
    return "Unexpected OpenAI SDK error. Read the message above for details."


# Errors caused by the key or model, not by one product: retrying the next product would fail the same way.
RUN_LEVEL_API_ERRORS = (AuthenticationError, PermissionDeniedError, NotFoundError)


def generate_description(product: Product, api: OpenAIWrapper) -> str:
    """Generate the description for one product: prompt -> API call (with retries) -> parsed text."""
    prompt = create_product_prompt(product)
    logger.debug(f"Prompt for {product.id}:\n{prompt}")
    try:
        response = api.complete(prompt)
    except OpenAIError as e:
        status = getattr(e, "status_code", None)
        logger.error(format_error(
            "generate_description", e,
            location=(
                f"Product {product.id} ({product.name}), model '{api.model}', "
                f"HTTP status {status if status is not None else 'N/A (no response)'}"
            ),
            suggestion=api_error_suggestion(e),
        ))
        raise
    usage = getattr(response, "usage", None)
    if usage is not None:
        logger.debug(f"Token usage for {product.id}: prompt={usage.prompt_tokens}, completion={usage.completion_tokens}")
    return parse_api_response(response)


def process_products(
    products: list[Product], api: OpenAIWrapper
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Generate descriptions for all products. One failure does not stop the others."""
    results: list[dict[str, str]] = []
    failures: list[dict[str, str]] = []

    for index, product in enumerate(products, start=1):
        logger.info(f"[{index}/{len(products)}] Generating description for {product.id} ({product.name})...")
        try:
            description = generate_description(product, api)
            results.append(format_output(product, description))
        except RUN_LEVEL_API_ERRORS as e:
            # Same key and model for every product, so the rest would fail too: stop calling the API.
            not_attempted = [p.id for p in products[index:]]
            logger.error(
                f"  -> Stopping: {type(e).__name__} affects every product. "
                f"Failed: {product.id}. Not attempted: {', '.join(not_attempted) or 'none'}."
            )
            failures.append({"product_id": product.id, "error": f"{type(e).__name__}: {e}"})
            failures.extend({"product_id": pid, "error": "Not attempted (run stopped)"} for pid in not_attempted)
            break
        except (OpenAIError, ValueError) as e:
            # The detailed WHERE/WHY message was already printed by the helper that failed.
            logger.warning(f"  -> Skipped {product.id} ({type(e).__name__}). Continuing with the next product.")
            failures.append({"product_id": product.id, "error": f"{type(e).__name__}: {e}"})

    return results, failures


def save_results(results: list[dict[str, str]], output_path: str) -> None:
    """Write the results to a JSON file."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
    except OSError as e:
        logger.error(format_error(
            "save_results", e,
            location=f"Output file '{output_path}' (current directory: {os.getcwd()})",
            suggestion="Check that the folder exists and you have permission to write there.",
        ))
        raise
    logger.info(f"Saved {len(results)} result(s) to '{output_path}'.")


# ---------------------------------------------------------------------------
# Step 7: logging
# ---------------------------------------------------------------------------

LOGGER_NAMES = ("product_generator", "openai_wrapper")
FILE_LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s"


def setup_logging(log_file: Optional[str] = None, console_level: str = "INFO") -> str:
    """Log to the console (clean messages) and to a file (DEBUG, with time, function and line).

    Safe to call more than once: handlers from an earlier call are replaced, not duplicated.
    Returns the log file path.
    """
    if log_file is None:
        log_file = os.path.join("logs", f"product_generator_{datetime.now():%Y%m%d_%H%M%S}.log")
    os.makedirs(os.path.dirname(log_file) or ".", exist_ok=True)

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(console_level)
    console.setFormatter(logging.Formatter("%(message)s"))

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(FILE_LOG_FORMAT))

    for name in LOGGER_NAMES:
        named_logger = logging.getLogger(name)
        for old in list(named_logger.handlers):
            named_logger.removeHandler(old)
            old.close()
        named_logger.setLevel(logging.DEBUG)
        named_logger.addHandler(console)
        named_logger.addHandler(file_handler)
    return log_file


def main(argv: Optional[list[str]] = None) -> int:
    """Orchestrate the run. Returns a process exit code (0 = all good)."""
    parser = argparse.ArgumentParser(description="Generate product descriptions with OpenAI.")
    parser.add_argument("input", nargs="?", default="products.json", help="Input JSON file")
    parser.add_argument("-o", "--output", default="results.json", help="Output JSON file")
    parser.add_argument("--log-file", default=None,
                        help="Log file path (default: logs/product_generator_<timestamp>.log)")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                        help="Console log level (the log file always records DEBUG)")
    args = parser.parse_args(argv)
    log_file = setup_logging(args.log_file, args.log_level)
    logger.info(f"Run started: input='{args.input}', output='{args.output}', log='{log_file}'")

    try:
        products = load_and_validate_products(args.input)
        if not products:
            logger.warning("No valid products to process. Nothing was sent to the API.")
            return 1
        api = create_api_client()
        results, failures = process_products(products, api)
        save_results(results, args.output)
    except (OSError, json.JSONDecodeError, KeyError):
        # The failing function has already printed WHERE and WHY.
        logger.error("Run stopped. See the ERROR message above.")
        return 1

    logger.info(f"Done: {len(results)} succeeded, {len(failures)} failed (model: {api.model}).")
    return 0 if not failures else 2


if __name__ == "__main__":
    sys.exit(main())
