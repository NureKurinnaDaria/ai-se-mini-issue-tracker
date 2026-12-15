"""Провайдери тексту для поради: інтерфейс і тестовий двійник."""

import os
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


class FixedMock:
    """Двійник для ручного запуску: завжди віддає одну відповідь або помилку.

    Значення "timeout" і "unavailable" імітують відповідні збої.
    """

    name = "mock"

    def __init__(self, reply):
        self.reply = reply

    def generate(self, prompt: str) -> str:
        if self.reply == "timeout":
            raise TimeoutError()
        if self.reply == "unavailable":
            raise ProviderUnavailable()
        return self.reply


_DEFAULT_REPLY = (
    '{"category":"frontend","priority":"low","summary":"Демонстраційна порада."}'
)


def provider_from_env(env=None):
    """TRIAGE_PROVIDER: disabled (типово) або mock; відповідь двійника в TRIAGE_MOCK_REPLY."""
    env = os.environ if env is None else env
    name = env.get("TRIAGE_PROVIDER", "disabled")
    if name == "disabled":
        return None
    if name == "mock":
        return FixedMock(env.get("TRIAGE_MOCK_REPLY", _DEFAULT_REPLY))
    raise ValueError(f"Невідомий TRIAGE_PROVIDER: {name} (дозволено disabled, mock)")
