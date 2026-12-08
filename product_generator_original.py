"""Day 7 baseline adapted from the Day 4 product listing notebook.

The three original generation functions are preserved unchanged.
The notebook-only dataset preparation is replaced by a single local
product test using the original first product and its saved image.
"""
import base64
import json
import os
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def encode_image_to_base64(image_path):
    """Encode an image file to base64 string."""
    with open(image_path, "rb") as img_file:
        encoded = base64.b64encode(img_file.read()).decode("utf-8")
    return encoded

def create_product_listing_prompt(product_name, category, additional_info=None):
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

def generate_product_listing(image_path, product_name, category, additional_info=None):

    encoded_image = encode_image_to_base64(image_path)

    prompt = create_product_listing_prompt(
        product_name,
        category,
        additional_info
    )

    response = client.responses.create(
        model="gpt-4o",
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
                        "image_url": f"data:image/jpeg;base64,{encoded_image}"
                    }
                ]
            }
        ],
        text={"format": {"type": "json_object"}}
    )

    return json.loads(response.output_text)

# Step 1: baseline run using the original first product.
if __name__ == "__main__":
    listing = generate_product_listing(
        image_path="product_images/15970.jpg",
        product_name="Turtle Check Men Navy Blue Shirt",
        category="Apparel",
        additional_info="Navy Blue, Casual, Men"
    )

    print(json.dumps(listing, indent=4, ensure_ascii=False))

    Path("baseline").mkdir(exist_ok=True)
    with open("baseline/day7_sample_listing.json", "w", encoding="utf-8") as file:
        json.dump(listing, file, indent=4, ensure_ascii=False)

    print("Day 7 baseline listing saved successfully!")
