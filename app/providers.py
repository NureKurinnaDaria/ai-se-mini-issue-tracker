"""Провайдери тексту для поради: інтерфейс і тестовий двійник."""

from collections import deque
from typing import Protocol


class ProviderUnavailable(Exception):
    """Сервіс моделі недоступний."""


class TextProvider(Protocol):
    name: str

    def generate(self, prompt: str) -> str: ...


class MockLLM:
    """Віддає задані тестом відповіді по черзі; виняток у черзі піднімається."""

    name = "mock"

    def __init__(self, *responses):
        self.responses = deque(responses)
        self.prompts = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.responses:
            raise AssertionError("Незапланований виклик провайдера")
        response = self.responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response
