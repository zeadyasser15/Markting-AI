import time

from google import genai
from google.genai import errors

from config.settings import settings


class GeminiClient:

    def __init__(self):
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is missing from .env")

        self.client = genai.Client(
            api_key=settings.GEMINI_API_KEY
        )

    def generate(self, prompt: str) -> str:
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty")

        for attempt in range(3):
            try:
                response = self.client.models.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt
                )

                if not response.text:
                    raise RuntimeError("Gemini returned an empty response")

                return response.text.strip()

            except errors.ServerError as error:
                if error.code not in (500, 502, 503, 504):
                    raise RuntimeError(
                        f"Gemini generation failed: {error}"
                    ) from error

                if attempt == 2:
                    raise RuntimeError(
                        f"Gemini unavailable after 3 attempts: {error}"
                    ) from error

                time.sleep(2 ** (attempt + 1))

            except Exception as error:
                raise RuntimeError(
                    f"Gemini generation failed: {error}"
                ) from error
