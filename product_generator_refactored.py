"""Refactored product description generator (Step 5: Explicit error handling)."""

import base64
import json
import os
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

from openai import APIConnectionError, APIError, APITimeoutError
from pydantic import BaseModel, Field, ValidationError, field_validator


def format_error_report(
    function_name: str,
    error_type: str,
    location: str,
    message: str,
    suggestion: str,
) -> str:
    """Format a standardized diagnostic message showing WHAT, WHERE, and WHY."""
    return (
        f"ERROR in {function_name}(): {error_type}\n"
        f"  Location: {location}\n"
        f"  Message: {message}\n"
        f"  Suggestion: {suggestion}"
    )


def emit_error(
    function_name: str,
    error_type: str,
    location: str,
    message: str,
    suggestion: str,
) -> str:
    """Print a standardized error diagnostic immediately so failures are never silent."""
    report = format_error_report(
        function_name=function_name,
        error_type=error_type,
        location=location,
        message=message,
        suggestion=suggestion,
    )
    print(report)
    return report


class ProductRecord(BaseModel):
    """Schema for validating an incoming product record."""

    id: str = "unknown"
    productDisplayName: str = ""
    masterCategory: str = ""
    subCategory: str = ""
    articleType: str = ""
    baseColour: str = ""
    price: Optional[float] = None
    image: Any = None

    @field_validator("price")
    @classmethod
    def price_must_be_positive(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and value <= 0:
            raise ValueError("Price must be positive")
        return value


class ListingOutput(BaseModel):
    """Schema for validating a generated product listing."""

    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    category: str = ""
    color: str = ""
    features: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)


def get_listing_schema() -> Dict[str, Any]:
    """Return the strict JSON schema for a generated product listing."""
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "description": {"type": "string"},
            "category": {"type": "string"},
            "color": {"type": "string"},
            "features": {"type": "array", "items": {"type": "string"}},
            "tags": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "title",
            "description",
            "category",
            "color",
            "features",
            "tags",
        ],
        "additionalProperties": False,
    }


def load_json_file(file_path: str) -> Any:
    """Load and parse a JSON file with explicit error reporting."""
    try:
        with open(file_path, "r", encoding="utf-8") as file_obj:
            return json.load(file_obj)
    except FileNotFoundError as exc:
        emit_error(
            function_name="load_json_file",
            error_type="FileNotFoundError",
            location=f"File '{file_path}' (cwd: {os.getcwd()})",
            message=str(exc),
            suggestion="Check that the file path is correct and the file exists before running.",
        )
        raise
    except json.JSONDecodeError as exc:
        emit_error(
            function_name="load_json_file",
            error_type="JSONDecodeError",
            location=f"File '{file_path}', line {exc.lineno}, column {exc.colno}",
            message=exc.msg,
            suggestion=f"Inspect JSON syntax near line {exc.lineno} (missing comma, quote, or bracket).",
        )
        raise
    except OSError as exc:
        emit_error(
            function_name="load_json_file",
            error_type=type(exc).__name__,
            location=f"File '{file_path}'",
            message=str(exc),
            suggestion="Verify file permissions and ensure the path points to a readable file.",
        )
        raise


def pil_image_to_data_url(image: Any, product_id: str = "unknown") -> str:
    """Convert a PIL image object into a base64 PNG data URL."""
    if image is None or not hasattr(image, "save"):
        emit_error(
            function_name="pil_image_to_data_url",
            error_type="ValueError",
            location=f"Product ID '{product_id}'",
            message="Product image is missing or is not a PIL image object.",
            suggestion="Provide a valid PIL Image object (e.g., from Image.open(...) or dataset).",
        )
        raise ValueError(f"Invalid or missing image for product '{product_id}'.")

    try:
        buffer = BytesIO()
        image.convert("RGB").save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{encoded}"
    except Exception as exc:
        emit_error(
            function_name="pil_image_to_data_url",
            error_type=type(exc).__name__,
            location=f"Product ID '{product_id}'",
            message=str(exc),
            suggestion="Ensure the image is not corrupted and supports RGB conversion/PNG encoding.",
        )
        raise


def extract_product_metadata(product: ProductRecord) -> Dict[str, str]:
    """Extract normalized product metadata fields from a validated ProductRecord."""
    return {
        "name": product.productDisplayName,
        "category": product.masterCategory,
        "subcategory": product.subCategory,
        "article_type": product.articleType,
        "color": product.baseColour,
    }


def build_listing_prompt(metadata: Dict[str, str]) -> str:
    """Create the prompt for generating a product listing from metadata."""
    return (
        "Create a concise ecommerce product listing based on the image. "
        "Use the metadata as hints, but do not invent details that cannot be seen. "
        "Return a title, description, category, color, visible features, and search tags.\n\n"
        f"Product metadata: {json.dumps(metadata)}"
    )


def parse_listing_response(response: Any, product_id: str = "unknown") -> Dict[str, Any]:
    """Validate response status, parse JSON output text, and validate with Pydantic."""
    status = getattr(response, "status", None)
    if status != "completed":
        emit_error(
            function_name="parse_listing_response",
            error_type="RuntimeError",
            location=f"Product ID '{product_id}', response status='{status}'",
            message=f"API request did not complete (status={status}).",
            suggestion="Check model availability, token/content limits, or retry the request.",
        )
        raise RuntimeError(f"API request did not complete: {status}")

    try:
        raw_data = json.loads(response.output_text)
    except json.JSONDecodeError as exc:
        emit_error(
            function_name="parse_listing_response",
            error_type="JSONDecodeError",
            location=f"Product ID '{product_id}', line {exc.lineno}, col {exc.colno}",
            message=exc.msg,
            suggestion="Verify structured output schema settings and response payload.",
        )
        raise

    try:
        validated = ListingOutput(**raw_data)
        return validated.model_dump()
    except ValidationError as exc:
        field_details = "; ".join(
            f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        )
        emit_error(
            function_name="parse_listing_response",
            error_type="ValidationError",
            location=f"Product ID '{product_id}'",
            message=f"Model output failed schema validation -> {field_details}",
            suggestion="Check ListingOutput fields and prompt instructions.",
        )
        raise


def validate_product_item(
    raw_item: Dict[str, Any],
    index: int = 0,
) -> Optional[ProductRecord]:
    """Validate a single raw product dictionary into a ProductRecord."""
    if not isinstance(raw_item, dict):
        emit_error(
            function_name="validate_product_item",
            error_type="TypeError",
            location=f"Item index {index}",
            message=f"Expected dict, got {type(raw_item).__name__}.",
            suggestion="Ensure each entry in 'products' is a JSON object.",
        )
        return None

    normalized = dict(raw_item)
    if not normalized.get("id"):
        normalized["id"] = str(index)

    try:
        return ProductRecord(**normalized)
    except ValidationError as exc:
        invalid_lines = []
        for err in exc.errors():
            loc_str = ".".join(str(part) for part in err.get("loc", ()))
            invalid_lines.append(f"{loc_str}: {err.get('msg')}")
        emit_error(
            function_name="validate_product_item",
            error_type="ValidationError",
            location=f"Item index {index}, Product ID '{normalized.get('id')}'",
            message="Invalid product fields -> " + "; ".join(invalid_lines),
            suggestion="Fix the invalid field values (e.g., positive price, valid types) in input data.",
        )
        return None


def load_and_validate_products(json_path: str) -> List[ProductRecord]:
    """Load products JSON and return list of valid ProductRecord instances."""
    data = load_json_file(json_path)
    if not isinstance(data, dict) or not isinstance(data.get("products"), list):
        emit_error(
            function_name="load_and_validate_products",
            error_type="ValueError",
            location=f"File '{json_path}'",
            message="Expected top-level JSON object with a 'products' list.",
            suggestion="Ensure JSON has the structure {\"products\": [ ... ]}.",
        )
        raise ValueError(f"Invalid root structure in '{json_path}'.")

    valid_products: List[ProductRecord] = []
    for idx, raw_item in enumerate(data["products"]):
        record = validate_product_item(raw_item, index=idx)
        if record is not None:
            valid_products.append(record)
    return valid_products


def generate_listing_for_product(
    product: ProductRecord,
    client: Any,
    model: str = "gpt-4o",
) -> Dict[str, Any]:
    """Generate and parse a product listing for a single validated product."""
    image_data_url = pil_image_to_data_url(product.image, product_id=product.id)
    metadata = extract_product_metadata(product)
    prompt = build_listing_prompt(metadata)

    try:
        response = client.responses.create(
            model=model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompt},
                        {"type": "input_image", "image_url": image_data_url},
                    ],
                }
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "product_listing",
                    "strict": True,
                    "schema": get_listing_schema(),
                }
            },
        )
        return parse_listing_response(response, product_id=product.id)
    except (APIConnectionError, APITimeoutError) as exc:
        emit_error(
            function_name="generate_listing_for_product",
            error_type=type(exc).__name__,
            location=f"Product '{product.productDisplayName}' (ID: {product.id}), model='{model}'",
            message=str(exc),
            suggestion="Check internet connection, firewall/proxy settings, or retry after a brief pause.",
        )
        raise
    except APIError as exc:
        status_code = getattr(exc, "status_code", "N/A")
        emit_error(
            function_name="generate_listing_for_product",
            error_type=f"APIError ({type(exc).__name__})",
            location=f"Product '{product.productDisplayName}' (ID: {product.id}), status={status_code}, model='{model}'",
            message=str(exc),
            suggestion="Verify OPENAI_API_KEY, account quota/billing, rate limits, or model access.",
        )
        raise
    except (ConnectionError, TimeoutError, OSError) as exc:
        emit_error(
            function_name="generate_listing_for_product",
            error_type=type(exc).__name__,
            location=f"Product '{product.productDisplayName}' (ID: {product.id}), model='{model}'",
            message=str(exc),
            suggestion="Check network connectivity and timeout settings before retrying.",
        )
        raise


def process_products(
    products: List[ProductRecord],
    client: Any,
    model: str = "gpt-4o",
) -> List[Dict[str, Any]]:
    """Orchestrate listing generation across products without hiding per-item failures."""
    results: List[Dict[str, Any]] = []
    for idx, product in enumerate(products):
        try:
            listing = generate_listing_for_product(product, client=client, model=model)
            results.append(
                {
                    "product_index": idx,
                    "product_id": product.id,
                    "status": "success",
                    "listing": listing,
                }
            )
        except Exception as exc:
            report = emit_error(
                function_name="process_products",
                error_type=type(exc).__name__,
                location=f"Index {idx}, Product ID '{product.id}'",
                message=str(exc),
                suggestion="Review the preceding error details above and fix input/API conditions.",
            )
            results.append(
                {
                    "product_index": idx,
                    "product_id": product.id,
                    "status": "error",
                    "error": report,
                }
            )
    return results


def save_results(results: List[Dict[str, Any]], output_path: str) -> Path:
    """Save processing results to a JSON file with explicit file error handling."""
    path = Path(output_path)
    try:
        path.write_text(
            json.dumps(results, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return path.resolve()
    except OSError as exc:
        emit_error(
            function_name="save_results",
            error_type=type(exc).__name__,
            location=f"Output file '{output_path}' (cwd: {os.getcwd()})",
            message=str(exc),
            suggestion="Ensure the parent directory exists and you have write permissions.",
        )
        raise
