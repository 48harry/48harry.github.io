"""gemini_util: 재시도·모델 폴백. 네트워크 없이 가짜 클라이언트로 확인한다."""
import logging
from types import SimpleNamespace

import pytest
from google.genai import errors

import gemini_util as gu
import logsetup


def _api_error(code, status="X"):
    return errors.APIError(code, {"error": {"code": code, "status": status, "message": "m"}})


class FakeModels:
    """generate_content 결과를 (모델 이름 → 결과 목록) 순서대로 돌려준다. 결과가 예외면 던진다."""

    def __init__(self, plan, listing=None):
        self.plan = {k: list(v) for k, v in plan.items()}
        self.listing = listing
        self.calls = []

    def generate_content(self, model, contents, config=None):
        self.calls.append(model)
        out = self.plan[model].pop(0)
        if isinstance(out, BaseException):
            raise out
        return SimpleNamespace(text=out)

    def list(self):
        if isinstance(self.listing, BaseException):
            raise self.listing
        return self.listing or []


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    slept = []
    monkeypatch.setattr(gu.time, "sleep", slept.append)
    return slept


def test_make_client_uses_env_key(monkeypatch):
    seen = {}
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(gu.genai, "Client", lambda **kw: seen.update(kw) or "client")
    assert gu.make_client(timeout_ms=5) == "client"
    assert seen["api_key"] == "k" and seen["http_options"].timeout == 5


def test_call_gemini_returns_stripped_text():
    client = SimpleNamespace(models=FakeModels({gu.PRIMARY_MODEL: ["  hi  "]}))
    assert gu.call_gemini(client, "p") == "hi"


def test_call_gemini_retries_then_falls_back(no_sleep, caplog):
    listing = [
        SimpleNamespace(name="models/gemini-2-flash", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-9-flash-preview", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-1-flash", supported_actions=None),
        SimpleNamespace(name=f"models/{gu.PRIMARY_MODEL}", supported_actions=["generateContent"]),
    ]
    models = FakeModels(
        {gu.PRIMARY_MODEL: [_api_error(503), "", TimeoutError("t")], "gemini-2-flash": ["ok"]},
        listing,
    )
    with caplog.at_level(logging.INFO):
        assert gu.call_gemini(SimpleNamespace(models=models), "p") == "ok"
    assert models.calls == [gu.PRIMARY_MODEL] * 3 + ["gemini-2-flash"]
    assert no_sleep == [15, 30]  # 마지막 시도 뒤에는 쉬지 않음
    assert "대체 후보: ['gemini-2-flash']" in caplog.text


def test_call_gemini_non_retryable_moves_on_and_raises_when_all_fail():
    models = FakeModels({gu.PRIMARY_MODEL: [_api_error(404)]}, listing=RuntimeError("down"))
    with pytest.raises(RuntimeError, match="모든 Gemini 모델 실패"):
        gu.call_gemini(SimpleNamespace(models=models), "p")
    assert models.calls == [gu.PRIMARY_MODEL]


def test_setup_logging_prints_message_only(capsys, monkeypatch):
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])
    monkeypatch.setattr(root, "level", logging.WARNING)
    logsetup.setup_logging()
    logging.getLogger("x").info("안녕")
    assert capsys.readouterr().out == "안녕\n"


def test_call_gemini_tries_each_fallback_model_in_order():
    listing = [SimpleNamespace(name=f"models/gemini-{v}-flash", supported_actions=["generateContent"]) for v in (2, 3)]
    models = FakeModels(
        {gu.PRIMARY_MODEL: [_api_error(404)], "gemini-3-flash": [_api_error(400)], "gemini-2-flash": ["ok"]},
        listing,
    )
    assert gu.call_gemini(SimpleNamespace(models=models), "p", attempts_per_model=1) == "ok"
    assert models.calls == [gu.PRIMARY_MODEL, "gemini-3-flash", "gemini-2-flash"]
