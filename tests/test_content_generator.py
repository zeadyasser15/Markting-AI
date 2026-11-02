from ai.content_generator import ContentGenerator


def test_generate_marketing_post():
    generator = ContentGenerator()

    result = generator.generate_post(
        product="Cybersecurity Training",
        platform="LinkedIn",
        audience="IT Professionals",
        tone="Professional",
        language="English",
        goal="Engagement"
    )

    assert isinstance(result, str)
    assert len(result) > 50
