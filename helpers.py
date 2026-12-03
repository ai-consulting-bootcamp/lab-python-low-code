import inspect
import json
import logging
from pathlib import Path
from typing import Any, List, Optional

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


def _where_am_i(levels_back: int = 1) -> str:
    """Return 'function_name in file_name:line_no' for clear error location."""
    frame = inspect.currentframe()
    try:
        target = frame
        for _ in range(levels_back + 1):
            if target is None:
                break
            target = target.f_back
        if target is None:
            return "unknown_location"
        func_name = target.f_code.co_name
        file_name = Path(target.f_code.co_filename).name
        line_no = target.f_lineno
        return f"{func_name} ({file_name}:{line_no})"
    finally:
        del frame


def load_json_file(file_path: str) -> dict:
    """Load and parse a JSON file with explicit WHERE and WHY error details."""
    location = _where_am_i(levels_back=1)
    path = Path(file_path)

    try:
        raw_text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"[WHERE: {location}] File not found: '{path.resolve()}'. "
            f"[WHY: Check that the file path is spelled right and exists in your working directory.]"
        ) from exc
    except OSError as exc:
        raise OSError(
            f"[WHERE: {location}] Could not read file '{path}'. "
            f"[WHY: {exc.strerror or str(exc)}. Check file permissions or whether the path is a directory.]"
        ) from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"[WHERE: {location}] Invalid JSON in '{path}' at line {exc.lineno}, col {exc.colno}. "
            f"[WHY: {exc.msg}. Check for missing commas, quotes, or trailing commas.]"
        ) from exc

    if not isinstance(data, dict):
        raise ValueError(
            f"[WHERE: {location}] Unexpected JSON root type '{type(data).__name__}' in '{path}'. "
            f"[WHY: Expected a top-level JSON object (dict), e.g. {{'products': [...]}}.]"
        )

    return data


def validate_product_data(product_dict: dict) -> Optional[Product]:
    """Validate product data using Pydantic and log WHICH fields failed and WHY."""
    location = _where_am_i(levels_back=1)
    item_id = product_dict.get("id", "<missing_id>") if isinstance(product_dict, dict) else "<not_a_dict>"

    if not isinstance(product_dict, dict):
        logger.error(
            "[WHERE: %s] Invalid product entry '%s' | WHAT: Expected dict, got %s | "
            "WHY: Each item in 'products' must be a JSON object.",
            location,
            item_id,
            type(product_dict).__name__,
        )
        return None

    try:
        return Product(**product_dict)
    except ValidationError as exc:
        issues = []
        for err in exc.errors():
            field_path = " -> ".join(str(part) for part in err.get("loc", [])) or "<root>"
            reason = err.get("msg", "validation error")
            bad_value = err.get("input")
            issues.append(f"field '{field_path}' (got {bad_value!r}): {reason}")

        logger.error(
            "[WHERE: %s] Product validation failed for id='%s' | WHAT: %d field error(s) | WHY: %s",
            location,
            item_id,
            len(issues),
            "; ".join(issues),
        )
        return None


def create_product_prompt(product: Product) -> str:
    """Generate a clear OpenAI prompt from a validated Product instance."""
    features_text = ", ".join(product.features) if product.features else "None listed"
    return (
        f"Create a compelling product description for:\n"
        f"Name: {product.name}\n"
        f"Category: {product.category}\n"
        f"Price: ${product.price:.2f}\n"
        f"Features: {features_text}\n\n"
        f"Write a concise, engaging description highlighting key benefits."
    )


def parse_api_response(response: Any) -> str:
    """Extract and validate text content from an OpenAI chat completion response."""
    location = _where_am_i(levels_back=1)

    if response is None or not getattr(response, "choices", None):
        raise ValueError(
            f"[WHERE: {location}] Empty or malformed API response (no 'choices' found). "
            f"[WHY: The model response may have been blocked or returned an unexpected structure.]"
        )

    first_choice = response.choices[0]
    message = getattr(first_choice, "message", None)
    content = getattr(message, "content", None)

    if not isinstance(content, str) or not content.strip():
        finish_reason = getattr(first_choice, "finish_reason", "unknown")
        raise ValueError(
            f"[WHERE: {location}] API returned empty description text (finish_reason='{finish_reason}'). "
            f"[WHY: Token limits, content filtering, or an empty model message prevented text output.]"
        )

    return content.strip()


def format_output(product: Product, description: str) -> dict:
    """Format a single product's generated description for JSON output."""
    return {
        "product_id": product.id,
        "name": product.name,
        "description": description,
    }