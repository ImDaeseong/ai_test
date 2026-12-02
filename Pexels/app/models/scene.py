from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


Orientation = Literal["portrait", "landscape", "square"]


class VisualSearchDNA(BaseModel):
    """Keep stock-search era, color, optics, movement, and texture consistent across scenes."""

    era: str = Field(min_length=1)
    palette: str = Field(min_length=1)
    lens: str = Field(min_length=1)
    lighting: str = Field(min_length=1)
    motion: str = Field(min_length=1)
    texture: str = Field(min_length=1)
    search_anchors: list[str] = Field(min_length=2, max_length=3)

    @field_validator("era", "palette", "lens", "lighting", "motion", "texture")
    @classmethod
    def strip_rule(cls, value: str) -> str:
        """Reject blank continuity rules after trimming provider output."""
        value = value.strip()
        if not value:
            raise ValueError("visual search DNA rules must not be blank")
        return value

    @field_validator("search_anchors")
    @classmethod
    def clean_anchors(cls, values: list[str]) -> list[str]:
        """Keep two or three distinct, searchable English anchor phrases."""
        cleaned = [value.strip() for value in values if value.strip()]
        if len(cleaned) != len(values) or len({value.casefold() for value in cleaned}) != len(cleaned):
            raise ValueError("visual search anchors must be non-empty and distinct")
        return cleaned


class Scene(BaseModel):
    """Describe one stock-footage scene and its optional project-wide visual contract."""

    scene: str = Field(min_length=1)
    scene_ko: Optional[str] = None
    search_keywords: str = Field(min_length=1)
    mood: str = Field(min_length=1)
    camera: str = Field(min_length=1)
    orientation: Orientation = "portrait"
    duration: float = Field(gt=0, le=60)
    visual_dna: Optional[VisualSearchDNA] = None

    @field_validator("scene", "search_keywords", "mood", "camera")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class SceneWithVideo(Scene):
    video_id: Optional[int] = None
    video_file: Optional[str] = None
    processed_file: Optional[str] = None
