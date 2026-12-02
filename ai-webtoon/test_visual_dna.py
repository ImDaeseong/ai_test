"""Guard webtoon style presets against generic image-model convergence."""

import json
from pathlib import Path


STYLES_PATH = Path(__file__).parent / "configs" / "webtoon_styles.json"


def test_style_anchors_have_unique_material_fingerprints_and_anti_defaults():
    styles = json.loads(STYLES_PATH.read_text(encoding="utf-8"))["styles"]
    expected_materials = {
        "cute_manhwa": "matte newsprint",
        "cute_action": "concert-flyer screen print",
        "cute_pop": "die-cut vinyl sticker collage",
        "cute_emotional": "soft gouache on deckled cotton paper",
        "cute_dramatic": "black linocut",
        "telephone-signal-pop": "translucent vellum collage",
    }

    assert set(styles) == set(expected_materials)
    anchors = []
    for style_name, material in expected_materials.items():
        anchor = styles[style_name]["prompt_anchor"]
        anchors.append(anchor)
        assert material in anchor
        assert "no generic 35mm film look" in anchor
        assert "no centered hero portrait" in anchor

    assert len(anchors) == len(set(anchors))
