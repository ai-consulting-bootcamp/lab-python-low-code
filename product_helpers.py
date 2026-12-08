"""
Product Generator — Helper Functions

Author: Ha Son Phuong
Ironhack Day 7 — Python for Low Code
"""

import json
from pathlib import Path
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    ValidationError
)

# ==========================================
# Step 3: Create Helper Functions
# ==========================================



# 3.1 / 5.2 — Load JSON files with error handling

def load_json_file(file_path):
    """Load and parse a JSON file with contextual errors."""

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)

    except FileNotFoundError as e:

        print(
            f"ERROR in load_json_file(): FileNotFoundError\n"
            f"  Location: {Path(file_path).resolve()}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check that the file exists "
            f"and the file path is correct."
        )

        raise

    except json.JSONDecodeError as e:

        print(
            f"ERROR in load_json_file(): JSONDecodeError\n"
            f"  Location: {file_path}, "
            f"line {e.lineno}, column {e.colno}\n"
            f"  Message: {e.msg}\n"
            f"  Suggestion: Check the JSON syntax "
            f"at the indicated location."
        )

        raise

    except PermissionError as e:

        print(
            f"ERROR in load_json_file(): PermissionError\n"
            f"  Location: {file_path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check file access permissions."
        )

        raise

    except OSError as e:

        print(
            f"ERROR in load_json_file(): {type(e).__name__}\n"
            f"  Location: {file_path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check the file path "
            f"and storage accessibility."
        )

        raise




# 3.2 / 5.7 — Save JSON files with error handling

def save_json_file(data, file_path):
    """Save Python data to JSON with contextual errors."""

    path = Path(file_path)

    try:
        # Convert data to JSON before writing

        json_text = json.dumps(
            data,
            indent=4,
            ensure_ascii=False
        )

        # Create the output directory

        path.parent.mkdir(parents=True, exist_ok=True)

        # Write JSON to the file

        with open(path, "w", encoding="utf-8") as file:
            file.write(json_text)

        return path

    except PermissionError as e:

        print(
            f"ERROR in save_json_file(): PermissionError\n"
            f"  Location: {path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check write permissions "
            f"and whether the destination is accessible."
        )

        raise

    except OSError as e:

        print(
            f"ERROR in save_json_file(): {type(e).__name__}\n"
            f"  Location: {path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check the output path "
            f"and available storage."
        )

        raise

    except (TypeError, ValueError) as e:

        print(
            f"ERROR in save_json_file(): {type(e).__name__}\n"
            f"  Location: Preparing JSON for {path}\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check that the data "
            f"can be converted into JSON."
        )

        raise




# ==========================================
# 3.3 / 5.10 — API Response Parsing
# ==========================================

def parse_api_response(response_text):
    """Parse API responses with contextual error handling."""

    try:

        # Check the response data type

        if not isinstance(response_text, str):
            raise TypeError("The API response must be a string.")

        # Check for empty responses

        if not response_text.strip():
            raise ValueError("The API returned an empty response.")

        # Convert JSON text into Python data

        return json.loads(response_text)

    except json.JSONDecodeError as e:

        print(
            f"ERROR in parse_api_response(): JSONDecodeError\n"
            f"  Location: OpenAI API response, "
            f"line {e.lineno}, column {e.colno}\n"
            f"  Message: {e.msg}\n"
            f"  Suggestion: Check the response format "
            f"and JSON instructions in the prompt."
        )

        raise

    except (TypeError, ValueError) as e:

        print(
            f"ERROR in parse_api_response(): {type(e).__name__}\n"
            f"  Location: OpenAI API response\n"
            f"  Message: {e}\n"
            f"  Suggestion: Check whether the API returned "
            f"a complete, non-empty JSON string."
        )

        raise


# 3.4 — Validate product input data

class ProductInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        strict=True
    )

    product_name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    image_path: str = Field(min_length=1)
    additional_info: str | None = None

# ==========================================
# Step 5.9 — Validation Error Handling
# ==========================================

def report_validation_error(
    function_name,
    error,
    context,
    suggestion
):
    """Display detailed and contextual validation errors."""

    print(
        f"ERROR in {function_name}(): "
        f"{type(error).__name__}"
    )

    print(f"  Location: {context}")

    for issue in error.errors():

        field = ".".join(
            str(part) for part in issue["loc"]
        )

        print(f"  Field: {field or 'record'}")
        print(f"  Message: {issue['msg']}")

    print(f"  Suggestion: {suggestion}")

def validate_product_data(product_dict):
    """Validate product information before API processing."""

    try:
        return ProductInput.model_validate(product_dict)

    except ValidationError as e:

        report_validation_error(
            function_name="validate_product_data",
            error=e,
            context="Incoming product information",
            suggestion=(
                "Check required product fields, "
                "data types and empty values."
            )
        )

        raise


# ==========================================
# Step 3.9 — Product Output Validation
# ==========================================


# 3.5 — Product listing requirements

MAX_TITLE_LENGTH = 60

MIN_DESCRIPTION_WORDS = 150
MAX_DESCRIPTION_WORDS = 200

MIN_FEATURES = 5
MAX_FEATURES = 7

MIN_KEYWORDS = 10
MAX_KEYWORDS = 15


# 3.6 — Validate generated product listings

class ProductListing(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        strict=True
    )

    title: str = Field(
        min_length=1,
        max_length=MAX_TITLE_LENGTH
    )

    description: str

    features: list[str] = Field(
        min_length=MIN_FEATURES,
        max_length=MAX_FEATURES
    )

    keywords: str

    @field_validator("description")
    @classmethod
    def validate_description(cls, value):

        word_count = len(value.split())

        if not MIN_DESCRIPTION_WORDS <= word_count <= MAX_DESCRIPTION_WORDS:

            raise ValueError(
                f"Description must contain "
                f"{MIN_DESCRIPTION_WORDS}-"
                f"{MAX_DESCRIPTION_WORDS} words. "
                f"Received {word_count} words."
            )

        return value

    @field_validator("features")
    @classmethod
    def validate_features(cls, value):

        if any(not feature.strip() for feature in value):
            raise ValueError("Features must not be empty.")

        return value

    @field_validator("keywords")
    @classmethod
    def validate_keywords(cls, value):

        keywords = [
            keyword.strip()
            for keyword in value.split(",")
        ]

        if any(not keyword for keyword in keywords):
            raise ValueError("Keywords must not be empty.")

        if not MIN_KEYWORDS <= len(keywords) <= MAX_KEYWORDS:

            raise ValueError(
                f"Expected {MIN_KEYWORDS}-{MAX_KEYWORDS} "
                f"keywords. Received {len(keywords)}."
            )

        return value


def validate_listing(listing_dict):
    """Validate generated listing against business requirements."""

    try:
        return ProductListing.model_validate(listing_dict)

    except ValidationError as e:

        report_validation_error(
            function_name="validate_listing",
            error=e,
            context="AI-generated product listing",
            suggestion=(
                "Review the generated content and "
                "check whether it meets the required "
                "title length, description length, "
                "features and keyword requirements."
            )
        )

        raise
