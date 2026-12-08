"""
Product Description Generator (refactored)
Lab M2.02 – From hacky script to "we could ship this"

Usage:
    python product_generator_refactored.py [input.json] [output.json]

Reads products from a JSON file, validates them with Pydantic, generates a description
for each one with the OpenAI API and saves the results to JSON. Every error says WHAT
went wrong, WHERE (function, file, product) and how to fix it. Everything is also
written to product_generator.log.
"""

import json
import logging
import os
import sys
import time
from types import SimpleNamespace
from typing import List, Optional

from dotenv import load_dotenv
from openai import (OpenAI, APIError, APIConnectionError, APIStatusError, APITimeoutError,
                    AuthenticationError, InternalServerError, RateLimitError)
from pydantic import BaseModel, Field, ValidationError

# ---------------------------------------------------------------- settings
MODEL = "gpt-4o-mini"
DEFAULT_INPUT = "products.json"
DEFAULT_OUTPUT = "results.json"
LOG_FILE = "product_generator.log"

PROMPT_TEMPLATE = """Create a product description for:
Name: {name}
Category: {category}
Price: ${price}
Features: {features}

Generate a compelling product description."""

logger = logging.getLogger("product_generator")


def setup_logging(log_file: str = LOG_FILE, level: int = logging.INFO) -> None:
    """Send log messages to the console AND to a log file (audit trail)."""
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()  # avoid duplicate lines if called twice (e.g. in a notebook)
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)  # the file keeps everything, including DEBUG
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)  # the console shows INFO and above
    for handler in (file_handler, console_handler):
        handler.setFormatter(formatter)
        logger.addHandler(handler)


# ---------------------------------------------------------------- data model
class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float = Field(gt=0)
    features: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------- helpers
def format_error(function_name, error_type, context, message, suggestion) -> str:
    """Build every error message in the same format: WHAT, WHERE and a suggestion."""
    return (
        f"ERROR in {function_name}(): {error_type}\n"
        f"  Location: {context}\n"
        f"  Message: {message}\n"
        f"  Suggestion: {suggestion}"
    )


def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file."""
    logger.info(f"Loading products from '{file_path}'")
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        logger.error(format_error("load_json_file", "FileNotFoundError",
            f"File '{file_path}' (current directory: {os.getcwd()})",
            str(e), "Check that the file name and path are correct"))
        raise
    except json.JSONDecodeError as e:
        logger.error(format_error("load_json_file", "JSONDecodeError",
            f"File '{file_path}', line {e.lineno}, column {e.colno}",
            e.msg, f"Check the JSON syntax at line {e.lineno} (e.g. trailing commas, missing quotes)"))
        raise


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Validate one product. Invalid products are reported and skipped (returns None)."""
    try:
        return Product(**product_dict)
    except ValidationError as e:
        fields = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        # WARNING, not ERROR: one bad product is skipped, the run continues
        logger.warning(format_error("validate_product_data", "ValidationError",
            f"Product ID '{product_dict.get('id', 'unknown')}'",
            fields, "Fix the invalid fields in the input JSON"))
        return None


def create_product_prompt(product: Product) -> str:
    """Build the prompt for one product."""
    return PROMPT_TEMPLATE.format(
        name=product.name, category=product.category, price=product.price,
        features=", ".join(product.features) or "none listed")


def parse_api_response(response) -> str:
    """Extract the description text from an OpenAI chat response."""
    if not response.choices:
        raise ValueError(format_error("parse_api_response", "ValueError",
            "API response object", "Response has no choices", "Check the request and try again"))
    content = response.choices[0].message.content
    if not content or not content.strip():
        raise ValueError(format_error("parse_api_response", "ValueError",
            "response.choices[0].message.content", "Model returned an empty description",
            "Retry the request or check the prompt"))
    return content.strip()


def format_output(product: Product, description: str) -> dict:
    """Build the final result record for one product."""
    return {"product_id": product.id, "name": product.name, "description": description}


# ---------------------------------------------------------------- API wrapper
class OpenAIWrapper:
    """Wraps an OpenAI client and adds retry with exponential backoff for temporary errors.
    Same interface as the OpenAI client (wrapper.chat.completions.create)."""

    RETRYABLE = (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError)

    def __init__(self, api_key=None, client=None, max_retries=3, timeout=30, base_delay=1.0):
        # max_retries=0 turns off the OpenAI library's hidden retries, so ours are the only ones
        self.client = client or OpenAI(api_key=api_key, timeout=timeout, max_retries=0)
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        for attempt in range(1, self.max_retries + 1):
            try:
                return self.client.chat.completions.create(**kwargs)
            except self.RETRYABLE as e:
                if attempt == self.max_retries:
                    logger.warning(f"OpenAIWrapper: {type(e).__name__}, giving up after {attempt} attempts")
                    raise
                wait = self.base_delay * 2 ** (attempt - 1)
                logger.warning(f"OpenAIWrapper: {type(e).__name__} on attempt {attempt}/{self.max_retries}, "
                               f"retrying in {wait:.1f}s")
                time.sleep(wait)

    def generate_description(self, prompt: str, model: str = MODEL) -> str:
        response = self.create(model=model, messages=[{"role": "user", "content": prompt}])
        return parse_api_response(response)


# ---------------------------------------------------------------- pipeline steps
def load_and_validate_products(json_path: str) -> List[Product]:
    """Load the JSON file and return only the valid products."""
    data = load_json_file(json_path)
    if "products" not in data:
        logger.error(format_error("load_and_validate_products", "KeyError",
            f"File '{json_path}', top level", "No 'products' key found",
            'The file must look like {"products": [...]}'))
        raise KeyError("products")
    raw_items = data["products"]
    products = [p for p in (validate_product_data(item) for item in raw_items) if p is not None]
    logger.info(f"Validated {len(products)} of {len(raw_items)} products from '{json_path}'")
    return products


def generate_description(product: Product, api_client, model: str = MODEL) -> str:
    """Generate the description for ONE product (the only function that calls the API)."""
    logger.info(f"Generating description for {product.id} – {product.name}")
    context = f"Product '{product.name}' (ID: {product.id}), model '{model}'"
    try:
        response = api_client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": create_product_prompt(product)}])
    except APITimeoutError as e:
        logger.error(format_error("generate_description", "APITimeoutError", context, str(e),
            "The request took too long. Check your connection or try again later"))
        raise
    except APIConnectionError as e:
        logger.error(format_error("generate_description", "APIConnectionError", context, str(e),
            "Could not reach OpenAI. Check your internet connection or proxy/VPN"))
        raise
    except APIStatusError as e:
        logger.error(format_error("generate_description", type(e).__name__,
            f"{context}, status code {e.status_code}", e.message,
            "401 = check API key in .env | 429 = rate limit or no credit, wait and retry | "
            "5xx = OpenAI problem, retry later"))
        raise
    except APIError as e:
        logger.error(format_error("generate_description", type(e).__name__, context, str(e),
            "Unexpected API error, try again later"))
        raise
    description = parse_api_response(response)
    logger.debug(f"API response for {product.id}: {len(description)} characters")
    return description


def process_products(products: List[Product], api_client) -> List[dict]:
    """Generate descriptions for all products. One failed product does not stop the batch."""
    results, failed = [], []
    for product in products:
        try:
            results.append(format_output(product, generate_description(product, api_client)))
        except AuthenticationError:
            logger.error("Stopping: the API key is invalid, so every remaining product would fail too.")
            raise
        except (APIError, ValueError) as e:
            failed.append(product.id)
            if isinstance(e, ValueError):
                logger.error(str(e))
    logger.info(f"Descriptions: {len(results)} succeeded, {len(failed)} failed {failed if failed else ''}")
    return results


def save_results(results: List[dict], output_path: str = DEFAULT_OUTPUT) -> None:
    """Save the results to a JSON file."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
    except OSError as e:
        logger.error(format_error("save_results", type(e).__name__, f"Output file '{output_path}'",
            str(e), "Check that the folder exists and you have write permission"))
        raise
    logger.info(f"Saved {len(results)} results to '{output_path}'")


def create_api_client() -> OpenAIWrapper:
    """Read the API key from .env and build the API wrapper."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error(format_error("create_api_client", "MissingAPIKey",
            f".env file / environment variables (current directory: {os.getcwd()})",
            "OPENAI_API_KEY is not set",
            "Create a .env file next to this script with the line OPENAI_API_KEY=sk-..."))
        raise RuntimeError("OPENAI_API_KEY is not set")
    return OpenAIWrapper(api_key=api_key)


def main(json_path: str = DEFAULT_INPUT, api_client=None, output_path: str = DEFAULT_OUTPUT) -> List[dict]:
    """Orchestrator: load → generate → save. Does no work itself."""
    logger.info(f"=== Run started: {json_path} → {output_path} ===")
    products = load_and_validate_products(json_path)  # check the data before touching the API
    if api_client is None:
        api_client = create_api_client()
    results = process_products(products, api_client)
    if not results:
        # Don't overwrite a previous good results file with an empty list
        logger.error(format_error("main", "NoResults", f"Input '{json_path}'",
            "No descriptions were generated, so nothing was saved",
            f"Check the errors above; '{output_path}' was left unchanged"))
        raise RuntimeError("No descriptions generated")
    save_results(results, output_path)
    logger.info("=== Run finished ===")
    return results


if __name__ == "__main__":
    setup_logging()
    input_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
    output_path = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUTPUT
    try:
        main(input_path, output_path=output_path)
    except (FileNotFoundError, json.JSONDecodeError, KeyError, AuthenticationError, OSError, RuntimeError):
        # The details were already logged WHERE they happened; exit cleanly, no traceback
        logger.error("=== Run failed – see the error above ===")
        sys.exit(1)
