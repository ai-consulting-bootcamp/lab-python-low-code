import json
import logging
from pathlib import Path
from typing import Any, List

from error_handling import (
    Product,
    format_error_report,
    generate_description,
    load_json_file,
    validate_product_data,
)

logger = logging.getLogger(__name__)


def load_and_validate_products(json_path: str) -> List[Product]:
    """Load JSON file and return valid Product instances while reporting invalid entries."""
    data = load_json_file(json_path)

    raw_products = data.get("products")
    if not isinstance(raw_products, list):
        report = format_error_report(
            function_name="load_and_validate_products",
            error_type="ValueError",
            context=f"File '{json_path}', key 'products' ({type(raw_products).__name__})",
            error_message="Expected 'products' to be a JSON list.",
            helpful_tip="Ensure your JSON file has a top-level 'products': [ ... ] array.",
        )
        logger.error("\n%s", report)
        raise ValueError(report)

    valid_products: List[Product] = []
    skipped = 0

    for idx, item in enumerate(raw_products):
        product = validate_product_data(item)
        if product is not None:
            valid_products.append(product)
        else:
            skipped += 1
            logger.warning(
                "Skipped invalid product at index %d in '%s'.",
                idx,
                json_path,
            )

    logger.info(
        "Validated %d product(s) (%d skipped) from '%s'.",
        len(valid_products),
        skipped,
        json_path,
    )
    return valid_products


def process_products(
    products: List[Product],
    api_client: Any,
    model: str = "gpt-4o-mini",
    max_tokens: int = 300,
) -> List[dict]:
    """Process validated products one by one, isolating per-item errors."""
    results: List[dict] = []
    failures: List[str] = []

    for product in products:
        try:
            description = generate_description(
                product=product,
                api_client=api_client,
                model=model,
                max_tokens=max_tokens,
            )
            results.append(
                {
                    "product_id": product.id,
                    "name": product.name,
                    "description": description,
                }
            )
        except Exception as exc:
            failures.append(f"{product.id}: {type(exc).__name__}")
            report = format_error_report(
                function_name="process_products",
                error_type=type(exc).__name__,
                context=f"Product ID: {product.id} ({product.name})",
                error_message=str(exc),
                helpful_tip="Continuing batch with remaining products; inspect logs for this item.",
            )
            logger.error("\n%s", report)

    if failures:
        logger.warning(
            "Batch finished with %d succeeded and %d failed: %s",
            len(results),
            len(failures),
            ", ".join(failures),
        )

    return results


def save_results(results: List[dict], output_path: str) -> None:
    """Save generated descriptions to a JSON file with explicit error reporting."""
    path = Path(output_path)
    try:
        if path.parent and str(path.parent) not in ("", "."):
            path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Saved %d result(s) to '%s'.", len(results), path.resolve())
    except OSError as exc:
        report = format_error_report(
            function_name="save_results",
            error_type=type(exc).__name__,
            context=f"Output file '{path.resolve()}'",
            error_message=str(exc),
            helpful_tip="Check folder permissions, path validity, and available disk space.",
        )
        logger.error("\n%s", report)
        raise