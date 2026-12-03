import json
import logging
import os
from typing import Any, List, Optional

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)
from pydantic import BaseModel, Field, ValidationError, field_validator

logger = logging.getLogger(__name__)


class Product(BaseModel):
    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    price: float
    features: List[str] = Field(default_factory=list)

    @field_validator("price")
    @classmethod
    def price_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Price must be greater than 0")
        return v


def format_error_report(
    function_name: str,
    error_type: str,
    context: str,
    error_message: str,
    helpful_tip: str,
) -> str:
    """Build a consistent diagnostic message showing WHAT, WHERE, and WHY."""
    return (
        f"ERROR in {function_name}(): {error_type}\n"
        f"  Location: {context}\n"
        f"  Message: {error_message}\n"
        f"  Suggestion: {helpful_tip}"
    )


def create_product_prompt(product: Product) -> str:
    """Build the prompt sent to OpenAI for a validated Product."""
    features_str = ", ".join(product.features) if product.features else "None listed"
    return (
        f"Create a product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price:.2f}\n"
        f"Features: {features_str}\n\n"
        f"Generate a compelling product description."
    )


def parse_api_response(response: Any, product: Product) -> str:
    """Extract non-empty text from a chat completion response."""
    if not response or not getattr(response, "choices", None):
        raise ValueError("API response contained no choices.")

    content = response.choices[0].message.content
    if not content or not content.strip():
        raise ValueError(f"Empty description returned for product '{product.id}'.")

    return content.strip()


def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file with clear location and fix suggestions."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            report = format_error_report(
                function_name="load_json_file",
                error_type="ValueError",
                context=f"File '{file_path}', root element ({type(data).__name__})",
                error_message="Expected top-level JSON object (dictionary).",
                helpful_tip="Ensure the JSON file starts with '{' rather than '[' or a primitive.",
            )
            logger.error("\n%s", report)
            raise ValueError(report)
        return data
    except FileNotFoundError as exc:
        report = format_error_report(
            function_name="load_json_file",
            error_type="FileNotFoundError",
            context=f"File '{file_path}' (cwd: {os.getcwd()})",
            error_message=str(exc),
            helpful_tip="Check that the file path is correct and exists in the current directory.",
        )
        logger.error("\n%s", report)
        raise
    except json.JSONDecodeError as exc:
        report = format_error_report(
            function_name="load_json_file",
            error_type="JSONDecodeError",
            context=f"File '{file_path}', line {exc.lineno}, column {exc.colno}",
            error_message=exc.msg,
            helpful_tip=f"Check JSON syntax (commas, quotes, brackets) around line {exc.lineno}.",
        )
        logger.error("\n%s", report)
        raise


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Validate raw product dict with Pydantic and report invalid fields clearly."""
    product_id = product_dict.get("id", "unknown") if isinstance(product_dict, dict) else "unknown"

    if not isinstance(product_dict, dict):
        report = format_error_report(
            function_name="validate_product_data",
            error_type="TypeError",
            context=f"Product ID: {product_id} (got {type(product_dict).__name__})",
            error_message="Each product entry must be a JSON object/dictionary.",
            helpful_tip="Verify that every item inside 'products' is a '{ ... }' object.",
        )
        logger.error("\n%s", report)
        return None

    try:
        return Product(**product_dict)
    except ValidationError as exc:
        field_lines = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", [])) or "<root>"
            msg = err.get("msg", "Invalid value")
            field_lines.append(f"  - {loc}: {msg}")

        report = format_error_report(
            function_name="validate_product_data",
            error_type="ValidationError",
            context=f"Product ID: {product_id}",
            error_message="\n" + "\n".join(field_lines),
            helpful_tip="Fix the invalid fields or types listed above in your input JSON.",
        )
        logger.error("\n%s", report)
        return None


def generate_description(
    product: Product,
    api_client: Any,
    model: str = "gpt-4o-mini",
    max_tokens: int = 300,
) -> str:
    """Call OpenAI chat completions for one Product and surface clear API error reports."""
    prompt = create_product_prompt(product)
    context = f"Product: {product.name} (ID: {product.id}), model={model}"

    try:
        response = api_client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return parse_api_response(response, product)
    except (
        AuthenticationError,
        RateLimitError,
        APITimeoutError,
        APIConnectionError,
        APIError,
    ) as exc:
        status = getattr(exc, "status_code", "N/A")
        report = format_error_report(
            function_name="generate_description",
            error_type=type(exc).__name__,
            context=f"{context}, status_code={status}",
            error_message=str(exc),
            helpful_tip="Check OPENAI_API_KEY, billing/rate limits, network connection, or retry later.",
        )
        logger.error("\n%s", report)
        raise
    except Exception as exc:
        report = format_error_report(
            function_name="generate_description",
            error_type=type(exc).__name__,
            context=context,
            error_message=str(exc),
            helpful_tip="Inspect response structure or model parameters and try again.",
        )
        logger.error("\n%s", report)
        raise