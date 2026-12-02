"""Regression tests for the local OpenAI panel-generation integration."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import budget_guard
import credential_loader
import image_client
import web_app


def _response(payload: bytes) -> MagicMock:
    result = MagicMock()
    result.data = [MagicMock(b64_json=base64.b64encode(payload).decode())]
    result.usage = MagicMock(model_dump=lambda: {"total_tokens": 7})
    return result


@patch("image_client.OpenAI")
def test_image_client_disables_retry_and_decodes_png(mock_openai):
    sdk = MagicMock()
    sdk.images.generate.return_value = _response(b"png")
    mock_openai.return_value = sdk

    content, usage = image_client.ImageClient(api_key="test-key").generate("prompt")

    assert content == b"png"
    assert usage == {"total_tokens": 7}
    mock_openai.assert_called_once_with(
        api_key="test-key", timeout=image_client.IMAGE_TIMEOUT_SECONDS, max_retries=0
    )
    sdk.images.generate.assert_called_once_with(
        model="gpt-image-2.6-flare",
        prompt="prompt",
        size="1536x1024",
        quality="medium",
        n=1,
    )


@patch("image_client.OpenAI")
def test_image_client_allows_explicit_model_and_low_cost_quality(mock_openai, monkeypatch):
    sdk = MagicMock()
    sdk.images.generate.return_value = _response(b"png")
    mock_openai.return_value = sdk
    monkeypatch.setenv("OPENAI_IMAGE_MODEL", "gpt-image-2.6-sunburst")
    monkeypatch.setenv("OPENAI_IMAGE_QUALITY", "low")

    image_client.ImageClient(api_key="test-key").generate("prompt")

    sdk.images.generate.assert_called_once_with(
        model="gpt-image-2.6-sunburst",
        prompt="prompt",
        size="1536x1024",
        quality="low",
        n=1,
    )


def test_image_client_rejects_unknown_quality_before_network(monkeypatch):
    monkeypatch.setenv("OPENAI_IMAGE_QUALITY", "auto")
    with pytest.raises(ValueError, match="low, medium, high"):
        image_client.ImageClient(api_key="test-key")


def test_missing_key_fails_before_network(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        image_client.ImageClient()


def test_budget_log_excludes_prompt_and_key(tmp_path):
    budget_guard.record_call(
        {"total_tokens": 4, "prompt": "private", "api_key": "secret"},
        model="gpt-image-2.6-sunburst",
        logs_dir=tmp_path,
    )
    record = json.loads(next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8"))
    assert record["model"] == "gpt-image-2.6-sunburst"
    assert record["usage"] == {"total_tokens": 4}
    assert "private" not in json.dumps(record)
    assert "secret" not in json.dumps(record)


def test_budget_limit_blocks_next_call(tmp_path):
    budget_guard.record_call({}, model="gpt-image-2.6-flare", logs_dir=tmp_path)
    with pytest.raises(budget_guard.BudgetExceededError):
        budget_guard.check_limit(logs_dir=tmp_path, limit=1)


def test_generate_route_saves_image_and_records_success(tmp_path, monkeypatch):
    panel_dir = tmp_path / "song" / "panels"
    panel_dir.mkdir(parents=True)
    panel = panel_dir / "panel_001_intro_wide.md"
    panel.write_text("## GPT Image (gpt-image-2.6-flare)\n```text\npaint this panel\n```\n", encoding="utf-8")
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path)

    events = []

    class TrackingLock:
        def __enter__(self):
            events.append("lock-enter")

        def __exit__(self, exc_type, exc, traceback):
            events.append("lock-exit")

    client = MagicMock()
    client.model = "gpt-image-2.6-sunburst"
    client.generate.side_effect = lambda prompt: (
        events.append("generate") or (b"png-bytes", {"total_tokens": 9})
    )
    with patch.object(web_app, "ImageClient", return_value=client), \
         patch.object(web_app, "_PAID_CALL_LOCK", TrackingLock()), \
         patch.object(web_app, "check_limit", side_effect=lambda: events.append("check")) as check_limit, \
         patch.object(web_app, "record_call", side_effect=lambda *args, **kwargs: events.append("record")) as record_call:
        response = web_app.app.test_client().post(
            "/api/song/song/panel/panel_001_intro_wide/generate"
        )

    assert response.status_code == 200
    assert (panel_dir / "panel_001_intro_wide" / "image.png").read_bytes() == b"png-bytes"
    check_limit.assert_called_once_with()
    client.generate.assert_called_once_with("paint this panel")
    record_call.assert_called_once_with(
        {"total_tokens": 9}, model="gpt-image-2.6-sunburst"
    )
    assert events == ["lock-enter", "check", "generate", "record", "lock-exit"]


def test_atomic_image_write_preserves_existing_file_until_replace(tmp_path, monkeypatch):
    image_path = tmp_path / "image.png"
    image_path.write_bytes(b"previous")
    original_write_bytes = Path.write_bytes

    def interrupted_write(path, payload):
        if path.name == ".image.png.tmp":
            original_write_bytes(path, b"partial")
            raise OSError("simulated interruption")
        return original_write_bytes(path, payload)

    monkeypatch.setattr(Path, "write_bytes", interrupted_write)
    with pytest.raises(OSError, match="simulated interruption"):
        web_app._write_image_atomic(image_path, b"replacement")

    assert image_path.read_bytes() == b"previous"


def test_generate_route_hides_provider_error_details(tmp_path, monkeypatch):
    panel_dir = tmp_path / "song" / "panels"
    panel_dir.mkdir(parents=True)
    (panel_dir / "panel_001_intro_wide.md").write_text(
        "## GPT Image\n```\npaint this panel\n```\n", encoding="utf-8"
    )
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path)
    client = MagicMock()
    client.generate.side_effect = RuntimeError("private provider detail")
    with patch.object(web_app, "ImageClient", return_value=client), \
         patch.object(web_app, "check_limit"), \
         patch.object(web_app, "record_call") as record_call:
        response = web_app.app.test_client().post(
            "/api/song/song/panel/panel_001_intro_wide/generate"
        )

    assert response.status_code == 502
    assert "private provider detail" not in response.get_data(as_text=True)
    record_call.assert_not_called()


def test_missing_key_route_returns_actionable_message(tmp_path, monkeypatch):
    panel = tmp_path / "output" / "song" / "panels" / "panel_001_intro_wide.md"
    panel.parent.mkdir(parents=True)
    panel.write_text("## GPT Image\n```\nprompt\n```", encoding="utf-8")
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(web_app, "check_limit", lambda: None)
    monkeypatch.setattr(web_app, "load_openai_api_key", lambda: False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with web_app.app.test_client() as client:
        response = client.post("/api/song/song/panel/panel_001_intro_wide/generate")

    assert response.status_code == 400
    assert "ai_agent/keyinfo/keys.env" in response.get_json()["error"]


def test_generate_route_loads_shared_key_at_request_time(tmp_path, monkeypatch):
    panel = tmp_path / "song" / "panels" / "panel_001_intro_wide.md"
    panel.parent.mkdir(parents=True)
    panel.write_text("## GPT Image\n```\npaint this panel\n```", encoding="utf-8")
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path)
    load_key = MagicMock(return_value=True)
    client = MagicMock()
    client.model = "gpt-image-2.6-flare"
    client.generate.return_value = (b"png", {})
    monkeypatch.setattr(web_app, "load_openai_api_key", load_key)
    monkeypatch.setattr(web_app, "ImageClient", lambda: client)
    monkeypatch.setattr(web_app, "check_limit", lambda: None)
    monkeypatch.setattr(web_app, "record_call", lambda usage, *, model: None)

    response = web_app.app.test_client().post(
        "/api/song/song/panel/panel_001_intro_wide/generate"
    )

    assert response.status_code == 200
    load_key.assert_called_once_with()


def test_song_detail_tracks_generated_images_per_panel(tmp_path, monkeypatch):
    panels = tmp_path / "song" / "panels"
    panels.mkdir(parents=True)
    for key in ("panel_001_intro_wide", "panel_002_intro_closeup"):
        (panels / f"{key}.md").write_text("panel", encoding="utf-8")
    generated = panels / "panel_001_intro_wide"
    generated.mkdir()
    (generated / "image.png").write_bytes(b"png")
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path)

    detail = web_app.get_song_detail("song")

    assert detail is not None
    assert [panel["generated"] for panel in detail["panels"]] == [True, False]


def test_modal_resets_shared_generate_button_from_current_panel_state():
    assert "currentPanel.generated ? '생성 완료' : '이미지 생성'" in web_app.HTML
    assert "currentPanel.generated = true" in web_app.HTML


def test_done_status_is_isolated_to_selected_panel(tmp_path, monkeypatch):
    panels = tmp_path / "song" / "panels"
    panels.mkdir(parents=True)
    for key in ("panel_001_intro_wide", "panel_002_intro_closeup"):
        (panels / f"{key}.md").write_text("panel", encoding="utf-8")
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path)

    with web_app.app.test_client() as client:
        response = client.post(
            "/api/song/song/panel/panel_001_intro_wide/done", json={"done": True}
        )
        detail = client.get("/api/song/song").get_json()

    assert response.status_code == 200
    assert [panel["done"] for panel in detail["panels"]] == [True, False]


def test_web_launcher_does_not_embed_a_key():
    base = Path(__file__).parent
    launcher = (base / "run_web.bat").read_text(encoding="utf-8")
    assert "OPENAI_API_KEY=" not in launcher
    assert "Start-Process" not in launcher


def test_shared_key_loader_sets_only_requested_environment_variable(tmp_path, monkeypatch):
    keys = tmp_path / "keys.env"
    keys.write_text("OTHER_KEY=do-not-load\nOPENAI_API_KEY=test-secret\n", encoding="utf-8")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OTHER_KEY", raising=False)

    assert credential_loader.load_openai_api_key(keys) is True
    assert __import__("os").environ["OPENAI_API_KEY"] == "test-secret"
    assert "OTHER_KEY" not in __import__("os").environ


def test_panel_resolution_rejects_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path)
    assert web_app._panel_file("..", "panel_001_intro_wide") is None
    assert web_app._panel_file("song", "../secret") is None


def test_get_song_detail_rejects_traversal(tmp_path, monkeypatch):
    """2026-09-26 독립 리뷰 발견: get_song_detail에는 _panel_file과 같은 경계 검사가 전혀

    없어서, song_name에 ".."을 넣으면 OUTPUT_DIR 밖 임의 디렉터리의 panel_*.md/
    01_storyboard.md/00_style_reference.md 내용을 그대로 읽어 반환할 수 있었다."""
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path / "output")
    web_app.OUTPUT_DIR.mkdir()
    secret_dir = tmp_path / "evil_secret" / "panels"
    secret_dir.mkdir(parents=True)
    (secret_dir / "panel_001_intro_wide.md").write_text("secret content leaked", encoding="utf-8")

    assert web_app.get_song_detail("../evil_secret") is None

    with web_app.app.test_client() as client:
        response = client.get("/api/song/..%5Cevil_secret")
        assert response.status_code == 404
        assert b"secret content leaked" not in response.data


def test_api_panel_done_rejects_traversal_write(tmp_path, monkeypatch):
    """2026-09-26 독립 리뷰 발견: api_panel_done은 song_name/panel_key를 검증하지 않고

    그대로 write_text에 넘겨서, ".."을 넣으면 OUTPUT_DIR 밖 임의 경로에 파일을 쓸 수
    있었다(임의 파일 쓰기)."""
    monkeypatch.setattr(web_app, "OUTPUT_DIR", tmp_path / "output")
    web_app.OUTPUT_DIR.mkdir()
    escape_target = tmp_path / "evil_secret" / "panels"
    escape_target.mkdir(parents=True)

    with web_app.app.test_client() as client:
        response = client.post(
            "/api/song/..%5Cevil_secret/panel/pwned/done",
            json={"done": True},
        )
        assert response.status_code == 404

    assert not (escape_target / "pwned.status.json").exists()


def test_prompt_parser_accepts_production_heading_and_unicode_dash():
    content = "## GPT Image (gpt-image-2.6-flare) — 1536x1024\r\n\r\n```\r\npaint this panel\r\n```\r\n"
    assert web_app._gpt_image_prompt(content) == "paint this panel"


def test_documented_image_sizes_match_runtime_contract():
    root = Path(__file__).parent
    platforms = json.loads((root / "configs" / "platforms.json").read_text(encoding="utf-8"))
    gpt_image = platforms["platforms"]["gpt_image"]
    assert gpt_image["size_options"] == ["1024x1024", "1536x1024", "1024x1536"]
    assert gpt_image["recommended_size"] == image_client.IMAGE_SIZE
    for relative_path in (
        "main.py",
        "README.md",
        "reference/00_master_reference_prompt.md",
    ):
        assert "1792x1024" not in (root / relative_path).read_text(encoding="utf-8")
