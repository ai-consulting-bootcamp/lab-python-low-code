"""
Product Description Generator - Refactored Version

Ironhack Lab M2.02 - Python for Low Code
Path 2: Refactor Provided Starter Code

Features:
- Modular architecture
- Pydantic product validation
- Contextual error handling
- Reusable OpenAI API wrapper
- Exponential backoff and timeout handling
- Structured application logging
- Secure API credential management
"""

# ============================================================
# 1. IMPORTS
# ============================================================

import json
import os
import re
import time
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

from openai import (
    OpenAI,
    APIError,
    APIConnectionError,
    APITimeoutError,
    RateLimitError,
    InternalServerError
)


# ============================================================
# 2. CONFIGURATION AND LOGGING
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = BASE_DIR / "evidence"

MODEL_NAME = "gpt-4o-mini"

logger = logging.getLogger("product_generator")


def configure_logging() -> Path:
    """Configure timestamped console and file logging."""

    EVIDENCE_DIR.mkdir(exist_ok=True)

    log_path = EVIDENCE_DIR / (
        f"product_generator_"
        f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    )

    logger.setLevel(logging.INFO)
    logger.propagate = False

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    file_handler = logging.FileHandler(
        log_path,
        encoding="utf-8"
    )

    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)

    logger.info("Product generator logging initialized.")

    return log_path


def sanitize_error(error) -> str:
    """Remove potentially sensitive API credentials."""

    message = str(error)

    configured_key = os.getenv("OPENAI_API_KEY")

    if configured_key:
        message = message.replace(
            configured_key,
            "[REDACTED]"
        )

    return re.sub(
        r"sk-[A-Za-z0-9_-]+",
        "[REDACTED]",
        message
    )


def log_error(
    function_name: str,
    error_type: str,
    location: str,
    message: str,
    suggestion: str,
    level: int = logging.ERROR
) -> None:
    """Produce standardized contextual error diagnostics."""

    logger.log(
        level,
        f"ERROR in {function_name}(): {error_type}\n"
        f"  Location: {location}\n"
        f"  Message: {sanitize_error(message)}\n"
        f"  Suggestion: {suggestion}"
    )


# ============================================================
# 3. PYDANTIC PRODUCT MODEL
# ============================================================

class Product(BaseModel):

    id: str
    name: str
    category: str
    price: float = Field(gt=0)
    features: List[str] = Field(default_factory=list)


# ============================================================
# 4. HELPER FUNCTIONS
# ============================================================

# Helper 1
def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file."""

    logger.info(f"Loading JSON file: {file_path}")

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        logger.info(
            f"JSON file loaded successfully: {file_path}"
        )

        return data

    except FileNotFoundError as e:

        log_error(
            "load_json_file",
            type(e).__name__,
            f"{file_path}; Current directory: {os.getcwd()}",
            str(e),
            "Check that the file path is correct."
        )

        raise

    except json.JSONDecodeError as e:

        log_error(
            "load_json_file",
            type(e).__name__,
            f"{file_path}, line {e.lineno}, column {e.colno}",
            e.msg,
            "Correct the JSON syntax."
        )

        raise

    except OSError as e:

        log_error(
            "load_json_file",
            type(e).__name__,
            file_path,
            str(e),
            "Check file permissions and accessibility."
        )

        raise


# Helper 2
def validate_product_data(
    product_dict: dict
) -> Optional[Product]:
    """Validate an individual product using Pydantic."""

    product_id = product_dict.get("id", "unknown")

    logger.info(f"Validating product: {product_id}")

    try:

        product = Product(**product_dict)

        logger.info(
            f"Product {product_id} validated successfully."
        )

        return product

    except ValidationError as e:

        errors = []

        for error in e.errors():

            field = ".".join(
                str(item) for item in error["loc"]
            )

            errors.append(
                f"{field}: {error['msg']}"
            )

        log_error(
            "validate_product_data",
            "ValidationError",
            f"Product ID: {product_id}",
            "; ".join(errors),
            "Fix the invalid fields listed above.",
            level=logging.WARNING
        )

        return None


# Helper 3
def create_product_prompt(product: Product) -> str:
    """Create a prompt using validated product information."""

    logger.debug(f"Creating prompt for product {product.id}")

    features = ", ".join(product.features)

    return f"""Create a product description for:

Name: {product.name}
Category: {product.category}
Price: ${product.price:.2f}
Features: {features}

Generate a compelling product description.
Use only the supplied product information.
Do not invent product features or specifications.
"""


# Helper 4
def parse_api_response(response) -> str:
    """Extract and validate the generated description."""

    try:

        description = response.choices[0].message.content

        if not isinstance(description, str) or not description.strip():
            raise ValueError(
                "API response contains no valid description."
            )

        logger.debug("API response parsed successfully.")

        return description.strip()

    except (
        AttributeError,
        IndexError,
        TypeError,
        ValueError
    ) as e:

        log_error(
            "parse_api_response",
            type(e).__name__,
            "OpenAI response parsing",
            str(e),
            "Check the API response structure and content."
        )

        raise


# Helper 5
def format_output(
    product: Product,
    description: str
) -> dict:
    """Format the result as a structured dictionary."""

    logger.debug(f"Formatting output for product {product.id}")

    return {
        "product_id": product.id,
        "name": product.name,
        "description": description
    }


# ============================================================
# 5. REUSABLE OPENAI API WRAPPER
# ============================================================

class OpenAIWrapper:
    """Handle API calls, timeouts and bounded retries."""

    def __init__(
        self,
        api_key: str,
        max_retries: int = 3,
        timeout: int = 30
    ):

        if max_retries < 1:
            raise ValueError(
                "max_retries must be at least 1."
            )

        self.client = OpenAI(
            api_key=api_key,
            timeout=timeout,
            max_retries=0
        )

        self.max_retries = max_retries
        self.timeout = timeout

        logger.info(
            f"OpenAIWrapper initialized: "
            f"Maximum attempts={max_retries}, "
            f"Timeout={timeout}s"
        )

    def generate_description(
        self,
        prompt: str,
        model: str = MODEL_NAME
    ) -> str:
        """Generate a description with exponential backoff."""

        for attempt in range(self.max_retries):

            logger.info(
                f"API attempt {attempt + 1}/{self.max_retries}, "
                f"model={model}"
            )

            try:

                response = self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "user", "content": prompt}
                    ]
                )

                description = parse_api_response(response)

                logger.info("API response parsed successfully.")

                return description

            except (
                APITimeoutError,
                APIConnectionError,
                RateLimitError,
                InternalServerError
            ) as e:

                log_error(
                    "OpenAIWrapper.generate_description",
                    type(e).__name__,
                    f"Attempt {attempt + 1}/{self.max_retries}",
                    f"Status: {getattr(e, 'status_code', 'N/A')}; "
                    f"{sanitize_error(e)}",
                    "Check connectivity or API availability.",
                    level=logging.WARNING
                )

                if attempt < self.max_retries - 1:

                    wait_time = 2 ** attempt

                    logger.warning(
                        f"Retrying after {type(e).__name__} "
                        f"in {wait_time} seconds."
                    )

                    time.sleep(wait_time)

                else:

                    logger.error("Maximum API attempts reached.")

                    raise

            except APIError as e:

                log_error(
                    "OpenAIWrapper.generate_description",
                    type(e).__name__,
                    "OpenAI API invocation",
                    f"Status: {getattr(e, 'status_code', 'N/A')}; "
                    f"{sanitize_error(e)}",
                    "Check credentials and request parameters."
                )

                logger.error("Non-retryable error. Retry skipped.")

                raise


# ============================================================
# 6. MODULAR FUNCTIONS
# ============================================================

# Modular Function 1
def load_and_validate_products(
    json_path: str
) -> List[Product]:
    """Load and validate the product collection."""

    logger.info(f"Loading products from {json_path}")

    data = load_json_file(json_path)

    if not isinstance(data, dict) or not isinstance(
        data.get("products"), list
    ):

        message = (
            "Expected a JSON object containing a products list."
        )

        log_error(
            "load_and_validate_products",
            "ValueError",
            json_path,
            message,
            "Check the input JSON structure."
        )

        raise ValueError(message)

    products = []

    for index, item in enumerate(data["products"], start=1):

        if not isinstance(item, dict):

            log_error(
                "load_and_validate_products",
                "TypeError",
                f"{json_path}, record {index}",
                "Product record must be a dictionary.",
                "Correct the product record structure.",
                level=logging.WARNING
            )

            continue

        product = validate_product_data(item)

        if product is not None:
            products.append(product)

    rejected_count = len(data["products"]) - len(products)

    logger.info(
        f"Validated {len(products)} products; "
        f"rejected {rejected_count}."
    )

    return products


# Modular Function 2
def generate_description(
    product: Product,
    api_client
) -> str:
    """Generate a description using the API wrapper."""

    logger.info(
        f"Generating description for {product.name} "
        f"(ID: {product.id})"
    )

    prompt = create_product_prompt(product)

    try:

        description = api_client.generate_description(prompt)

        logger.info(
            f"Description generated successfully for {product.id}"
        )

        return description

    except APIError as e:

        log_error(
            "generate_description",
            type(e).__name__,
            f"Product '{product.name}' (ID: {product.id})",
            f"Status: {getattr(e, 'status_code', 'N/A')}; "
            f"{sanitize_error(e)}",
            "Review API wrapper diagnostics."
        )

        raise


# Modular Function 3
def process_products(
    products: List[Product],
    api_client
) -> List[dict]:
    """Process products and preserve individual failure records."""

    results = []
    successful = 0
    failed = 0

    logger.info(
        f"Starting processing of {len(products)} products."
    )

    for product in products:

        try:

            description = generate_description(
                product,
                api_client
            )

            results.append(
                format_output(product, description)
            )

            successful += 1

            logger.info(
                f"Product {product.id} processed successfully."
            )

        except (
            APIError,
            AttributeError,
            IndexError,
            TypeError,
            ValueError
        ) as e:

            log_error(
                "process_products",
                type(e).__name__,
                f"Product '{product.name}' (ID: {product.id})",
                "Description generation or parsing failed.",
                "Review the preceding diagnostic messages."
            )

            results.append({
                "product_id": product.id,
                "name": product.name,
                "description": None,
                "status": "failed",
                "error_type": type(e).__name__
            })

            failed += 1

    logger.info(
        f"Processing summary: Total={len(products)}, "
        f"Successful={successful}, Failed={failed}"
    )

    return results


# Modular Function 4
def save_results(
    results: List[dict],
    output_path: str
) -> None:
    """Save generated results to a JSON file."""

    logger.info(f"Saving results to {output_path}")

    try:

        with open(output_path, "w", encoding="utf-8") as file:

            json.dump(
                results,
                file,
                indent=2,
                ensure_ascii=False
            )

        logger.info(
            f"Saved {len(results)} records to {output_path}"
        )

    except OSError as e:

        log_error(
            "save_results",
            type(e).__name__,
            output_path,
            str(e),
            "Check the output directory and permissions."
        )

        raise

    except (TypeError, ValueError) as e:

        log_error(
            "save_results",
            type(e).__name__,
            output_path,
            str(e),
            "Ensure results contain JSON-compatible data."
        )

        raise


# ============================================================
# 7. MAIN ORCHESTRATION FUNCTION
# ============================================================

def generate_product_descriptions(
    json_file: str,
    api_client,
    output_path: str = "results.json"
) -> List[dict]:
    """Coordinate the complete product generation workflow."""

    logger.info(
        f"Starting product generation workflow. "
        f"Input: {json_file}; Output: {output_path}"
    )

    products = load_and_validate_products(json_file)

    results = process_products(products, api_client)

    save_results(results, output_path)

    logger.info(
        f"Workflow completed. "
        f"Total output records: {len(results)}"
    )

    return results


# ============================================================
# 8. APPLICATION ENTRY POINT
# ============================================================

def main() -> int:
    """Configure and execute the standalone application."""

    log_path = configure_logging()

    # Load credentials securely
    load_dotenv(BASE_DIR / ".env")

    if not os.getenv("OPENAI_API_KEY"):

        load_dotenv(
            BASE_DIR / "../../Week1Day4/.env"
        )

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:

        log_error(
            "main",
            "ConfigurationError",
            "Environment variables",
            "OPENAI_API_KEY is missing.",
            "Configure the API key in your environment."
        )

        return 1

    try:

        api_client = OpenAIWrapper(
            api_key=api_key,
            max_retries=3,
            timeout=30
        )

        input_path = BASE_DIR / "products.json"

        # Preserve the earlier notebook execution evidence
        output_path = EVIDENCE_DIR / "final_results.json"

        start_time = time.perf_counter()

        results = generate_product_descriptions(
            str(input_path),
            api_client,
            str(output_path)
        )

        successful = sum(
            isinstance(result.get("description"), str)
            and bool(result["description"].strip())
            for result in results
        )

        failed = len(results) - successful

        elapsed = time.perf_counter() - start_time

        saved_results = load_json_file(str(output_path))

        output_verified = saved_results == results

        passed = (
            len(results) > 0
            and failed == 0
            and output_verified
        )

        logger.info(
            f"Final execution summary: "
            f"Total={len(results)}, "
            f"Successful={successful}, "
            f"Failed={failed}, "
            f"Output verified={output_verified}, "
            f"Duration={elapsed:.2f}s"
        )

        logger.info(f"Output file: {output_path}")
        logger.info(f"Log file: {log_path}")

        logger.info(
            f"OVERALL STATUS: {'PASS' if passed else 'FAIL'}"
        )

        return 0 if passed else 1

    except (
        APIError,
        OSError,
        ValueError,
        TypeError
    ) as e:

        log_error(
            "main",
            type(e).__name__,
            "Application execution",
            sanitize_error(e),
            "Review the application log and input configuration."
        )

        return 1


if __name__ == "__main__":
    raise SystemExit(main())