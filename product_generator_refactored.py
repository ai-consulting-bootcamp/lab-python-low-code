"""Day 7 baseline adapted from the Day 4 product listing notebook.

The three original generation functions are preserved unchanged.
The notebook-only dataset preparation is replaced by a single local
product test using the original first product and its saved image.
"""
import base64
import json
import os
from pathlib import Path

import openai
from openai import OpenAI
from dotenv import load_dotenv
from pydantic import ValidationError

from product_helpers import (
    load_json_file,
    save_json_file,
    parse_api_response,
    validate_product_data,
    validate_listing,
    MAX_TITLE_LENGTH,
    MIN_DESCRIPTION_WORDS,
    MAX_DESCRIPTION_WORDS,
    MIN_FEATURES,
    MAX_FEATURES,
    MIN_KEYWORDS,
    MAX_KEYWORDS
)


# ==========================================
# Step 4 — Modularize Your Functions
# ==========================================

MODEL = "gpt-4o"



# 5.12 — API client initialization

def create_api_client():
    """Initialize the OpenAI API client safely."""

    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key or not api_key.strip():

        print(
            "ERROR in create_api_client(): ValueError\n"
            "  Location: OpenAI client initialization\n"
            "  Message: OPENAI_API_KEY is missing.\n"
            "  Suggestion: Check your .env file "
            "and API configuration."
        )

        raise ValueError("Missing OpenAI API key.")

    return OpenAI(api_key=api_key)



# ==========================================
# Step 5.8 — Image File Error Handling
# ==========================================

def encode_image_to_base64(image_path):
    """Encode a product image with contextual error handling."""

    try:
        with open(image_path, "rb") as img_file:

            image_data = img_file.read()

            if not image_data:
                raise ValueError("The image file is empty.")

            encoded = base64.b64encode(
                image_data
            ).decode("utf-8")

        return encoded

    except FileNotFoundError as e:

        print(
            f"ERROR in encode_image_to_base64(): FileNotFoundError\n"
            f"  Location: {image_path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check that the product image "
            f"exists and the image path is correct."
        )

        raise

    except PermissionError as e:

        print(
            f"ERROR in encode_image_to_base64(): PermissionError\n"
            f"  Location: {image_path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check file access permissions "
            f"and ensure the path points to an image file."
        )

        raise

    except OSError as e:

        print(
            f"ERROR in encode_image_to_base64(): {type(e).__name__}\n"
            f"  Location: {image_path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check that the image file "
            f"is accessible and readable."
        )

        raise

    except ValueError as e:

        print(
            f"ERROR in encode_image_to_base64(): ValueError\n"
            f"  Location: {image_path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Replace the empty or invalid "
            f"image file with a valid product image."
        )

        raise


def create_product_listing_prompt(product_name, category, additional_info=None):
    """
    Create a prompt for generating product listings.
    
    Parameters:
    - product_name: Name of the product
    - category: Product category
    - additional_info: Optional additional information
    
    Returns:
    - Formatted prompt string
    """
    prompt = f"""You are an expert e-commerce copywriter. Analyze the product image and create a compelling product listing.
 
Product Information:
- Name: {product_name}
- Category: {category}
{f'- Additional Info: {additional_info}' if additional_info else ''}
 
Please create a professional product listing that includes:
 
1. **Product Title** (catchy, SEO-friendly, {MAX_TITLE_LENGTH} characters max)
2. **Product Description**
   - Write between {MIN_DESCRIPTION_WORDS} and {MAX_DESCRIPTION_WORDS} words.
   - Aim for approximately {(MIN_DESCRIPTION_WORDS + MAX_DESCRIPTION_WORDS) // 2} words.
   - The word count applies only to the description field.
   - Highlight key features and benefits.
   - Use persuasive and natural language.
   - Include relevant details visible in the image.
   - Discuss design, styling and practical use.
   - Do not invent unsupported product information.
   - Check the description length before returning the final JSON.
   - Expand or revise the description if it falls outside the required range.
3. **Key Features** (bullet points, {MIN_FEATURES}-{MAX_FEATURES} items)
4. **SEO Keywords** (comma-separated, {MIN_KEYWORDS}-{MAX_KEYWORDS} relevant keywords)
 
Format your response as JSON with the following structure:
{{
    "title": "Product title here",
    "description": "Full description here",
    "features": ["Feature 1", "Feature 2", ...],
    "keywords": "keyword1, keyword2, ..."
}}
 
Be specific about what you see in the image. Mention colors, materials, design elements, and any distinctive features."""
    
    return prompt



# ==========================================
# 4.1 / 5.11 — API Communication and Error Handling
# ==========================================

def call_openai_api(api_client, prompt, encoded_image):
    """Send a request to OpenAI with contextual error handling."""

    try:

        response = api_client.responses.create(
            model=MODEL,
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
            ],
            text={"format": {"type": "json_object"}}
        )

        return response

    except openai.APIError as e:

        # Identify the specific API failure

        if isinstance(e, openai.AuthenticationError):

            message = "API authentication failed."
            suggestion = (
                "Check whether your OPENAI_API_KEY "
                "is correct and active."
            )

        elif isinstance(e, openai.RateLimitError):

            message = "API rate limit or quota exceeded."
            suggestion = (
                "Check API usage, billing and available "
                "credits. Retry later if rate limited."
            )

        elif isinstance(e, openai.APITimeoutError):

            message = "The API request timed out."
            suggestion = (
                "Check network stability and retry later."
            )

        elif isinstance(e, openai.APIConnectionError):

            message = "Could not connect to the OpenAI API."
            suggestion = (
                "Check your internet connection, "
                "network settings and firewall."
            )

        elif isinstance(e, openai.BadRequestError):

            message = "The API rejected the request."
            suggestion = (
                "Review the model, prompt, image "
                "and request parameters."
            )

        elif isinstance(e, openai.InternalServerError):

            message = "OpenAI encountered a server error."
            suggestion = (
                "Retry later and check OpenAI service status."
            )

        else:

            message = "An unexpected API error occurred."
            suggestion = (
                "Review the API configuration "
                "and investigate the failure."
            )

        # Display contextual error information

        print(
            f"ERROR in call_openai_api(): "
            f"{type(e).__name__}\n"
            f"  Location: OpenAI API request, model={MODEL}\n"
            f"  Message: {message}\n"
            f"  Suggestion: {suggestion}"
        )

        # Preserve the original exception

        raise



# 4.2 — Product listing orchestration



# ==========================================
# Step 6.8 — Validation-Based Retry
# ==========================================

def generate_product_listing(
    image_path,
    product_name,
    category,
    additional_info=None,
    *,
    api_client,
    retry_on_length_error=False
):
    """Generate and validate a product listing."""

    # Step 1 — Validate product input

    product = validate_product_data({
        "image_path": image_path,
        "product_name": product_name,
        "category": category,
        "additional_info": additional_info
    })

    # Step 2 — Encode product image

    encoded_image = encode_image_to_base64(
        product.image_path
    )

    # Step 3 — Create the original prompt

    prompt = create_product_listing_prompt(
        product.product_name,
        product.category,
        product.additional_info
    )

    # Step 4 — Define the maximum attempts

    max_attempts = 2 if retry_on_length_error else 1

    # Step 5 — Generate and validate

    for attempt in range(1, max_attempts + 1):

        print(
            f"Generation attempt {attempt}/{max_attempts}"
        )

        response = call_openai_api(
            api_client,
            prompt,
            encoded_image
        )

        listing = parse_api_response(
            response.output_text
        )

        try:

            validated_listing = validate_listing(listing)

            return validated_listing.model_dump()

        except ValidationError as e:

            # Check whether description length is
            # the only validation problem

            errors = e.errors()

            description = (
                listing.get("description")
                if isinstance(listing, dict)
                else None
            )

            length_error = (
                len(errors) == 1
                and errors[0]["loc"] == ("description",)
                and isinstance(description, str)
                and not MIN_DESCRIPTION_WORDS
                <= len(description.split())
                <= MAX_DESCRIPTION_WORDS
            )

            # Stop if retry is not appropriate

            if attempt >= max_attempts or not length_error:
                raise

            # Calculate corrective feedback

            word_count = len(description.split())

            target_words = (
                MIN_DESCRIPTION_WORDS
                + MAX_DESCRIPTION_WORDS
            ) // 2

            print(
                f"Description contains {word_count} words. "
                f"Requesting one correction."
            )

            # Add the failed output and feedback
            # to the next prompt

            prompt += f"""

CORRECTION REQUIRED:

Previous listing:
{json.dumps(listing, ensure_ascii=False)}

The previous description contained {word_count} words.

Revise the description to contain between
{MIN_DESCRIPTION_WORDS} and
{MAX_DESCRIPTION_WORDS} words.

Aim for {target_words} words.

Preserve factual accuracy and the other valid fields.
Do not invent unsupported product information.

Return the complete corrected JSON object.
Do not include explanations outside the JSON.
"""






# ==========================================
# 4.3 — Main application execution
# ==========================================

INPUT_FILE = "products.json"
OUTPUT_FILE = "output/refactored_listing.json"


def main():
    """Coordinate the application execution."""

    # Load product information

    products = load_json_file(INPUT_FILE)

    # Validate the product collection

    if not isinstance(products, list) or not products:

        print(
            "ERROR in main(): ValueError\n"
            f"  Location: {INPUT_FILE}\n"
            "  Message: Expected a non-empty product list.\n"
            "  Suggestion: Provide at least one product "
            "inside a JSON array."
        )

        raise ValueError("Invalid product collection.")

    # Select the first product for comparison

    product = validate_product_data(products[0])

    # Initialize the API client

    api_client = create_api_client()

    # Generate the product listing

    listing = generate_product_listing(
        **product.model_dump(),
        api_client=api_client,
        retry_on_length_error=True
    )

    # Display the result

    print(json.dumps(
        listing,
        indent=4,
        ensure_ascii=False
    ))

    # Save the validated listing

    save_json_file(listing, OUTPUT_FILE)

    print("Refactored listing saved successfully!")



# ==========================================
# Step 5.12 — Central Application Error Handling
# ==========================================

def run_cli():
    """Run the application and handle expected failures."""

    try:

        main()

        return 0

    except (
        OSError,
        ValueError,
        TypeError,
        openai.OpenAIError
    ) as e:

        print(
            "\n=== APPLICATION FAILED ===\n"
            f"Error type: {type(e).__name__}\n"
            "Product generation was stopped.\n"
            "Review the error information and "
            "check the application configuration."
        )

        return 1


if __name__ == "__main__":
    raise SystemExit(run_cli())

