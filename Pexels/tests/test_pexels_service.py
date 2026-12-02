from pathlib import Path

from app.models.scene import Scene, VisualSearchDNA
from app.services.pexels_service import PexelsService, build_search_query, score_video, select_best_file


def test_select_best_file_prefers_resolution():
    video = {
        "video_files": [
            {"file_type": "video/mp4", "width": 640, "height": 360, "link": "a"},
            {"file_type": "video/mp4", "width": 1920, "height": 1080, "link": "b"},
        ]
    }
    assert select_best_file(video)["link"] == "b"


def test_score_video_rewards_matching_orientation():
    scene = Scene(
        scene="person walking",
        search_keywords="walking city",
        mood="quiet",
        camera="tracking",
        orientation="portrait",
        duration=5,
    )
    portrait = {"width": 1080, "height": 1920, "duration": 5}
    landscape = {"width": 1920, "height": 1080, "duration": 5}
    assert score_video(portrait, scene) > score_video(landscape, scene)


def test_empty_results_are_not_cached(tmp_path: Path, monkeypatch):
    """빈 검색 결과는 캐시에 저장되지 않아야 한다."""
    empty_response = {"videos": []}
    scene = Scene(scene="test", search_keywords="city", mood="calm", camera="wide", orientation="landscape", duration=5)

    cache_path = tmp_path / "pexels_landscape_city.json"
    service = PexelsService(api_key="test-key")

    monkeypatch.setattr(service, "_cache_file", lambda _: cache_path)
    monkeypatch.setattr(service, "_search", lambda *_: empty_response)

    try:
        service.search_best_video(scene)
    except RuntimeError:
        pass

    assert not cache_path.exists(), "빈 결과가 캐시에 저장되면 안 됨"


def test_score_video_rewards_landscape_orientation():
    scene = Scene(
        scene="wide city",
        search_keywords="wide city",
        mood="open",
        camera="wide",
        orientation="landscape",
        duration=5,
    )
    portrait = {"width": 1080, "height": 1920, "duration": 5}
    landscape = {"width": 1920, "height": 1080, "duration": 5}
    assert score_video(landscape, scene) > score_video(portrait, scene)


def test_search_uses_shared_visual_dna_then_relaxes_to_scene_subject(tmp_path: Path, monkeypatch):
    scene = Scene(
        scene="person walking through a city",
        search_keywords="person walking city",
        mood="quiet",
        camera="wide",
        orientation="landscape",
        duration=5,
        visual_dna=VisualSearchDNA(
            era="late 1990s",
            palette="muted amber and petrol blue",
            lens="35mm documentary lens",
            lighting="soft overcast daylight",
            motion="slow handheld drift",
            texture="subtle 16mm grain",
            search_anchors=["vintage film", "soft natural light"],
        ),
    )
    service = PexelsService(api_key="test-key")
    calls = []

    def fake_search(query, orientation):
        calls.append((query, orientation))
        if len(calls) == 1:
            return {"videos": []}
        return {"videos": [{"id": 7, "width": 1920, "height": 1080, "duration": 5}]}

    monkeypatch.setattr(service, "_cache_file", lambda _: tmp_path / "query.json")
    monkeypatch.setattr(service, "_search", fake_search)

    result = service.search_best_video(scene)

    assert build_search_query(scene) == "person walking city vintage film soft natural light"
    assert calls == [
        ("person walking city vintage film soft natural light", "landscape"),
        ("person walking city", "landscape"),
    ]
    assert result["id"] == 7
