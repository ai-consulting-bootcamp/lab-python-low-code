
"""
Product Listing Generator - Refactored Version
Ironhack Lab: From hacky script to "we could ship this"

The script defaults to SAFE MODE:
- It can load the product dataset.
- It does not make OpenAI API calls unless --live-api is supplied.
- Existing product listings are not overwritten.
"""

# ============================================================
# STEP 1: IMPORTS AND CONFIGURATION
# ============================================================

import argparse
import base64
import json
import os

from pathlib import Path

import pandas as pd

from datasets import load_dataset
from dotenv import load_dotenv
from openai import (
    OpenAI,
    APIError,
    APIConnectionError,
    APITimeoutError
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError


# Configuration constants
MODEL_NAME = "gpt-4o"
DATASET_NAME = "ashraq/fashion-product-images-small"
DATASET_SPLIT = "train[:100]"
MAX_PRODUCTS = 3

BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "product_images"
ERROR_LOG_PATH = BASE_DIR / "product_listing_errors.json"

REQUIRED_LISTING_FIELDS = [
    "title",
    "description",
    "features",
    "keywords"
]


# ============================================================
# STEP 2: PYDANTIC MODEL FOR PRODUCT LISTING VALIDATION
# ============================================================

class ProductListing(BaseModel):
    """Validate the structure and content of a generated listing."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    features: list[str] = Field(min_length=1)
    keywords: str = Field(min_length=1)


# ============================================================
# STEP 3: OPENAI CLIENT INITIALISATION
# ============================================================

def create_openai_client():
    """Load the API key and initialise the OpenAI client."""

    env_path = BASE_DIR / "API.env"

    load_dotenv(env_path, override=True)
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError(
            "ERROR in create_openai_client(): Missing API key\n"
            f"  Location: {env_path}\n"
            "  Suggestion: Check that API.env contains OPENAI_API_KEY."
        )

    return OpenAI(api_key=api_key)


# ============================================================
# STEP 4: DATASET AND IMAGE DIRECTORY SETUP
# ============================================================

def load_products():
    """Load the product dataset and return it as a DataFrame."""

    print("\nLoading product dataset...")

    try:
        dataset = load_dataset(
            DATASET_NAME,
            split=DATASET_SPLIT
        )

        products_df = pd.DataFrame(dataset)

        print("Successfully loaded", len(products_df), "products")
        print("Available columns:", products_df.columns.tolist())

        return products_df

    except Exception as e:
        print(
            "ERROR in load_products(): "
            f"{type(e).__name__}\n"
            f"  Message: {e}\n"
            "  Suggestion: Check your internet connection and "
            "dataset availability."
        )
        raise


def create_images_directory():
    """Create the product images directory if it does not exist."""

    try:
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        return IMAGES_DIR

    except OSError as e:
        print(
            "ERROR in create_images_directory(): OSError\n"
            f"  Location: {IMAGES_DIR}\n"
            f"  Message: {e}\n"
            "  Suggestion: Check folder permissions and available disk space."
        )
        raise


# ============================================================
# STEP 5: IMAGE ENCODING HELPER
# ============================================================

def encode_image_to_base64(image_path: Path) -> str:
    """Read an image file and return its Base64-encoded string."""

    try:
        with open(image_path, "rb") as img_file:
            encoded = base64.b64encode(
                img_file.read()
            ).decode("utf-8")

        return encoded

    except FileNotFoundError as e:
        print(
            "ERROR in encode_image_to_base64(): FileNotFoundError\n"
            f"  Image path: {image_path}\n"
            f"  Message: {e}\n"
            "  Suggestion: Check that the product image exists."
        )
        raise


# ============================================================
# STEP 6: PRODUCT LISTING PROMPT
# ============================================================

def create_product_listing_prompt(
    product_name: str,
    price: float | None,
    category: str,
    additional_info: str | None = None
) -> str:
    """Create a prompt for generating product listings."""

    price_info = (
        f"- Price: ${price:.2f}"
        if price is not None
        else ""
    )

    prompt = f"""You are an expert e-commerce copywriter.
Analyze the product image and create a compelling product listing.

Product Information:
- Name: {product_name}
{price_info}
- Category: {category}
{f'- Additional Info: {additional_info}' if additional_info else ''}

Please create a professional product listing that includes:

1. Product Title (catchy, SEO-friendly, 60 characters max)

2. Product Description (detailed, 150-200 words)
   - Highlight key features and benefits
   - Use persuasive language
   - Include relevant details visible in the image

3. Key Features (5-7 items)

4. SEO Keywords (10-15 relevant keywords)

Format your response as valid JSON only.
Do not include Markdown code fences or any text outside the JSON.

Use this structure:

{{
    "title": "Product title here",
    "description": "Full description here",
    "features": ["Feature 1", "Feature 2"],
    "keywords": "keyword1, keyword2"
}}

Be specific about what you see in the image.
Mention colors, materials, design elements,
and any distinctive features.
Do not invent product specifications that are not provided."""

    return prompt


# ============================================================
# STEP 7: OPENAI API CALL
# ============================================================

def call_openai_for_listing(
    client,
    prompt: str,
    encoded_image: str
) -> str:
    """Send the product image and prompt to OpenAI."""

    try:
        response = client.responses.create(
            model=MODEL_NAME,
            input=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": prompt
                        },
                        {
                            "type": "input_image",
                            "image_url": (
                                f"data:image/jpeg;base64,{encoded_image}"
                            )
                        }
                    ]
                }
            ]
        )

        return response.output_text

    except (APITimeoutError, APIConnectionError) as e:
        print(
            "ERROR in call_openai_for_listing(): Network error\n"
            f"  Error type: {type(e).__name__}\n"
            f"  Message: {e}\n"
            "  Suggestion: Check your internet connection or try again later."
        )
        raise

    except APIError as e:
        print(
            "ERROR in call_openai_for_listing(): APIError\n"
            f"  Error type: {type(e).__name__}\n"
            f"  Status code: {getattr(e, 'status_code', 'N/A')}\n"
            f"  Message: {e}\n"
            "  Suggestion: Check API access, rate limits and service status."
        )
        raise


# ============================================================
# STEP 8: PARSE AND VALIDATE GENERATED JSON
# ============================================================

def parse_product_listing_response(generated_listing: str) -> dict:
    """Parse JSON response and validate it using Pydantic."""

    cleaned_output = generated_listing.strip()

    # Remove Markdown code fences if present
    if cleaned_output.startswith("```"):
        lines = cleaned_output.splitlines()
        lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        cleaned_output = "\n".join(lines).strip()

    # Parse JSON response
    try:
        listing_data = json.loads(cleaned_output)

    except json.JSONDecodeError as e:
        print(
            "ERROR in parse_product_listing_response(): JSONDecodeError\n"
            f"  Line: {e.lineno}\n"
            f"  Column: {e.colno}\n"
            f"  Message: {e.msg}\n"
            "  Suggestion: Check the generated response for valid JSON."
        )
        raise

    # Validate fields and data types using Pydantic
    try:
        validated_listing = ProductListing.model_validate(listing_data)
        return validated_listing.model_dump()

    except ValidationError as e:
        print(
            "ERROR in parse_product_listing_response(): ValidationError\n"
            "  Invalid fields:\n"
        )

        for error in e.errors():
            print(
                f"    - Field: {error['loc']}\n"
                f"      Problem: {error['msg']}"
            )

        print(
            "  Suggestion: Check that all required fields have "
            "the correct values and data types."
        )
        raise



# ============================================================
# STEP 9: SAVE PRODUCT LISTING
# ============================================================

def save_product_listing(
    listing_data: dict,
    product_id: int
) -> Path:
    """Save a product listing without overwriting an existing file."""

    output_path = BASE_DIR / f"product_listing_{product_id}.json"

    try:
        # "x" creates a new file and refuses to overwrite an existing one.
        with open(output_path, "x", encoding="utf-8") as file:
            json.dump(
                listing_data,
                file,
                indent=4,
                ensure_ascii=False
            )

        return output_path

    except FileExistsError:
        print(
            "ERROR in save_product_listing(): File already exists\n"
            f"  Output path: {output_path}\n"
            "  Suggestion: Existing listing was preserved. "
            "Use a different product ID or review the existing file."
        )
        raise

    except OSError as e:
        print(
            "ERROR in save_product_listing(): OSError\n"
            f"  Output path: {output_path}\n"
            f"  Message: {e}\n"
            "  Suggestion: Check folder permissions and available disk space."
        )
        raise



# ============================================================
# STEP 10: GENERATE ONE PRODUCT LISTING
# ============================================================

def generate_product_listing(
    product,
    client,
    images_dir: Path
) -> Path:
    """Generate and save a listing for one product."""

    product_id = product["id"]
    product_name = product["productDisplayName"]

    print("\n" + "=" * 50)
    print("PROCESSING PRODUCT:", product_name)
    print("Product ID:", product_id)
    print("=" * 50)

    # Save product image
    image_path = images_dir / f"{product_id}.jpg"

    try:
        product["image"].save(image_path, format="JPEG")
        print("Image saved:", image_path)

    except OSError as e:
        print(
            "ERROR in generate_product_listing(): Image save failed\n"
            f"  Product ID: {product_id}\n"
            f"  Image path: {image_path}\n"
            f"  Message: {e}"
        )
        raise

    # Encode image
    encoded_image = encode_image_to_base64(image_path)

    print("Image encoded successfully")

    # Prepare product information
    additional_info = (
        f"Type: {product['articleType']}, "
        f"Colour: {product['baseColour']}, "
        f"Gender: {product['gender']}, "
        f"Usage: {product['usage']}, "
        f"Season: {product['season']}"
    )

    # The dataset does not provide product prices.
    # Therefore, we leave the price empty rather than invent one.
    prompt = create_product_listing_prompt(
        product_name=product_name,
        price=None,
        category=product["masterCategory"],
        additional_info=additional_info
    )

    # Send image and prompt to OpenAI
    generated_listing = call_openai_for_listing(
        client=client,
        prompt=prompt,
        encoded_image=encoded_image
    )

    # Parse and validate the generated response
    listing_data = parse_product_listing_response(generated_listing)

    # Save generated listing
    output_path = save_product_listing(
        listing_data=listing_data,
        product_id=product_id
    )

    print("\nPRODUCT LISTING GENERATED SUCCESSFULLY")
    print("Product:", product_name)
    print("Title:", listing_data["title"])
    print("Features:", len(listing_data["features"]))
    print("Saved to:", output_path)
    print("File exists:", output_path.exists())

    return output_path


# ============================================================
# STEP 11: SAVE ERROR LOG
# ============================================================

def save_error_log(failed_products: list) -> None:
    """Save information about products that failed to process."""

    try:
        with open(ERROR_LOG_PATH, "w", encoding="utf-8") as file:
            json.dump(
                failed_products,
                file,
                indent=4,
                ensure_ascii=False
            )

        print("\nError log saved to:", ERROR_LOG_PATH)

    except OSError as e:
        print(
            "ERROR in save_error_log(): OSError\n"
            f"  Location: {ERROR_LOG_PATH}\n"
            f"  Message: {e}\n"
            "  Suggestion: Check folder permissions."
        )
        raise


# ============================================================
# STEP 12: MAIN WORKFLOW
# ============================================================

def main(live_api: bool = False) -> None:
    """Run the product listing workflow."""

    print("\nPRODUCT LISTING GENERATOR")
    print("=" * 50)

    if live_api:
        print("LIVE API MODE ENABLED")
        client = create_openai_client()
    else:
        print("SAFE MODE: No OpenAI API calls will be made.")
        client = None

    products_df = load_products()
    images_dir = create_images_directory()

    successful_files = []
    skipped_products = []
    failed_products = []

    for _, product in products_df.head(MAX_PRODUCTS).iterrows():

        product_id = product["id"]
        output_path = BASE_DIR / f"product_listing_{product_id}.json"

        # Preserve existing output files and avoid unnecessary API calls
        if output_path.exists():
            print(
                f"\nSkipping product {product_id}: "
                "listing already exists."
            )
            skipped_products.append(product_id)
            continue

        if not live_api:
            print(
                f"\nSAFE MODE: Product {product_id} "
                "was not processed because live API mode is disabled."
            )
            skipped_products.append(product_id)
            continue

        try:
            result = generate_product_listing(
                product=product,
                client=client,
                images_dir=images_dir
            )

            successful_files.append(str(result))

        except Exception as e:
            print(
                "\nERROR in main(): Product processing failed\n"
                f"  Product: {product.get('productDisplayName', 'Unknown')}\n"
                f"  Product ID: {product_id}\n"
                f"  Error type: {type(e).__name__}\n"
                f"  Message: {e}\n"
                "  Suggestion: Review the error details before retrying."
            )

            failed_products.append({
                "product_id": int(product_id),
                "product_name": str(
                    product.get("productDisplayName", "Unknown")
                ),
                "error_type": type(e).__name__,
                "error_message": str(e)
            })

    # Save errors
    save_error_log(failed_products)

    # Final summary
    print("\n" + "=" * 50)
    print("PROCESSING SUMMARY")
    print("=" * 50)

    print("Successful listings:", len(successful_files))
    print("Skipped products:", len(skipped_products))
    print("Failed products:", len(failed_products))

    if successful_files:
        print("\nSuccessfully generated files:")
        for file_path in successful_files:
            print("-", file_path)

    print("\nError log location:", ERROR_LOG_PATH)
    print("\nPROCESSING COMPLETED")


# ============================================================
# STEP 13: SCRIPT ENTRY POINT
# ============================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Generate product listings from product images."
    )

    parser.add_argument(
        "--live-api",
        action="store_true",
        help="Enable live OpenAI API calls. This may incur costs."
    )

    args = parser.parse_args()

    main(live_api=args.live_api)
