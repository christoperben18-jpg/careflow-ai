"""M1 extraction and optional OpenAI transport for constrained M2 generation."""

import os
from typing import Protocol


class Extractor(Protocol):
    def extract(self, pages: list[str], fixture: bool = False): ...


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
            api_key=os.environ["OPENAI_API_KEY"],
            timeout=float(os.getenv("OPENAI_TIMEOUT_SECONDS", "10")),
            max_retries=int(os.getenv("OPENAI_MAX_RETRIES", "2")),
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
