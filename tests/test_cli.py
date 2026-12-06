import pytest

from triage.cli import get_provider
from triage.providers.anthropic_provider import AnthropicProvider
from triage.providers.openai_provider import OpenAIProvider


def test_get_provider_anthropic(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")
    provider = get_provider("anthropic")
    assert isinstance(provider, AnthropicProvider)


def test_get_provider_openai(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-test")
    provider = get_provider("openai")
    assert isinstance(provider, OpenAIProvider)


def test_get_provider_unknown_name():
    with pytest.raises(ValueError) as exc_info:
        get_provider("unknown")