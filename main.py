import logging
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

from error_handling import format_error_report
from mono_breakdown import load_and_validate_products, process_products, save_results

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def run_pipeline(
    input_json: str = "products.json",
    output_json: str = "results.json",
    model: str = "gpt-4o-mini",
    max_tokens: int = 300,
) -> list[dict]:
    """Run the full product description pipeline end-to-end."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        report = format_error_report(
            function_name="run_pipeline",
            error_type="EnvironmentError",
            context="Environment variable OPENAI_API_KEY",
            error_message="OPENAI_API_KEY is not set or is empty.",
            helpful_tip="Add OPENAI_API_KEY=your_key to a .env file or set it in your shell.",
        )
        logger.error("\n%s", report)
        raise EnvironmentError(report)

    client = OpenAI(api_key=api_key)
    products = load_and_validate_products(input_json)
    results = process_products(
        products=products,
        api_client=client,
        model=model,
        max_tokens=max_tokens,
    )
    save_results(results, output_json)
    return results


if __name__ == "__main__":
    try:
        generated = run_pipeline()
        print(f"Done. Generated {len(generated)} product description(s) -> results.json")
    except Exception:
        sys.exit(1)