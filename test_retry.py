from unittest.mock import Mock
from openai import APIConnectionError
import httpx
from api_wrapper import OpenAIWrapper

ai = OpenAIWrapper()
ai.client = Mock()

request = httpx.Request("POST", "https://api.openai.com")

# Create a simulated successful response
response = Mock()
response.choices = [Mock()]
response.choices[0].message.content = "Success!"

# Simulate two failures followed by success
ai.client.chat.completions.create.side_effect = [
    APIConnectionError(request=request),
    APIConnectionError(request=request),
    response
]

result = ai.send_prompt("Test retry logic")

print(result)

assert result == "Success!"
assert ai.client.chat.completions.create.call_count == 3

print("Retry test: PASSED")

# Test complete failure
ai.client.reset_mock()

ai.client.chat.completions.create.side_effect = APIConnectionError(
    request=request
)

try:
    ai.send_prompt("Test complete failure")

except APIConnectionError:
    assert ai.client.chat.completions.create.call_count == 3
    print("Complete failure test: PASSED")

else:
    raise AssertionError("Expected APIConnectionError")