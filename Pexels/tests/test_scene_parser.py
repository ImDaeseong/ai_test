import pytest

from app.services.gemini_service import parse_scenes_json


def test_parse_valid_scene_json():
    scenes = parse_scenes_json(
        """
        [
          {
            "scene": "rainy neon city street",
            "search_keywords": "rainy neon city",
            "mood": "lonely",
            "camera": "slow tracking",
            "orientation": "portrait",
            "duration": 5
          }
        ]
        """
    )
    assert len(scenes) == 1
    assert scenes[0].orientation == "portrait"


def test_parse_applies_one_visual_dna_to_every_scene():
    scenes = parse_scenes_json(
        """
        {
          "visual_dna": {
            "era": "late 1990s",
            "palette": "muted amber and petrol blue",
            "lens": "35mm documentary lens",
            "lighting": "soft overcast daylight",
            "motion": "slow handheld drift",
            "texture": "subtle 16mm grain",
            "search_anchors": ["vintage film", "soft natural light"]
          },
          "scenes": [
            {"scene":"street","scene_ko":"거리","search_keywords":"person walking city","mood":"calm","camera":"wide","orientation":"landscape","duration":5},
            {"scene":"window","scene_ko":"창문","search_keywords":"rain window closeup","mood":"calm","camera":"closeup","orientation":"landscape","duration":5}
          ]
        }
        """
    )

    assert len(scenes) == 2
    assert scenes[0].visual_dna == scenes[1].visual_dna
    assert scenes[0].visual_dna.search_anchors == ["vintage film", "soft natural light"]


def test_parse_rejects_invalid_json():
    with pytest.raises(ValueError):
        parse_scenes_json("not json")


def test_parse_rejects_empty_array():
    with pytest.raises(ValueError):
        parse_scenes_json("[]")
