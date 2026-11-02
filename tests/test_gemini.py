from ai.gemini_client import GeminiClient


def test_gemini_generation():
    client = GeminiClient()

    result = client.generate(
        "Write a short marketing slogan in English."
    )

    assert isinstance(result, str)
    assert len(result) > 0
