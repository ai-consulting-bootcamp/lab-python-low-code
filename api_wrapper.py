import os
import time
from openai import OpenAI, APIConnectionError, RateLimitError, InternalServerError
from dotenv import load_dotenv

load_dotenv()


class OpenAIWrapper:

    def __init__(self, model: str = "gpt-5-mini"):
        self.client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            max_retries=0,
            timeout=30.0
        )
        self.model = model

    def send_prompt(self, prompt: str) -> str:
        max_attempts = 3

        for attempt in range(max_attempts):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "user", "content": prompt}
                    ]
                )

                return response.choices[0].message.content

            except (APIConnectionError, RateLimitError, InternalServerError):

                if attempt == max_attempts - 1:
                    print("All API attempts failed.")
                    raise

                wait_time = 2 ** attempt

                print(f"API request failed. Retrying in {wait_time} seconds.")

                time.sleep(wait_time)