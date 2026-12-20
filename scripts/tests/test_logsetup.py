"""logsetup: 로그를 메시지만 찍는지."""
import logging

import logsetup


def test_setup_logging_prints_message_only(capsys, monkeypatch):
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])
    monkeypatch.setattr(root, "level", logging.WARNING)
    logsetup.setup_logging()
    logging.getLogger("x").info("안녕")
    assert capsys.readouterr().out == "안녕\n"
