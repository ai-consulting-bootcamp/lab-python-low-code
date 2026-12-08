
"""
Original vs. Refactored Product Generator Comparison

Author: Ha Son Phuong
Ironhack Day 7 — Python for Low Code
"""

import json

from pydantic import ValidationError

from product_helpers import (
    load_json_file,
    save_json_file,
    validate_listing
)


# ==========================================
# Step 6.11 — Before-and-After Comparison
# ==========================================


def evaluate_listing(file_path):
    """Measure and validate a generated product listing."""

    listing = load_json_file(file_path)

    metrics = {
        "title_characters": len(listing["title"]),
        "description_words": len(
            listing["description"].split()
        ),
        "number_of_features": len(
            listing["features"]
        ),
        "number_of_keywords": len(
            listing["keywords"].split(",")
        ),
        "validation_passed": False,
        "validation_errors": []
    }

    try:

        validate_listing(listing)

        metrics["validation_passed"] = True

    except ValidationError as e:

        metrics["validation_errors"] = [
            {
                "field": ".".join(
                    str(part) for part in issue["loc"]
                ),
                "message": issue["msg"]
            }
            for issue in e.errors()
        ]

    return metrics


def main():
    """Compare original and refactored outputs."""

    original = evaluate_listing(
        "sample_listing.json"
    )

    refactored = evaluate_listing(
        "output/refactored_listing.json"
    )

    comparison = {
        "original": original,
        "refactored": refactored
    }

    print("\n=== BEFORE-AND-AFTER COMPARISON ===\n")

    print(
        f"{'Metric':<25}"
        f"{'Original':>12}"
        f"{'Refactored':>15}"
    )

    print("-" * 52)

    for metric in [
        "title_characters",
        "description_words",
        "number_of_features",
        "number_of_keywords",
        "validation_passed"
    ]:

        print(
            f"{metric:<25}"
            f"{str(original[metric]):>12}"
            f"{str(refactored[metric]):>15}"
        )

    print("\n=== DETAILED RESULTS ===\n")

    print(json.dumps(
        comparison,
        indent=4,
        ensure_ascii=False
    ))

    save_json_file(
        comparison,
        "output/before_after_comparison.json"
    )

    print("\nComparison saved successfully.")


if __name__ == "__main__":
    main()
