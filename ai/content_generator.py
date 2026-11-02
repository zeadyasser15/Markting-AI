
from ai.gemini_client import GeminiClient


class ContentGenerator:

    def __init__(self):
        self.gemini = GeminiClient()

    def generate_post(
        self,
        product: str,
        platform: str,
        audience: str,
        tone: str = "Professional",
        language: str = "English",
        goal: str = "Engagement",
        brand_name: str = "",
        brand_description: str = "",
        product_features: str = "",
        price: str = "",
        offer: str = "",
        variations: int = 3
    ) -> str:

        if not 1 <= variations <= 5:
            raise ValueError("Variations must be between 1 and 5")

        output_format = "\n\n".join(
            f"VARIATION {i}:\n[Post content]"
            for i in range(1, variations + 1)
        )

        prompt = f"""
You are a professional social media marketing strategist.

CAMPAIGN INFORMATION:
Product: {product}
Platform: {platform}
Target Audience: {audience}
Tone: {tone}
Language: {language}
Campaign Goal: {goal}

BRAND IDENTITY:
Brand Name: {brand_name or "Not provided"}
Brand Description: {brand_description or "Not provided"}

PRODUCT DETAILS:
Features: {product_features or "Not provided"}
Price: {price or "Not provided"}
Offer: {offer or "Not provided"}

TASK:
Generate exactly {variations} different marketing post variations.

STRICT FACTUAL RULES:
1. Use only facts explicitly provided above.
2. Never invent product specifications or benefits.
3. Never invent discounts, prices, warranties or guarantees.
4. Never invent offer expiration dates or limited-time claims.
5. Do not assume that a product has features not listed.
6. Do not calculate a discounted price unless explicitly requested.
7. If information is missing, simply omit it.
8. Do not turn assumptions into marketing claims.

CONTENT RULES:
1. Adapt content to the selected platform.
2. Give every variation a different creative approach.
3. Start with an engaging hook.
4. Include a relevant call to action.
5. Use relevant hashtags.
6. Write entirely in the requested language.
7. Keep the content natural and suitable for the audience.

OUTPUT FORMAT:
Return exactly the following number of variations:

{output_format}

Do not add an introduction or conclusion.
"""

        return self.gemini.generate(prompt)
