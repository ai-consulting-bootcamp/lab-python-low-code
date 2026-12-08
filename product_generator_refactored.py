"""Product listing generator (refactored from Lab M1.05).

Reads products from a JSON file, asks an OpenAI vision model for a listing per product,
checks the listing against the rules, retries once with guidance, and saves listings and failures.

The API client is passed in (see main()), so the logic can be tested with a fake client.
Run:  python product_generator_refactored.py --limit 3   (writes product_generator.log)
"""
import base64
import json
import logging
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Dict, List, Optional

from openai import OpenAI, APIError, APIConnectionError, APITimeoutError, InternalServerError, RateLimitError
from pydantic import BaseModel, Field, ValidationError, field_validator

MODEL = "gpt-4o-mini"
INPUT_PATH = "products_m105.json"
OUTPUT_PATH = "listings_refactored.json"
logger = logging.getLogger("product_generator")  # handlers are set up by setup_logging(), not at import
# The API key is read from the OPENAI_API_KEY environment variable when OpenAI() is created.


# format_error(function_name, error_type, location, message, suggestion, product_id=None, exc=None) -> str
import sysconfig
import traceback

STDLIB_DIR = sysconfig.get_paths()["stdlib"]  # also contains site-packages


def format_error(
    function_name: str,
    error_type: str,
    location: str,
    message: str,
    suggestion: str,
    product_id=None,
    exc: Exception | None = None,
) -> str:
    """Build a readable error message. Returns a string; the caller decides what to do with it."""
    raised_in = None
    if exc is not None and exc.__traceback__ is not None:
        frames = traceback.extract_tb(exc.__traceback__)
        own = [f for f in frames if not f.filename.startswith(STDLIB_DIR)]  # skip Python and library frames
        frame = (own or frames)[-1]
        raised_in = f"{frame.name}(), line {frame.lineno}"

    lines = [f"ERROR in {function_name}(): {error_type}"]
    if product_id is not None:
        lines.append(f"  Product ID: {product_id}")
    lines.append(f"  Location: {location}")
    if raised_in:
        lines.append(f"  Raised in: {raised_in}")
    lines.append(f"  Message: {message}")
    lines.append(f"  Suggestion: {suggestion}")
    return "\n".join(lines)


# load_json_file(file_path) -> dict | list   (products input and saved listings)
import json
from pathlib import Path


def hide_home(path: Path) -> str:
    """Show a path with the home folder replaced by ~, so error messages do not reveal the user name."""
    try:
        return str(Path("~") / path.relative_to(Path.home()))  # relative_to ignores drive-letter case on Windows
    except ValueError:
        return str(path)


class InputJSONError(json.JSONDecodeError):
    """A JSONDecodeError that prints only our report, without Python's extra ': line x column y (char z)'."""

    def __str__(self) -> str:
        return self.msg


def load_json_file(file_path: str | Path) -> dict | list:
    """Load a JSON object or array from a UTF-8 file. Errors say what failed, where and what to check."""
    path = Path(file_path)
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError as e:
        raise FileNotFoundError(format_error(
            "load_json_file", "FileNotFoundError", f"file '{path}'",
            f"no such file (current folder: {hide_home(Path.cwd())})",
            "Check the path and the file name", exc=e,
        )) from e
    except json.JSONDecodeError as e:
        lines = e.doc.splitlines()
        bad_line = lines[e.lineno - 1].strip() if 0 < e.lineno <= len(lines) else ""
        raise InputJSONError(format_error(
            "load_json_file", "JSONDecodeError", f"file '{path}', line {e.lineno}, column {e.colno}",
            f"{e.msg}; line {e.lineno} reads: {bad_line[:80]!r}",
            f"Check the JSON syntax at line {e.lineno}; a missing comma or quote just before it is common",
            exc=e,
        ), e.doc, e.pos) from e

    if not isinstance(data, (dict, list)):
        raise ValueError(format_error(
            "load_json_file", "ValueError", f"file '{path}'",
            f"the top level is {type(data).__name__}, expected a JSON object or array",
            "Wrap the data in {...} or [...]",
        ))

    return data


# Pydantic models: Product (id, name, category, image_path) and Listing (title, description, features, keywords)
from pydantic import BaseModel, Field

class Product(BaseModel):
    id: int
    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    image_path: str = Field(min_length=1)

class Listing(BaseModel):
    title: str
    description: str
    features: list[str]
    keywords: str


# validate_product_data(product_dict, source) -> Optional[Product]
from typing import Optional

from pydantic import ValidationError


def describe_validation_errors(e: ValidationError, max_value_chars: int = 60) -> str:
    """One line per invalid field: name, what is wrong, the rule that failed, and the bad value."""
    lines = []
    for err in e.errors():
        field = ".".join(str(p) for p in err["loc"]) or "(whole product)"
        line = f"    - {field}: {err['msg']} [{err['type']}]"
        if err["type"] != "missing":  # a missing field has no value to show
            value = repr(err.get("input"))
            if len(value) > max_value_chars:
                value = value[:max_value_chars] + "..."
            line += f", got {value}"
        lines.append(line)
    return "\n".join(lines)


def validate_product_data(product_dict: dict, source: str = "unknown source") -> Optional[Product]:
    """Return a validated product, or print exactly what is invalid and return None."""
    try:
        return Product.model_validate(product_dict)
    except ValidationError as e:
        name = product_dict.get("name", "unnamed product")
        problems = f"{e.error_count()} invalid field(s) for '{name}':\n" + describe_validation_errors(e)
        print(format_error(
            "validate_product_data", "ValidationError", source, problems,
            "Required: id (int), name, category, image_path (non-empty text). "
            "Fix the fields listed above in the source file.",
            product_id=product_dict.get("id", "unknown"), exc=e,
        ))
        return None


# encode_image_to_base64(image_path) -> str   (with FileNotFoundError handling)
import base64
from pathlib import Path


def encode_image_to_base64(image_path: str | Path) -> str:
    """Read an image file and return its Base64 text."""
    try:
        image_bytes = Path(image_path).read_bytes()
    except FileNotFoundError as e:
        raise FileNotFoundError(
            f"Product image not found at {image_path!s}. Check the product's image_path."
        ) from e

    return base64.b64encode(image_bytes).decode("ascii")


# create_product_listing_prompt(product_name, category, additional_info=None) -> str
# Use these same constants in check_listing.
TITLE_MAX_CHARS = 60
DESCRIPTION_MIN_WORDS = 150
DESCRIPTION_MAX_WORDS = 200
FEATURES_MIN = 5
FEATURES_MAX = 7
KEYWORDS_MIN = 10
KEYWORDS_MAX = 15


def create_product_listing_prompt(
    product_name: str,
    category: str,
    additional_info: str | None = None,
) -> str:
    prompt = f"""Write an SEO-friendly ecommerce listing for the product shown.

Product name: {product_name}
Category: {category}

Return a JSON object with exactly these fields:
- "title": A string of at most {TITLE_MAX_CHARS} characters.
- "description": A string of {DESCRIPTION_MIN_WORDS}–{DESCRIPTION_MAX_WORDS} words.
- "features": An array of {FEATURES_MIN}–{FEATURES_MAX} short strings.
- "keywords": A single string with {KEYWORDS_MIN}–{KEYWORDS_MAX} comma-separated keywords.

Use the product details and image. Only include claims supported by them.
Return only valid JSON without Markdown fences."""

    if additional_info:
        prompt += f"\n\nAdditional guidance: {additional_info}"

    return prompt


# parse_api_response(text) -> dict   (strip ```json fence, json.loads, validate with Listing)
import json

from pydantic import ValidationError


def parse_api_response(text: str) -> dict:
    """Parse the API response and validate it against the Listing model."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    data = json.loads(cleaned)
    listing = Listing.model_validate(data)
    return listing.model_dump()


def describe_parse_error(error: Exception) -> str:
    """Say in one line why an answer could not be turned into a listing."""
    if isinstance(error, json.JSONDecodeError):
        return f"not valid JSON (line {error.lineno}, column {error.colno}: {error.msg})"
    if isinstance(error, ValidationError):
        fields = "; ".join(
            f"{'.'.join(str(part) for part in err['loc']) or 'listing'}: {err['msg']}" for err in error.errors()
        )
        return f"listing has the wrong structure ({fields})"
    return f"{type(error).__name__}: {error}"


# format_output(product, listing) -> dict
def format_output(product: Product, listing: dict) -> dict:
    """Combine the product ID and name with its validated listing."""
    return {
        "id": product.id,
        "name": product.name,
        "title": listing["title"],
        "description": listing["description"],
        "features": listing["features"],
        "keywords": listing["keywords"],
    }


# load_and_validate_products(json_path) -> List[Product]

from pathlib import Path
from typing import List


def load_and_validate_products(json_path: str | Path) -> List[Product]:
    """Load the products file and return the valid products.

    Invalid products are reported by validate_product_data (product, fields, values)
    and skipped, so one bad product does not stop the others.
    """
    logger.info("Loading products from %s", hide_home(Path(json_path)))  # hide_home: no user name in logs
    data = load_json_file(json_path)
    items = data.get("products") if isinstance(data, dict) else data

    if not isinstance(items, list):
        raise ValueError(format_error(
            "load_and_validate_products", "ValueError", str(json_path),
            "expected a list of products, or an object with a 'products' list",
            'Use {"products": [...]} or a plain JSON list',
        ))

    products = []
    for position, item in enumerate(items, start=1):  # position counts from 1, like a person would
        source = f"{json_path}, item {position}"
        if not isinstance(item, dict):
            print(format_error(
                "load_and_validate_products", "TypeError", source,
                f"item is {type(item).__name__}, expected an object with id, name, category, image_path",
                "Check the JSON structure at this position",
            ))
            logger.warning("Skipped item at %s: not an object", hide_home(Path(json_path)) + f", item {position}")
            continue
        product = validate_product_data(item, source=source)
        if product is None:
            logger.warning("Skipped invalid product at %s", hide_home(Path(json_path)) + f", item {position}")
        else:
            products.append(product)

    logger.info("Validated %d of %d products from %s", len(products), len(items), hide_home(Path(json_path)))
    print(f"Validated {len(products)} of {len(items)} products from {json_path}")
    return products


# generate_listing(product, api_client, extra=None) -> ApiReply
from dataclasses import dataclass

IMAGE_MEDIA_TYPE = "image/jpeg"


class ApiCallFailed(Exception):
    """The standard error for a failed API call: retries used up, or an error that retrying cannot fix."""

    def __init__(self, message: str, attempts: int, last_error: Exception):
        super().__init__(message)
        self.attempts = attempts
        self.last_error = last_error  # the original openai error, also available as __cause__


@dataclass
class ApiReply:
    """What the API call gives back: the answer text and the tokens it used."""
    text: str
    total_tokens: int


def generate_listing(product: Product, api_client, extra: str | None = None, model: str = MODEL) -> ApiReply:
    """Ask the model for a listing for one product. The only function that calls the API.

    It does not parse, check limits or print. api_client is passed in, so tests can use a fake.
    """
    encoded_image = encode_image_to_base64(product.image_path)  # fails before any API call if the image is missing
    prompt = create_product_listing_prompt(product.name, product.category, additional_info=extra)

    logger.info("API call: product %s, model %s", product.id, model)
    response = api_client.responses.create(
        model=model,
        input=[{
            "role": "user",
            "content": [
                {"type": "input_text", "text": prompt},
                {"type": "input_image", "image_url": f"data:{IMAGE_MEDIA_TYPE};base64,{encoded_image}"},
            ],
        }],
    )
    logger.info("API reply: product %s, %d tokens", product.id, response.usage.total_tokens)
    logger.debug("API answer for product %s (first 200 characters): %s", product.id, response.output_text[:200])
    return ApiReply(text=response.output_text, total_tokens=response.usage.total_tokens)


# check_listing(listing) -> List[str]   (pure function, no API)

from typing import List


def check_listing(listing: dict) -> List[str]:
    """Return what is wrong with a listing, as readable messages. An empty list means it passed.

    The limits come from the same constants the prompt uses, so they cannot drift apart.
    """
    problems = []

    title_length = len(listing["title"])
    if title_length > TITLE_MAX_CHARS:
        problems.append(f"title has {title_length} characters (max {TITLE_MAX_CHARS})")

    word_count = len(listing["description"].split())
    if not DESCRIPTION_MIN_WORDS <= word_count <= DESCRIPTION_MAX_WORDS:
        problems.append(
            f"description has {word_count} words (need {DESCRIPTION_MIN_WORDS}-{DESCRIPTION_MAX_WORDS})"
        )

    feature_count = len(listing["features"])
    if not FEATURES_MIN <= feature_count <= FEATURES_MAX:
        problems.append(f"{feature_count} features (need {FEATURES_MIN}-{FEATURES_MAX})")

    keyword_count = len([k for k in listing["keywords"].split(",") if k.strip()])  # ignore empty pieces
    if not KEYWORDS_MIN <= keyword_count <= KEYWORDS_MAX:
        problems.append(f"{keyword_count} keywords (need {KEYWORDS_MIN}-{KEYWORDS_MAX})")

    return problems


# generate_checked(product, api_client, max_attempts=MAX_ATTEMPTS) -> CheckedListing
import json
from dataclasses import dataclass
from typing import List, Optional

from pydantic import ValidationError

MAX_ATTEMPTS = 2
# In the baseline the model wrote about 20% fewer words than asked, so a retry asks for 10% more than the maximum.
RETRY_WORD_TARGET = int(DESCRIPTION_MAX_WORDS * 1.1)


@dataclass
class CheckedListing:
    """Outcome of generate_checked. listing and problems belong to the last attempt."""
    listing: Optional[dict]   # None if the last answer could not be parsed
    problems: List[str]       # empty means the listing passed every rule
    total_tokens: int         # tokens used by all attempts
    attempts: int
    last_answer: str = ""     # raw text of the last answer, kept for debugging

    @property
    def passed(self) -> bool:
        return self.listing is not None and not self.problems


def build_retry_guidance(problems: List[str]) -> str:
    """Turn the problems of one attempt into guidance for the next attempt."""
    return (
        "Your previous answer broke these rules: " + "; ".join(problems) + ". "
        f"Fix them. Write the description with about {RETRY_WORD_TARGET} words."
    )


def generate_checked(product: Product, api_client, max_attempts: int = MAX_ATTEMPTS) -> CheckedListing:
    """Generate a listing, check it, and retry with guidance if it breaks the rules.

    Returns an explicit result, so a failed listing never looks like a passed one.
    It does not print and does not use global variables. API errors are not caught here.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    extra = None
    total_tokens = 0
    for attempt in range(1, max_attempts + 1):
        reply = generate_listing(product, api_client, extra=extra)
        total_tokens += reply.total_tokens  # count tokens even when the answer is unusable
        try:
            listing = parse_api_response(reply.text)
            problems = check_listing(listing)
        except (json.JSONDecodeError, ValidationError) as e:
            listing = None
            problems = [f"answer could not be parsed: {describe_parse_error(e)}"]

        if not problems:
            break
        logger.warning("Product %s: attempt %d of %d broke the rules: %s", product.id, attempt, max_attempts, "; ".join(problems))
        extra = build_retry_guidance(problems)

    return CheckedListing(
        listing=listing, problems=problems, total_tokens=total_tokens, attempts=attempt, last_answer=reply.text,
    )


# process_products(products, api_client) -> BatchResult
import traceback
from dataclasses import dataclass
from typing import List


RAW_ANSWER_MAX_CHARS = 1000  # how much of the last raw answer a failure record keeps


@dataclass
class BatchResult:
    results: List[dict]      # listings that passed every rule, ready to save
    failures: List[dict]     # one record per product that failed, with the reason
    total_tokens: int        # tokens used by the products that finished


def suggest_fix(error: Exception) -> str:
    """A short, specific hint for the errors we expect. Subclasses must be checked first."""
    if isinstance(error, ApiCallFailed):
        error = error.last_error  # explain the original error, not the wrapper around it
    if isinstance(error, FileNotFoundError):
        return "Check the image_path of this product and that the file exists"
    if isinstance(error, APITimeoutError):
        return "The request timed out; try again, or raise the client timeout"
    if isinstance(error, APIConnectionError):
        return "Could not reach the API; check the internet connection and try again"
    if isinstance(error, APIError):
        return "Check the model name, the account quota and the API error message above"
    return "Check the file and folder permissions"


def process_products(products: List[Product], api_client, max_attempts: int = MAX_ATTEMPTS) -> BatchResult:
    """Run every product through generate_checked. One failing product does not stop the others.

    Expected failures (file and API errors) are recorded with the product, the function and line
    where they happened, and the full traceback. Unexpected errors (bugs) are NOT caught: they stop the run.
    """
    results, failures, total_tokens = [], [], 0

    for number, product in enumerate(products, start=1):
        logger.info("Processing product %s (%d of %d)", product.id, number, len(products))
        where = f"product {product.id} ({product.name})"
        try:
            checked = generate_checked(product, api_client, max_attempts=max_attempts)
        except (OSError, APIError, ApiCallFailed) as e:
            logger.error("Product %s failed: %s: %s", product.id, type(e).__name__, str(e).splitlines()[0])
            failures.append({
                "kind": "exception",
                "product_id": product.id,
                "name": product.name,
                "error": format_error(
                    "process_products", type(e).__name__, where, str(e), suggest_fix(e),
                    product_id=product.id, exc=e,
                ),
                "traceback": traceback.format_exc(),
            })
            continue

        total_tokens += checked.total_tokens
        if checked.passed:
            results.append(format_output(product, checked.listing))
        else:
            logger.error("Product %s failed: rules not met after %d attempt(s)", product.id, checked.attempts)
            failures.append({
                "kind": "rules_not_met",
                "product_id": product.id,
                "name": product.name,
                "error": format_error(
                    "process_products", "ListingRulesNotMet", where,
                    f"still broken after {checked.attempts} attempt(s): " + "; ".join(checked.problems),
                    "Review the last listing kept in this record, or allow more attempts",
                    product_id=product.id,
                ),
                "problems": checked.problems,
                "listing": checked.listing,   # keep the last answer so the work is not lost
                "raw_answer": checked.last_answer[:RAW_ANSWER_MAX_CHARS],
                "traceback": None,
            })

    return BatchResult(results=results, failures=failures, total_tokens=total_tokens)


# save_results(results, output_path) -> None
import json
from pathlib import Path


def save_results(results: List[dict], output_path: str | Path) -> None:
    """Write the results as UTF-8 JSON. Errors say what failed and where, and no half-written file is left."""
    try:
        text = json.dumps(results, indent=2, ensure_ascii=False)  # convert first, so a bad value writes nothing
    except TypeError as e:
        raise TypeError(format_error(
            "save_results", "TypeError", str(output_path), str(e),
            "Results must contain only text, numbers, lists and dictionaries", exc=e,
        )) from e

    try:
        Path(output_path).write_text(text, encoding="utf-8")
    except OSError as e:
        raise OSError(format_error(
            "save_results", type(e).__name__, str(output_path), str(e),
            "Check that the folder exists, the path is writable and the file is not open elsewhere", exc=e,
        )) from e
    logger.info("Saved %d record(s) to %s", len(results), hide_home(Path(output_path)))


# class OpenAIWrapper: retries, exponential backoff, timeout, standardized errors
from types import SimpleNamespace

# APITimeoutError is a kind of APIConnectionError. Other API errors (bad request, wrong key, unknown model)
# fail the same way every time, so retrying them only wastes time.
RETRYABLE_ERRORS = (APIConnectionError, RateLimitError, InternalServerError)


class OpenAIWrapper:
    """Wraps an OpenAI client: retries temporary errors with exponential backoff, and raises ApiCallFailed.

    It has the same responses.create(...) call as the real client, so generate_listing works with either.
    There is no api_key parameter on purpose: OpenAI() reads OPENAI_API_KEY from the environment.
    """

    def __init__(self, client=None, max_retries: int = 3, base_delay: float = 1.0, timeout: float = 60.0, sleep=time.sleep):
        if max_retries < 0:
            raise ValueError("max_retries must be 0 or more")
        # max_retries=0: the library's own retries are switched off, so only this wrapper retries (and logs it)
        self.client = client if client is not None else OpenAI(timeout=timeout, max_retries=0)
        self.max_retries = max_retries
        self.base_delay = base_delay
        self._sleep = sleep  # a parameter, so tests do not really wait
        self.responses = SimpleNamespace(create=self.create_response)

    def create_response(self, **request):
        """Call responses.create. Wait base_delay, 2x, 4x ... between tries; raise ApiCallFailed when it gives up."""
        attempts = 0
        while True:
            attempts += 1
            try:
                return self.client.responses.create(**request)
            except RETRYABLE_ERRORS as e:
                if attempts > self.max_retries:
                    raise ApiCallFailed(
                        f"{type(e).__name__} after {attempts} attempt(s): {e}", attempts, e,
                    ) from e
                delay = self.base_delay * 2 ** (attempts - 1)
                logger.warning("API call failed (%s), try %d of %d, waiting %.1f s", type(e).__name__, attempts, self.max_retries + 1, delay)
                self._sleep(delay)
            except APIError as e:
                raise ApiCallFailed(f"{type(e).__name__}, not retried: {e}", attempts, e) from e


# setup_logging(): one file handler (everything) and one console handler (warnings and errors)
LOG_PATH = "product_generator.log"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def setup_logging(log_path: str | Path = LOG_PATH, console_level: int = logging.WARNING, file_level: int = logging.DEBUG) -> logging.Logger:
    """Send the product_generator log to a file and to the console. Safe to call twice (no duplicate lines).

    The log holds product IDs, file names, token counts and error types. It never holds the API key,
    the prompt or the image data: those are never passed to the logger.
    """
    log = logging.getLogger("product_generator")
    log.setLevel(logging.DEBUG)
    for handler in list(log.handlers):  # remove the handlers of an earlier call
        log.removeHandler(handler)
        handler.close()
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(file_level)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(console_level)
    for handler in (file_handler, console_handler):
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        log.addHandler(handler)
    log.propagate = False  # otherwise a root handler (Jupyter, pytest) would print every line twice
    return log


# main(): orchestration only
FAILURES_PATH = "failures_refactored.json"


def main(
    input_path: str = INPUT_PATH,
    output_path: str = OUTPUT_PATH,
    failures_path: str = FAILURES_PATH,
    limit: int | None = None,
    api_client=None,
) -> BatchResult:
    """Load, validate, generate, save, and print a summary. All the real work is in the functions above.

    limit processes only the first N products (use it to keep test runs cheap).
    api_client defaults to an OpenAIWrapper around a real OpenAI client (it reads OPENAI_API_KEY from the environment).
    """
    logger.info("Run started: input %s, output %s, limit %s", hide_home(Path(input_path)), hide_home(Path(output_path)), limit)
    products = load_and_validate_products(input_path)
    if limit is not None:
        products = products[:limit]

    if not products:
        print(format_error(
            "main", "NoValidProducts", str(input_path), "there are no valid products to process",
            "Fix the invalid products reported above, or check the input file",
        ))
        return BatchResult(results=[], failures=[], total_tokens=0)

    if api_client is None:
        api_client = OpenAIWrapper()  # retries temporary errors; the key comes from OPENAI_API_KEY

    batch = process_products(products, api_client)

    save_results(batch.results, output_path)
    save_results(batch.failures, failures_path)  # always written, so an old failures file cannot mislead

    print(f"Done: {len(batch.results)} listings saved to {output_path}, "
          f"{len(batch.failures)} failed (details in {failures_path}), {batch.total_tokens} tokens")
    for failure in batch.failures:
        print(failure["error"])
    return batch


if __name__ == "__main__":
    limit = int(sys.argv[2]) if len(sys.argv) == 3 and sys.argv[1] == "--limit" else None
    setup_logging()
    main(limit=limit)
