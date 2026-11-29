#!/usr/bin/env python
# coding: utf-8

# In[ ]:




# In[9]:



#!pip install python-dotenv

import base64
import json
import logging
import os
import random
import time
from io import BytesIO
from pathlib import Path

import pandas as pd
from datasets import load_dataset
from dotenv import find_dotenv, load_dotenv
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    OpenAIError,
    RateLimitError,
)
from PIL import Image
from pydantic import BaseModel, ValidationError, validator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("product_generator.log"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)

load_dotenv()


class StandardizedAPIError(OpenAIError):
    """Represent an API failure in a consistent structure."""

    def __init__(self, error_details):
        self.error_details = error_details
        super().__init__(error_details["message"])


class OpenAIWrapper:
    """Wrapper with controlled retries, jitter, and standardized errors."""

    def __init__(self, api_key: str, max_retries: int = 3, timeout: int = 30):
        self.api_key = api_key
        self.max_retries = max_retries
        self.client = OpenAI(
            api_key=api_key,
            timeout=timeout,
            max_retries=0
        )

    def generate_description(self, prompt, model: str = "gpt-4o"):
        """Call the Responses API with controlled retry logic."""
        for attempt in range(1, self.max_retries + 1):
            logger.info(
                "Starting API request attempt %s/%s",
                attempt,
                self.max_retries,
            )

            try:
                response = self.client.responses.create(
                    model=model,
                    input=prompt
                )

                logger.info("API request succeeded on attempt %s", attempt)
                return response

            except (
                APIConnectionError,
                APITimeoutError,
                RateLimitError,
                InternalServerError,
            ) as error:
                logger.error(
                    "Retryable API error on attempt %s/%s: %s",
                    attempt,
                    self.max_retries,
                    type(error).__name__,
                )

                if attempt == self.max_retries:
                    logger.error("API request failed after all retries")
                    raise StandardizedAPIError(
                        self._create_error_details(
                            error=error,
                            retryable=True,
                            attempts=attempt,
                            suggestion=(
                                "The request failed after all retries. "
                                "Check the network, rate limits, or API status."
                            ),
                        )
                    )

                exponential_delay = 2 ** (attempt - 1)
                jitter = random.uniform(0, 1)
                wait_time = exponential_delay + jitter

                logger.error(
                    "Retrying API request in %.2f seconds",
                    wait_time,
                )

                print(
                    f"API error: {type(error).__name__}. "
                    f"Retrying in {wait_time:.2f} seconds "
                    f"(attempt {attempt}/{self.max_retries})..."
                )
                time.sleep(wait_time)

            except APIError as error:
                logger.error(
                    "Non-retryable API error on attempt %s: %s",
                    attempt,
                    type(error).__name__,
                )
                raise StandardizedAPIError(
                    self._create_error_details(
                        error=error,
                        retryable=False,
                        attempts=attempt,
                        suggestion=(
                            "Check the API key, request parameters, "
                            "model name, and account permissions."
                        ),
                    )
                )

    @staticmethod
    def _create_error_details(error, retryable, attempts, suggestion):
        """Create a consistent API error dictionary."""
        return {
            "type": type(error).__name__,
            "function": "OpenAIWrapper.generate_description()",
            "location": "OpenAI Responses API request",
            "message": str(error),
            "suggestion": suggestion,
            "retryable": retryable,
            "status_code": getattr(error, "status_code", "N/A"),
            "attempts": attempts,
        }


api_wrapper = OpenAIWrapper(
    api_key=os.getenv("OPENAI_API_KEY"),
    max_retries=3,
    timeout=30
)


# In[ ]:


env_path = find_dotenv(usecwd=True)
print(".env found:", bool(env_path))

if env_path:
    load_dotenv(env_path)

print("API key loaded:", bool(os.getenv("OPENAI_API_KEY")))


# ## Step 1: Setting Up OpenAI API Access
# 
# Install the OpenAI Python library and set up authentication using the API key provided by Ironhack.
# 
# Keep the API key out of notebook code and saved outputs.

# In[ ]:



# In[ ]:




# In[ ]:


# Load dataset from HuggingFace
print("Loading product dataset...")
try:
    # Try loading the dataset
    dataset = load_dataset("ashraq/fashion-product-images-small", split="train[:100]")  # First 100 samples
    print(f"✓ Loaded {len(dataset)} products")

    # Convert to pandas for easier manipulation
    products_df = pd.DataFrame(dataset)
    print(f"Dataset columns: {products_df.columns.tolist()}")

except Exception as e:
    print(f"⚠ Could not load HuggingFace dataset: {e}")
    print("Using local images instead...")

    # Alternative: Use local images
    # Create a products.json file with product information
    products_data = [
        {
            "id": 1,
            "name": "Wireless Headphones",
            "price": 79.99,
            "category": "Electronics",
            "image_path": "images/product1.jpg"
        },
        # Add more products...
    ]

    products_df = pd.DataFrame(products_data)

# Create images directory
images_dir = Path("product_images")
images_dir.mkdir(exist_ok=True)

print(f"\n✓ Dataset prepared!")
print(f"  Total products: {len(products_df)}")


# ### Step 2 Check — Verify Product Details and Image
# 
# The dataset loaded 100 products. To check that the data is usable, I select the first product, print its name and category, and display its image.

# In[ ]:


first_product = dataset[0]

print(first_product["productDisplayName"])
print(first_product["masterCategory"])
# display(first_product["image"])


# ## Step 3: Encoding the Product Image
# Convert the first product image into Base64, a text representation of the image that we can send to the API later. The image is already loaded from the dataset, so I read its bytes from memory.

# In[ ]:


def encode_image_to_base64(image):
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="JPEG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")

sample_image = products_df.iloc[0]["image"]
encoded_image = encode_image_to_base64(sample_image)

print(f"Encoded image length: {len(encoded_image)} characters")
print(f"Encoded prefix: {encoded_image[:40]}...")

print(products_df.columns.tolist())


# ## Step 4: Creating the Product Listing Prompt
# 
# Create a reusable prompt that gives the model product details and asks it to write a title, description, key features, and SEO keywords in JSON format.
# In[ ]:


def create_product_listing_prompt(product_name, price, category, additional_info=None):
    """
    Create a prompt for generating product listings.

    Parameters:
    - product_name: Name of the product
    - price: Price of the product
    - category: Product category
    - additional_info: Optional additional information

    Returns:
    - Formatted prompt string
    """
    prompt = f"""You are an expert e-commerce copywriter. Analyze the product image and create a compelling product listing.

Product Information:
- Name: {product_name}
- Price: ${price:.2f}
- Category: {category}
{f'- Additional Info: {additional_info}' if additional_info else ''}

Please create a professional product listing that includes:

1. **Product Title** (catchy, SEO-friendly, 60 characters max)
2. **Product Description** (detailed, 150-200 words)
   - Highlight key features and benefits
   - Use persuasive language
   - Include relevant details visible in the image
3. **Key Features** (bullet points, 5-7 items)
4. **SEO Keywords** (comma-separated, 10-15 relevant keywords)

Format your response as JSON with the following structure:
{{
    "title": "Product title here",
    "description": "Full description here",
    "features": ["Feature 1", "Feature 2", ...],
    "keywords": "keyword1, keyword2, ..."
}}

Be specific about what you see in the image. Mention colors, materials, design elements, and any distinctive features."""

    return prompt

# Test prompt creation
test_prompt = create_product_listing_prompt(
    product_name="Wireless Bluetooth Headphones",
    price=79.99,
    category="Electronics",
    additional_info="Noise cancelling, 30-hour battery"
)

print("\n" + "="*50)
print("PROMPT TEMPLATE")
print("="*50)
print(test_prompt[:500] + "...")  # Show first 500 characters


# ## Step 5: Calling the OpenAI API with a Product Image
# 
# Create a listing prompt using the shirt’s name and category from the dataset. Send the prompt and the Base64-encoded shirt photo together in one API request. Read the response and parse it as JSON to access the title, description, key features, and SEO keywords.

# Step 1 Prepare request. make sure variables already exist

# In[ ]:


image_data_url = f"data:image/jpeg;base64,{encoded_image}"

product_prompt = """
Analyze this product image and create a product listing.

Return only valid JSON with these fields:
{
  "title": "...",
  "description": "...",
  "category": "...",
  "features": ["...", "..."],
  "keywords": "keyword1, keyword2"
}
"""

request_input = [
    {
        "role": "user",
        "content": [
            {
                "type": "input_text",
                "text": product_prompt
            },
            {
                "type": "input_image",
                "image_url": image_data_url
            }
        ]
    }
]

print("Image data URL created:", image_data_url[:30] + "...")
print("Prompt created:", bool(product_prompt))
print("Request prepared:", bool(request_input))


# ### Step 5.2: Send the API Request
# 
# Send the prepared prompt and product image to the model, then print the response.

# In[ ]:


listing_response = api_wrapper.generate_description(request_input)



# In[ ]:


print(listing_response.output_text) # 5.2 handle the response


# ### Step 5.4: Parse and Verify the Response
# 
# Convert the model’s reply from JSON text into a Python dictionary. Print the title and features to check that I can access individual fields.

# In[ ]:


import json

raw_text = listing_response.output_text.strip()
clean_text = raw_text.removeprefix("```json").removesuffix("```").strip()

listing = json.loads(clean_text)

print("Title:", listing["title"])
print("Features:", listing["features"])


# In[ ]:F


print(repr(listing_response.output_text))


# ## Step 6: Processing Multiple Products
# 
# Select three products from the dataset. Generate a listing for each product and save the results.

# In[ ]:


selected_products = dataset.select([0, 1, 2])

for product in selected_products:
    print(product["productDisplayName"])


# 6.2 Generate a listing for each product
# 
# For each selected product, encode its photo, send it with the listing prompt, and parse the API reply as JSON. Collect the three listings in a Python list.

# In[ ]:


listings = []

for product in selected_products:
    print("Generating listing for:", product["productDisplayName"])

    encoded_product_image = encode_image_to_base64(product["image"])
    image_data_url = f"data:image/jpeg;base64,{encoded_product_image}"
    request_input = [
        {
            "role": "user",
            "content": [
                {"type": "input_text", "text": product_prompt},
                {"type": "input_image", "image_url": image_data_url}
            ]
        }
    ]

    response = api_wrapper.generate_description(request_input)

    raw_text = response.output_text.strip()
    clean_text = raw_text.removeprefix("```json").removesuffix("```").strip()
    listing = json.loads(clean_text)

    listings.append(listing)
    print("Generated title:", listing["title"])

print("Total listings generated:", len(listings))


# Step 6.3: Save the Generated Listings
# 
# Save all three listings to `product_listings.json`. Reopen the file and check that it contains three listings.

# In[ ]:


output_path = Path("product_listings.json")

with output_path.open("w", encoding="utf-8") as file:
    json.dump(listings, file, indent=2, ensure_ascii=False)

with output_path.open("r", encoding="utf-8") as file:
    saved_listings = json.load(file)

print("File saved to:", output_path.resolve())
print("Listings in the saved file:", len(saved_listings))


# Handle Errors for Individual Products
# 
# If a product fails during image processing, the API call, or JSON parsing, print its name and the error. Continue processing the remaining products.

# In[ ]:


# In[ ]:


try:
    # code that might fail
    ...
except (OpenAIError, OSError, json.JSONDecodeError, KeyError) as error:
    print(f"Skipped {product['productDisplayName']}: {error}")


# ###Additional lab requirements
# 1. validates incoming JSON data using Pydantic,
# 2. ensures data quality, and 
# 3. processes client requests reliably.

# ##Step 1.1: Set up Pydantic
# 
# install Pydantic

# In[1]:



# ##Step 1.2: Create validation
# 
# The code sets rules for product data and tests them.
# - It defines a product with a name, price, and quantity. If quantity is missing, it uses 1. Price and quantity must both be positive.
# - It gives Pydantic two examples. Pydantic accepts the $10.99 product and rejects the −$10.99 product.
# - The try and except part catches the rejection and prints the reason, so you can see that the rule worked.
# 
# 

# In[2]:


"""
API with JSON Validation using Pydantic - Complete Solution
Validate JSON input using Pydantic before processing
"""


print("="*50)
print("PYDANTIC BASICS")
print("="*50)

class SimpleProduct(BaseModel):
    """A simple product model for validation."""
    name: str
    price: float
    quantity: int = 1  # Default value

    @validator('price')
    def price_must_be_positive(cls, v):
        """Validate that price is positive."""
        if v <= 0:
            raise ValueError('Price must be positive')
        return v

    @validator('quantity')
    def quantity_must_be_positive(cls, v):
        """Validate that quantity is positive."""
        if v <= 0:
            raise ValueError('Quantity must be positive')
        return v

# Test validation
print("\n1. Valid data:")
try:
    product1 = SimpleProduct(name="Widget", price=10.99, quantity=5)
    print(f"  ✓ Valid: {product1.name} - ${product1.price}")
except Exception as e:
    print(f"  ✗ Error: {e}")

print("\n2. Invalid data (negative price):")
try:
    product2 = SimpleProduct(name="Widget", price=-10.99)
except Exception as e:
    print(f"  ✗ Validation error (expected): {e}")

print("\n✓ Pydantic basics working!")


# ##Step 2: define structure of product data
# 
# - Define the product details a client can send. Require a name and category.
# - Allow the price to be omitted, and require a positive price when one is supplied.
# -Test both valid and invalid inputs.

# In[4]:



class ProductRequest(BaseModel):
    name: str
    category: str
    price: float | None = None

    @validator("name", "category")
    def must_have_text(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @validator("price")
    def price_must_be_positive(cls, value):
        if value is not None and value <= 0:
            raise ValueError("Price must be positive")
        return value


product = ProductRequest(name="Navy Blue Shirt", category="Apparel")
print("Accepted:", product)

try:
    ProductRequest(name="Navy Blue Shirt")
except ValidationError as error:
    print("Missing category:", error.errors()[0]["msg"])

try:
    ProductRequest(name="Navy Blue Shirt", category="Apparel", price=-10)
except ValidationError as error:
    print("Invalid price:", error.errors()[0]["msg"])


# ## Step 3: Validating JSON Input
# 
# Create two sample JSON files. Read each file and validate its product data
# with `ProductRequest`. Return the validated product or print why it was rejected.

# In[5]:


import json
from pathlib import Path

valid_path = Path("valid_product.json")
invalid_path = Path("invalid_product.json")

valid_data = {"name": "Navy Blue Shirt", "category": "Apparel", "price": 29.99}
invalid_data = {"name": "Navy Blue Shirt", "category": "Apparel", "price": -10}

valid_path.write_text(json.dumps(valid_data, indent=2), encoding="utf-8")
invalid_path.write_text(json.dumps(invalid_data, indent=2), encoding="utf-8")


# In[6]:
'''Helper functions'''
# Helper function 1: Load JSON file
def load_json_file(file_path):
    """Load data from a JSON file with clear error messages."""
    logger.info("Loading product data from %s", file_path)

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        logger.info("Successfully loaded product data from %s", file_path)
        return data

    except FileNotFoundError as error:
        logger.error("File not found: %s", file_path)
        print(
            "ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: File '{file_path}' was not found\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that the file path and filename are correct"
        )
        raise

    except json.JSONDecodeError as error:
        logger.error(
            "Invalid JSON in %s at line %s, column %s",
            file_path,
            error.lineno,
            error.colno,
        )
        print(
            "ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: File '{file_path}', line {error.lineno}, column {error.colno}\n"
            f"  Message: {error.msg}\n"
            f"  Suggestion: Check the JSON syntax near line {error.lineno}"
        )
        raise

    except PermissionError as error:
        logger.error("Permission denied while reading %s", file_path)
        print(
            "ERROR in load_json_file(): PermissionError\n"
            f"  Location: File '{file_path}'\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that you have permission to read this file"
        )
        raise

    except OSError as error:
        logger.error("Could not read %s: %s", file_path, error)
        print(
            "ERROR in load_json_file(): OSError\n"
            f"  Location: File '{file_path}'\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that the file is accessible and readable"
        )
        raise
    
# Helper function 2: Validate product data
def validate_product_data(data):
    """Validate product data using Pydantic with clear error messages."""
    try:
        product = ProductRequest(**data)
        logger.info("Product validation succeeded: %s", product.name)
        return product

    except ValidationError as error:
        logger.error(
            "Product validation failed for %s",
            data.get("name", "unknown"),
        )
        print(
            "ERROR in validate_product_data(): ValidationError\n"
            f"  Product: {data.get('name', 'unknown')}\n"
            "  Invalid fields:\n"
        )

        for field_error in error.errors():
            field = ".".join(str(location) for location in field_error["loc"])
            message = field_error["msg"]
            logger.error("Invalid product field %s: %s", field, message)
            print(f"    - {field}: {message}")

        print("  Suggestion: Correct the invalid fields and try again")
        return None

# Helper function 3: Create product prompt
def create_product_prompt(product):
    """Create a prompt from validated product data."""
    product_details = json.dumps(product.model_dump(exclude_none=True))

    return f"""Write a product listing using these product details:
{product_details}

Use only the supplied details for factual claims.
Return a JSON object with title, description, category, features, and keywords.
Use a list of strings for features and a comma-separated string for keywords.
"""
# Helper function 4: Call OpenAI API
def call_openai_api(prompt):
    """Call OpenAI through the retry wrapper."""
    try:
        return api_wrapper.generate_description(prompt)

    except StandardizedAPIError as error:
        print(
            "ERROR in call_openai_api(): StandardizedAPIError\n"
            f"  Details: {json.dumps(error.error_details, indent=2)}"
        )
        raise

# Helper function 5: Parse API response
def parse_api_response(response):
    """Parse and validate the API response with clear error messages."""
    logger.info("Parsing API response")

    try:
        raw_text = response.output_text.strip()

        if not raw_text:
            logger.error("API response was empty")
            raise ValueError("The API response is empty")

        clean_text = (
            raw_text.removeprefix("```json")
            .removesuffix("```")
            .strip()
        )

        listing_data = json.loads(clean_text)
        listing = ProductListing.model_validate(listing_data)
        logger.info("API response parsed and validated successfully")
        return listing

    except json.JSONDecodeError as error:
        logger.error(
            "API response contained invalid JSON at line %s, column %s",
            error.lineno,
            error.colno,
        )
        print(
            "ERROR in parse_api_response(): JSONDecodeError\n"
            f"  Location: API response, line {error.lineno}, column {error.colno}\n"
            f"  Message: {error.msg}\n"
            "  Suggestion: Check that the model returned valid JSON"
        )
        raise

    except ValidationError as error:
        logger.error("Generated listing failed validation: %s", error)
        print(
            "ERROR in parse_api_response(): ValidationError\n"
            "  Location: Generated product listing\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that the response contains all required listing fields"
        )
        raise

    except (AttributeError, TypeError, ValueError) as error:
        logger.error("API response processing failed: %s", error)
        print(
            "ERROR in parse_api_response(): ResponseProcessingError\n"
            "  Location: API response content\n"
            f"  Error type: {type(error).__name__}\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that the API returned non-empty text"
        )
        raise

# Helper function 6: Format output
def format_output(success, listing=None, error=None):
    return {
        "success": success,
        "listing": listing.model_dump() if listing is not None else None,
        "error": error
    }

# ==========================================
'''Main Functions'''
# ==========================================
# Main function 1:
def generate_description(product):
    """Generate a validated listing for one product."""
    prompt = create_product_prompt(product) # Helper 3
    response = call_openai_api(prompt)      # Helper 4
    return parse_api_response(response)     # Helper 5
# Main function 2: 
def process_products(products):
    """Generate listings for multiple products."""
    batch_listings = []
    generation_errors = []

    logger.info("Starting product processing")

    for product in products:
        logger.info("Processing product: %s", product.name)
        try:
            listing = generate_description(product)  # Main Function 1 (Helpers 3, 4, 5)
            batch_listings.append(listing)
            logger.info(
                "Successfully generated listing for: %s",
                product.name,
            )
            print(f"{product.name} → {listing.title}")

        except (OpenAIError, ValueError, AttributeError, TypeError) as error:
            logger.error(
                "Failed to generate listing for %s: %s",
                product.name,
                error,
            )
            generation_errors.append({
                "product": product.name,
                "reason": str(error)
            })
            print(f"Could not generate a listing for {product.name}: {error}")

    logger.info(
        "Product processing completed: %s successful, %s failed",
        len(batch_listings),
        len(generation_errors),
    )

    return batch_listings, generation_errors

# Main Function 3:
def save_results(results, output_path):
    """Save results to a JSON file with clear error messages."""
    logger.info("Saving results to %s", output_path)

    try:
        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(results, file, indent=2, ensure_ascii=False)

        logger.info("Successfully saved results to %s", output_path)

    except FileNotFoundError as error:
        logger.error("Output directory was not found for %s", output_path)
        print(
            "ERROR in save_results(): FileNotFoundError\n"
            f"  Location: Output file '{output_path}'\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that the output directory exists"
        )
        raise

    except PermissionError as error:
        logger.error("Permission denied while writing %s", output_path)
        print(
            "ERROR in save_results(): PermissionError\n"
            f"  Location: Output file '{output_path}'\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that you have permission to write to this location"
        )
        raise

    except (TypeError, ValueError) as error:
        logger.error("Could not serialize results for %s: %s", output_path, error)
        print(
            "ERROR in save_results(): SerializationError\n"
            f"  Location: Output file '{output_path}'\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that all results can be converted to JSON"
        )
        raise

    except OSError as error:
        logger.error("Could not write %s: %s", output_path, error)
        print(
            "ERROR in save_results(): OSError\n"
            f"  Location: Output file '{output_path}'\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that the output path is accessible"
        )
        raise


def load_and_validate_product(file_path):
    """Load and validate one product with clear error handling."""
    try:
        product_data = load_json_file(file_path)
        product = validate_product_data(product_data)

        if product is None:
            print(
                "INFO in load_and_validate_product(): ProductSkipped\n"
                f"  Location: Product file '{file_path}'\n"
                "  Reason: Product validation failed\n"
                "  Suggestion: Correct the product data before processing it"
            )

        return product

    except json.JSONDecodeError as error:
        print(
            "ERROR in load_and_validate_product(): JSONDecodeError\n"
            f"  Location: Product file '{file_path}'\n"
            f"  Message: {error.msg}\n"
            "  Suggestion: Correct the JSON syntax and try again"
        )
        return None

    except OSError as error:
        print(
            "ERROR in load_and_validate_product(): FileError\n"
            f"  Location: Product file '{file_path}'\n"
            f"  Error type: {type(error).__name__}\n"
            f"  Message: {error}\n"
            "  Suggestion: Check that the file exists and is readable"
        )
        return None


valid_product = load_and_validate_product(valid_path)
print("Accepted:", valid_product)

invalid_product = load_and_validate_product(invalid_path)


# ## Step 4: Integrating Validation with the ChatGPT API
# 
# ### Step 4.1: Check Requests Before Calling the API
# 
# Use the results from Step 3 to decide which product requests can proceed
# to the API. Skip requests that failed validation.

# In[7]:


for product in [valid_product, invalid_product]:
    if product is None:
        print("Skipped: product data failed validation")
        continue

    print("Ready to send:", product.name)


# In[ ]:


### Step 4.2: Send Validated Product Details to ChatGPT

#Skip requests that failed validation. Send the validated product details
#to ChatGPT and print the generated listing.


# In[10]:


for product in [valid_product, invalid_product]:
    if product is None:
        print("Skipped: product data failed validation")
        continue

    prompt = create_product_prompt(product)

    listing_response = call_openai_api(prompt)

    print(listing_response.output_text)


# ### Step 4.3: Validate the Generated Listing
# 
# Remove the Markdown wrapper from the saved API reply and read the JSON.
# Use Pydantic to check that the listing has all five required fields
# and that each field has the expected type.

# In[11]:


class ProductListing(BaseModel):
    title: str
    description: str
    category: str
    features: list[str]
    keywords: str

try:
    validated_listing = parse_api_response(listing_response)
    
    print("Listing passed validation")
    print("Title:", validated_listing.title)
    print("Features:", validated_listing.features)

except json.JSONDecodeError as error:
    print("The reply could not be read as JSON:", error.msg)

except ValidationError as error:
    print("The listing did not match the expected fields or types:")
    print(error)


# ## Step 5: Handling Multiple Requests
# 
# ### Step 5.1: Create and Load a Batch File
# 
# Save three product requests in one JSON file. Place a request with a negative
# price between two valid requests so I can test whether the batch continues
# after a validation error.

# In[15]:


batch_path = Path("product_requests.json")

batch_data = [
    valid_data,
    invalid_data,
    {"name": "Silver Watch", "category": "Accessories"},
]

batch_path.write_text(json.dumps(batch_data, indent=2), encoding="utf-8")

batch_requests = json.loads(batch_path.read_text(encoding="utf-8"))

print("Requests loaded:", len(batch_requests))


# ### Step 5.2: Validate Each Request in the Batch
# 
# This step checks each request against the `ProductRequest` rules. Collects the valid products and record why any request failed. Verifies that the loop continues after an invalid request.

# In[16]:


valid_products = []
validation_errors = []

for request_number, request_data in enumerate(batch_requests, start=1):
    try:
        product = ProductRequest.model_validate(request_data)
        valid_products.append(product)
        print(f"Request {request_number} accepted: {product.name}")

    except ValidationError as error:
        reason = error.errors()[0]["msg"]
        validation_errors.append({"request_number": request_number, "reason": reason})
        print(f"Request {request_number} rejected: {reason}")

print("Valid requests:", len(valid_products))
print("Rejected requests:", len(validation_errors))


# ### Step 5.3: Generate Listings for Valid Products
# 
# This step sends each validated product to ChatGPT. It checks the returned listing with Pydantic. It collects successful listings and records any errors so the batch can continue.

# In[17]:



batch_listings, generation_errors = process_products(valid_products)
save_results(
    [listing.model_dump() for listing in batch_listings],
    "validated_product_listings.json"
)
# ### Step 5.4: Summarize the Batch Results
# 
# This step counts
# - how many requests were loaded, 
# - how many produced a validated listing,
# - how many were rejected before the API call, and how many failed during generation. Included is also the reason for each failure.

# In[18]:


batch_summary = {
    "total_requests": len(batch_requests),
    "listings_generated": len(batch_listings),
    "rejected_before_api": len(validation_errors),
    "generation_failures": len(generation_errors),
    "validation_errors": validation_errors,
    "generation_errors": generation_errors,
}

print(json.dumps(batch_summary, indent=2))


# ## Step 6: Creating a Client Request Handler
# 
# ### Step 6.1: Define the Handler
# 
# This step creates a function that
# - accepts one product request, 
# - validates it before calling ChatGPT, and checks the generated listing. 
# - Return the same three fields every time: `success`, `listing`, and `error`.

# In[22]:


def handle_client_request(payload: dict):
    try:
        product = ProductRequest.model_validate(payload)
    except ValidationError as error:
        return format_output(False, error=error.errors()[0]["msg"])

    try:
        listing = generate_description(product)  # Main Function 1 (Helpers 3, 4, 5)
    except StandardizedAPIError as error:
        return format_output(False, error=error.error_details)

    except (ValueError, AttributeError, TypeError) as error:
        return format_output(
            False,
            error={
                "type": type(error).__name__,
                "function": "handle_client_request()",
                "location": "Generated listing processing",
                "message": str(error),
                "suggestion": "Check the generated listing format",
                "retryable": False,
            }
        )
    return format_output(True, listing=listing)


# ### Step 6.2: Test the Handler
# 
# This step sends one invalid product request and one valid product request to the
# handler. Check that both responses contain `success`, `listing`, and `error`.

# In[23]:


invalid_result = handle_client_request(invalid_data)
print("Invalid request:")
print(json.dumps(invalid_result, indent=2))

valid_result = handle_client_request(valid_data)
print("\nValid request:")
print(json.dumps(valid_result, indent=2))



# %%
