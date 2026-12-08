"""
Independent tests for the refactored Product Generator.

Ironhack Lab M2.02 - Python for Low Code
All API responses and API failures are simulated.
"""

import json
import unittest
import httpx

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from openai import (
    APIError,
    APIConnectionError,
    APITimeoutError,
    AuthenticationError
)

from product_generator_refactored import (
    Product,
    OpenAIWrapper,
    sanitize_error,
    load_json_file,
    validate_product_data,
    create_product_prompt,
    parse_api_response,
    format_output,
    load_and_validate_products,
    generate_description,
    process_products,
    save_results,
    generate_product_descriptions
)


BASE_DIR = Path(__file__).resolve().parent


class TestProductGenerator(unittest.TestCase):

    # ========================================================
    # TEST CONFIGURATION
    # ========================================================

    def setUp(self):
        """Prepare reusable test data before each test."""

        self.product_data = {
            "id": "P001",
            "name": "Wireless Bluetooth Headphones",
            "category": "Electronics",
            "price": 99.99,
            "features": [
                "Bluetooth 5.0",
                "Noise Cancelling",
                "30hr Battery",
                "Comfortable Fit"
            ]
        }

        self.product = Product(**self.product_data)

        self.description = (
            "Simulated description for Bluetooth headphones."
        )

        self.response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=self.description
                    )
                )
            ]
        )

        self.request = httpx.Request(
            "POST",
            "https://api.openai.com/v1/chat/completions"
        )

        self.wrapper = OpenAIWrapper(
            api_key="mock-test-key",
            max_retries=3,
            timeout=30
        )

        self.wrapper.client = Mock()

        self.wrapper.client.chat.completions.create.return_value = (
            self.response
        )


    # ========================================================
    # HELPER FUNCTION TESTS
    # ========================================================

    def test_01_load_valid_json(self):

        data = load_json_file(
            str(BASE_DIR / "products.json")
        )

        self.assertEqual(len(data["products"]), 3)


    def test_02_missing_json_file(self):

        with self.assertRaises(FileNotFoundError):

            load_json_file(
                str(BASE_DIR / "missing_products.json")
            )


    def test_03_malformed_json(self):

        with self.assertRaises(json.JSONDecodeError):

            load_json_file(
                str(BASE_DIR / "malformed.json")
            )


    def test_04_valid_product(self):

        result = validate_product_data(self.product_data)

        self.assertIsInstance(result, Product)
        self.assertEqual(result.id, "P001")


    def test_05_negative_price(self):

        invalid_product = {
            **self.product_data,
            "price": -99.99
        }

        self.assertIsNone(
            validate_product_data(invalid_product)
        )


    def test_06_missing_mandatory_field(self):

        invalid_product = self.product_data.copy()

        del invalid_product["name"]

        self.assertIsNone(
            validate_product_data(invalid_product)
        )


    def test_07_prompt_creation(self):

        prompt = create_product_prompt(self.product)

        self.assertIn(self.product.name, prompt)
        self.assertIn(self.product.category, prompt)
        self.assertIn("$99.99", prompt)

        for feature in self.product.features:

            self.assertIn(feature, prompt)


    def test_08_valid_api_response(self):

        result = parse_api_response(self.response)

        self.assertEqual(result, self.description)


    def test_09_empty_api_response(self):

        empty_response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="")
                )
            ]
        )

        with self.assertRaises(ValueError):

            parse_api_response(empty_response)


    def test_10_malformed_api_response(self):

        invalid_response = SimpleNamespace(choices=[])

        with self.assertRaises(IndexError):

            parse_api_response(invalid_response)


    def test_11_output_formatting(self):

        result = format_output(
            self.product,
            self.description
        )

        self.assertEqual(
            result,
            {
                "product_id": "P001",
                "name": self.product.name,
                "description": self.description
            }
        )


    # ========================================================
    # MODULAR WORKFLOW TESTS
    # ========================================================

    def test_12_load_valid_products(self):

        products = load_and_validate_products(
            str(BASE_DIR / "products.json")
        )

        self.assertEqual(len(products), 3)


    def test_13_reject_invalid_products(self):

        products = load_and_validate_products(
            str(BASE_DIR / "invalid_products.json")
        )

        self.assertEqual(products, [])


    def test_14_generate_description(self):

        result = generate_description(
            self.product,
            self.wrapper
        )

        self.assertEqual(result, self.description)


    def test_15_process_products(self):

        products = load_and_validate_products(
            str(BASE_DIR / "products.json")
        )

        results = process_products(
            products,
            self.wrapper
        )

        self.assertEqual(len(results), 3)

        self.assertEqual(
            self.wrapper.client.chat.completions
            .create.call_count,
            3
        )

        self.assertTrue(
            all(result["description"] for result in results)
        )


    def test_16_save_results(self):

        results = [
            format_output(self.product, self.description)
        ]

        with TemporaryDirectory() as temp_dir:

            output_path = Path(temp_dir) / "results.json"

            save_results(results, str(output_path))

            self.assertTrue(output_path.exists())

            self.assertEqual(
                load_json_file(str(output_path)),
                results
            )


    def test_17_file_writing_failure(self):

        with TemporaryDirectory() as temp_dir:

            invalid_path = (
                Path(temp_dir)
                / "missing_directory"
                / "results.json"
            )

            with self.assertRaises(FileNotFoundError):

                save_results([], str(invalid_path))


    def test_18_complete_workflow(self):

        with TemporaryDirectory() as temp_dir:

            output_path = Path(temp_dir) / "results.json"

            results = generate_product_descriptions(
                str(BASE_DIR / "products.json"),
                self.wrapper,
                str(output_path)
            )

            self.assertEqual(len(results), 3)

            self.assertEqual(
                [result["product_id"] for result in results],
                ["P001", "P002", "P003"]
            )

            self.assertTrue(
                all(result["description"] for result in results)
            )

            self.assertEqual(
                load_json_file(str(output_path)),
                results
            )


    # ========================================================
    # API WRAPPER AND ERROR HANDLING TESTS
    # ========================================================

    def test_19_retry_recovery(self):

        self.wrapper.client.chat.completions.create.side_effect = [
            APIConnectionError(request=self.request),
            APITimeoutError(request=self.request),
            self.response
        ]

        with patch("product_generator_refactored.time.sleep") as mock_sleep:

            result = self.wrapper.generate_description(
                "Test prompt"
            )

            self.assertEqual(result, self.description)

            self.assertEqual(
                self.wrapper.client.chat.completions
                .create.call_count,
                3
            )

            self.assertEqual(
                [call.args[0] for call in mock_sleep.call_args_list],
                [1, 2]
            )


    def test_20_retry_exhaustion(self):

        self.wrapper.client.chat.completions.create.side_effect = (
            APIConnectionError(request=self.request)
        )

        with patch("product_generator_refactored.time.sleep") as mock_sleep:

            with self.assertRaises(APIConnectionError):

                self.wrapper.generate_description("Test prompt")

            self.assertEqual(
                self.wrapper.client.chat.completions
                .create.call_count,
                3
            )

            self.assertEqual(
                [call.args[0] for call in mock_sleep.call_args_list],
                [1, 2]
            )


    def test_21_permanent_authentication_error(self):

        response = httpx.Response(
            status_code=401,
            request=self.request
        )

        self.wrapper.client.chat.completions.create.side_effect = (
            AuthenticationError(
                "Simulated authentication failure",
                response=response,
                body=None
            )
        )

        with patch("product_generator_refactored.time.sleep") as mock_sleep:

            with self.assertRaises(AuthenticationError):

                self.wrapper.generate_description("Test prompt")

            self.assertEqual(
                self.wrapper.client.chat.completions
                .create.call_count,
                1
            )

            mock_sleep.assert_not_called()


    def test_22_individual_product_failure(self):

        products = load_and_validate_products(
            str(BASE_DIR / "products.json")
        )

        self.wrapper.client.chat.completions.create.side_effect = [
            self.response,
            APIError(
                "Simulated API failure",
                request=self.request,
                body=None
            ),
            self.response
        ]

        results = process_products(
            products,
            self.wrapper
        )

        self.assertEqual(len(results), 3)

        self.assertIsNotNone(results[0]["description"])

        self.assertEqual(
            results[1]["status"],
            "failed"
        )

        self.assertIsNone(results[1]["description"])

        self.assertEqual(
            results[1]["error_type"],
            "APIError"
        )

        self.assertIsNotNone(results[2]["description"])


    def test_23_credential_sanitization(self):

        error = Exception(
            "Invalid API key: sk-example-secret123"
        )

        result = sanitize_error(error)

        self.assertNotIn(
            "sk-example-secret123",
            result
        )

        self.assertIn("[REDACTED]", result)


    # ========================================================
    # LOGGING TEST
    # ========================================================

    def test_24_application_logging(self):

        with TemporaryDirectory() as temp_dir:

            output_path = Path(temp_dir) / "results.json"

            with self.assertLogs(
                "product_generator",
                level="INFO"
            ) as captured_logs:

                generate_product_descriptions(
                    str(BASE_DIR / "products.json"),
                    self.wrapper,
                    str(output_path)
                )

            log_text = "\n".join(captured_logs.output)

            self.assertIn(
                "Validated 3 products",
                log_text
            )

            self.assertIn(
                "API attempt",
                log_text
            )

            self.assertIn(
                "processed successfully",
                log_text
            )

            self.assertIn(
                "Saved 3 records",
                log_text
            )

            self.assertNotIn(
                "mock-test-key",
                log_text
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)