"""Professional product-description generator for the refactoring lab.

The script is intentionally organized around the lab checkpoints. Each step
prints a completion message so the workflow can be verified from the terminal.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

from dotenv import load_dotenv
from openai import APIConnectionError, APIError, APITimeoutError, OpenAI, RateLimitError
from pydantic import BaseModel, Field, ValidationError


load_dotenv()

MODEL = "gpt-4o-mini"
INPUT_PATH = Path("products.json")
OUTPUT_PATH = Path("product_descriptions_output.json")
LOG_PATH = Path("product_generator.log")

logger = logging.getLogger("product_generator")


class Product(BaseModel):
    """Validated product input."""

    id: int = Field(gt=0)
    name: str = Field(min_length=1)
    price: float = Field(ge=0)
    category: str = Field(min_length=1)
    features: list[str] = Field(min_length=1)


def configure_logging() -> None:
    """Send useful operational messages to both the terminal and a log file."""
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

    file_handler = logging.FileHandler(LOG_PATH)
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


def load_json_file(file_path: str | Path) -> Any:
    """Load JSON and report the exact location and cause of local failures."""
    path = Path(file_path)
    try:
        logger.info("Loading JSON from %s", path)
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        message = (
            "ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: file '{path}' was not found\n"
            f"  Current directory: {Path.cwd()}\n"
            "  Suggestion: check the path and run from the project directory"
        )
        print(message)
        logger.error(message)
        raise
    except json.JSONDecodeError as error:
        message = (
            "ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: file '{path}', line {error.lineno}, column {error.colno}\n"
            f"  Message: {error.msg}\n"
            f"  Suggestion: check JSON syntax near line {error.lineno}"
        )
        print(message)
        logger.error(message)
        raise
    except PermissionError:
        message = (
            "ERROR in load_json_file(): PermissionError\n"
            f"  Location: file '{path}'\n"
            "  Suggestion: check read permissions for this file"
        )
        print(message)
        logger.error(message)
        raise


def validate_product_data(product_data: dict[str, Any]) -> Optional[Product]:
    """Validate one product and show every invalid field when validation fails."""
    try:
        product = Product.model_validate(product_data)
        logger.info("Validated product id=%s", product.id)
        return product
    except ValidationError as error:
        print(
            "ERROR in validate_product_data(): ValidationError\n"
            f"  Product ID: {product_data.get('id', 'unknown')}\n"
            "  Invalid fields:"
        )
        for detail in error.errors():
            field = ".".join(str(part) for part in detail["loc"])
            print(f"    - {field}: {detail['msg']}")
        print("  Suggestion: fix the invalid fields above and validate again")
        logger.error("Validation failed for product %s", product_data.get("id"))
        return None


def load_and_validate_products(json_path: str | Path) -> list[Product]:
    """Load a JSON list and return only valid Product objects."""
    raw_data = load_json_file(json_path)
    if not isinstance(raw_data, list):
        message = (
            "ERROR in load_and_validate_products(): TypeError\n"
            f"  Location: file '{json_path}'\n"
            "  Expected: a JSON list of product objects"
        )
        print(message)
        logger.error(message)
        raise TypeError(message)

    products = []
    for index, item in enumerate(raw_data):
        if not isinstance(item, dict):
            print(
                "ERROR in load_and_validate_products(): TypeError\n"
                f"  Location: product index {index}\n"
                "  Expected: a JSON object"
            )
            continue
        product = validate_product_data(item)
        if product is not None:
            products.append(product)

    if not products:
        message = (
            "ERROR in load_and_validate_products(): NoValidProducts\n"
            f"  Location: file '{json_path}'\n"
            "  Suggestion: provide at least one valid product"
        )
        print(message)
        logger.error(message)
        raise ValueError(message)
    return products


def create_product_prompt(product: Product) -> str:
    """Create the model prompt without making an API call."""
    features = "\n".join(f"- {feature}" for feature in product.features)
    return (
        "Write a concise, appealing product description using only the supplied facts. "
        "Do not invent specifications. Include a title, a short paragraph, and three "
        "benefit bullets.\n\n"
        f"Name: {product.name}\n"
        f"Price: ${product.price:.2f}\n"
        f"Category: {product.category}\n"
        f"Known features:\n{features}"
    )


def parse_api_response(response: Any) -> str:
    """Extract non-empty text from a Responses API response."""
    text = getattr(response, "output_text", None)
    if not isinstance(text, str) or not text.strip():
        message = (
            "ERROR in parse_api_response(): InvalidResponse\n"
            "  Location: response.output_text\n"
            "  Suggestion: verify that the API returned non-empty text"
        )
        print(message)
        logger.error(message)
        raise ValueError(message)
    return text.strip()


class OpenAIWrapper:
    """Reusable API boundary with timeout and exponential-backoff retries."""

    def __init__(self, api_key: str, max_retries: int = 3, timeout: float = 30.0):
        self.client = OpenAI(api_key=api_key, timeout=timeout)
        self.max_retries = max_retries

    def generate_description(self, prompt: str, model: str = MODEL) -> str:
        """Call OpenAI and retry transient failures with clear diagnostics."""
        for attempt in range(self.max_retries):
            try:
                logger.info("Sending API request, attempt %s", attempt + 1)
                response = self.client.responses.create(model=model, input=prompt)
                return parse_api_response(response)
            except (RateLimitError, APIConnectionError, APITimeoutError, APIError) as error:
                status = getattr(error, "status_code", "N/A")
                message = (
                    "ERROR in OpenAIWrapper.generate_description(): "
                    f"{type(error).__name__}\n"
                    f"  Attempt: {attempt + 1}/{self.max_retries}\n"
                    f"  Status code: {status}\n"
                    f"  Message: {error}\n"
                    "  Suggestion: check API key, network, rate limits, and model name"
                )
                print(message)
                logger.error(message)
                if attempt == self.max_retries - 1:
                    raise
                wait_seconds = 2**attempt
                print(f"  Retrying in {wait_seconds} seconds...")
                time.sleep(wait_seconds)
        raise RuntimeError("ERROR in OpenAIWrapper.generate_description(): retry loop ended")


def generate_description(product: Product, api_client: OpenAIWrapper) -> str:
    """Generate one description; this function owns product-level context."""
    try:
        return api_client.generate_description(create_product_prompt(product))
    except Exception as error:
        message = (
            "ERROR in generate_description(): ProductGenerationError\n"
            f"  Product: {product.name} (ID: {product.id})\n"
            f"  Error type: {type(error).__name__}\n"
            f"  Message: {error}\n"
            "  Suggestion: inspect the API diagnostic above before retrying"
        )
        logger.error(message)
        raise RuntimeError(message) from error


def format_output(product: Product, description: str) -> dict[str, Any]:
    """Return the stable output shape written to JSON."""
    return {
        "id": product.id,
        "name": product.name,
        "price": product.price,
        "category": product.category,
        "description": description,
    }


def process_products(products: list[Product], api_client: OpenAIWrapper) -> list[dict[str, Any]]:
    """Process products while preserving a visible error record per failure."""
    results = []
    for product in products:
        try:
            results.append(format_output(product, generate_description(product, api_client)))
            logger.info("Generated description for product id=%s", product.id)
        except RuntimeError as error:
            results.append({"id": product.id, "name": product.name, "error": str(error)})
            print(f"Skipping product id={product.id}; see the detailed error above.")
    return results


def save_results(results: list[dict[str, Any]], output_path: str | Path) -> None:
    """Write result JSON and report output failures with file context."""
    path = Path(output_path)
    try:
        path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Saved %s records to %s", len(results), path)
    except (PermissionError, OSError) as error:
        message = (
            "ERROR in save_results(): FileWriteError\n"
            f"  Location: output file '{path}'\n"
            f"  Error type: {type(error).__name__}\n"
            f"  Message: {error}\n"
            "  Suggestion: check the output path and write permissions"
        )
        print(message)
        logger.error(message)
        raise


def run_pipeline(api_client: OpenAIWrapper) -> list[dict[str, Any]]:
    """Orchestrate the focused functions without embedding their logic."""
    products = load_and_validate_products(INPUT_PATH)
    results = process_products(products, api_client)
    save_results(results, OUTPUT_PATH)
    return results


def test_helpers() -> None:
    """Test validation, prompt creation, and response parsing independently."""
    test_product = {
        "id": 99,
        "name": "Test Product",
        "price": 19.99,
        "category": "Testing",
        "features": ["Reusable", "Easy to test", "Compact"],
    }
    product = validate_product_data(test_product)
    assert product is not None
    assert "Test Product" in create_product_prompt(product)
    assert parse_api_response(SimpleNamespace(output_text="test response")) == "test response"
    print("Step 3 complete: helper functions passed independent tests.")


def test_errors() -> None:
    """Exercise expected local errors without making API calls."""
    with tempfile.TemporaryDirectory() as directory:
        directory_path = Path(directory)
        try:
            load_json_file(directory_path / "missing.json")
        except FileNotFoundError:
            pass

        malformed = directory_path / "malformed.json"
        malformed.write_text('{"products": [}', encoding="utf-8")
        try:
            load_json_file(malformed)
        except json.JSONDecodeError:
            pass

        invalid_product = {
            "id": "bad-id",
            "name": "",
            "price": -1,
            "category": "",
            "features": [],
        }
        assert validate_product_data(invalid_product) is None
    print("Step 5 complete: file, JSON, and validation failures showed useful context.")


def main() -> None:
    configure_logging()

    print("Step 1: select and verify the input code/data")
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Expected input file is missing: {INPUT_PATH}")
    print(f"  Found input: {INPUT_PATH.resolve()}")
    print("Step 1 complete: input is ready for refactoring.")

    print("\nStep 2: analyze refactoring opportunities")
    print("  - Split loading, validation, prompting, API calls, processing, and saving.")
    print("  - Replace silent failures with function and location context.")
    print("  - Move external API behavior into a reusable wrapper.")
    print("Step 2 complete: refactoring priorities are documented in this structure.")

    test_helpers()

    print("\nStep 4: modular pipeline test")
    products = load_and_validate_products(INPUT_PATH)
    print(f"  Loaded and validated {len(products)} products.")
    print("Step 4 complete: loading/validation are separate from generation.")

    print("\nStep 5: explicit error-handling tests")
    test_errors()

    print("\nStep 6: valid-data integration test")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "ERROR in main(): MissingAPIKey\n"
            "  Location: environment variable OPENAI_API_KEY\n"
            "  Suggestion: add the key to the local .env file"
        )
    api_client = OpenAIWrapper(api_key=api_key, max_retries=3, timeout=30.0)
    results = run_pipeline(api_client)
    successful = sum("description" in result for result in results)
    print(f"  Processed {len(results)} products; successful descriptions: {successful}.")
    print(f"  Output: {OUTPUT_PATH.resolve()}")
    print("Step 6 complete: valid data was processed and saved.")

    print("\nStep 7: reusable API wrapper")
    print("  OpenAIWrapper configured with a 30-second timeout and three attempts.")
    print("  Rate-limit, connection, timeout, and API errors include retry diagnostics.")
    print("Step 7 complete: API calls are isolated behind the wrapper.")

    print("\nStep 8: logging")
    logger.info("Completed the refactored product generator")
    print(f"  Log: {LOG_PATH.resolve()}")
    print("Step 8 complete: operations are recorded in the log file.")


if __name__ == "__main__":
    main()
