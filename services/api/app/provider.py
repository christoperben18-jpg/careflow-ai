"""Transport probe only. Never send user data during M0."""

import os
from typing import Protocol


class Provider(Protocol):
    def probe(self) -> str: ...


class MockProvider:
    def extract(self, pages, fixture=False):
        from app.extract import extract

        return extract(pages, fixture)

    def probe(self) -> str:
        return "careflow-offline"


class OpenAIProvider:
    def __init__(self):
        from openai import OpenAI

        self.model = os.environ["OPENAI_MODEL"]
        self.client = OpenAI(
            api_key=os.environ["OPENAI_API_KEY"], timeout=10, max_retries=0
        )

    def probe(self) -> str:
        return self.client.responses.create(
            model=self.model,
            input="Reply with careflow-online.",
            store=False,
            max_output_tokens=32,
        ).output_text


def provider() -> Provider:
    mode = os.getenv("AI_PROVIDER", "mock")
    if mode == "mock":
        return MockProvider()
    if mode == "openai":
        return OpenAIProvider()
    raise ValueError("Invalid AI_PROVIDER")
