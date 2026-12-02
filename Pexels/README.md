# AI Pexels Video Generator

Local automation tool that turns files in `data/` into stock-footage music videos using Gemini, Pexels, and FFmpeg.

## Quick Start

Double-click:

```bat
run.bat
```

It creates both final videos and opens a browser report:

- `output/final_landscape.mp4`: regular YouTube landscape video, 1920x1080, 16:9
- `output/final_shorts.mp4`: YouTube Shorts portrait video, 1080x1920, 9:16
- `output/index.html`: preview page for both videos and scene-level clips

## Data

Put files in `data/`:

- Lyrics/script: `.lrc`, `.srt`, `.txt`
- Audio: `.wav`, `.mp3`, `.m4a`, `.aac`
- Subtitle track: `.srt`

The final video duration is matched to the music duration.

## Environment

Copy `.env.example` to `.env` and set:

```env
GEMINI_API_KEY=...
PEXELS_API_KEY=...
```

FFmpeg must be installed and available in `PATH`.

Gemini scene planning uses JSON structured output and treats lyrics/script text as
untrusted source material rather than instructions. The default stable model is
`gemini-3.5-flash-lite`; set `GEMINI_MODEL` to test another stable model before changing
the project baseline. Only timeouts, transport failures, HTTP 429, and HTTP 5xx
responses are retried. Provider response bodies and API keys are not surfaced in
saved project errors.

## Visual search DNA

Gemini now defines one Visual search DNA before it plans individual scenes. The
shared contract records era, palette, lens language, lighting, camera motion,
surface texture, and two or three short English search anchors. Each Pexels query
keeps the scene subject first and appends those anchors, so changing locations or
actions does not discard the video's overall photographic grammar.

If the precise DNA query returns no clips, the search relaxes in bounded steps:
first to the original scene keywords and then to their first two terms. Empty
results are still not cached. This improves continuity without turning decorative
style words into a hard failure.

This project selects existing stock footage; it does not create exclusive imagery
or guarantee that clips share the same camera, color grade, era, people, or rights
status. Review the downloaded sequence, replace visibly inconsistent clips, apply
one final color grade in editing, and confirm the Pexels license for the intended
release. The search DNA is a consistency aid, not proof of originality.

Current Gemini model reference: https://ai.google.dev/gemini-api/docs/models

## Developer Tools

```bat
dev_tools.bat
```

Use it to run tests, validate data, generate without opening the browser, or clean generated cache files.

## Bug Fixes (2026-05-20)

| # | 파일 | 수정 내용 |
|---|------|-----------|
| 1 | `pexels_service.py` | Pexels API URL `/v1/` 경로 누락 수정 (공식 엔드포인트) |
| 2 | `ffmpeg_service.py` | `export_youtube_mp4`에서 이미 인코딩된 영상을 재인코딩하던 이중 인코딩 제거 → `-c:v copy` 적용으로 화질 손실 없이 속도 개선 |
| 3 | `ffmpeg_service.py` | GOP 크기 `-g 15` → `-g 60` 수정 (YouTube 권장 2초 키프레임 간격, 30fps 기준) |
| 4 | `pexels_service.py` | 빈 검색 결과(`videos: []`)가 캐시에 저장되어 이후 실행마다 불필요한 폴백 API 호출이 반복되던 버그 수정 |
| 5 | `pexels_service.py` | `per_page` 10 → 15 (Pexels 공식 기본값, 스코어링 후보 풀 확대) |
| 6 | `ffmpeg_service.py` | vf 필터의 `format=yuv420p`와 `-r 30` 중복 지정 제거 |
| 7 | `ffmpeg_service.py` | MP3 파일에 내장된 앨범아트(video stream)를 `.m4a` 컨테이너에 쓰려다 실패하던 버그 수정 → `trim_audio`에 `-vn` 플래그 추가 |


## 개선 이력 (2026-06-02)

### 버그 수정
| 파일 | 내용 |
|---|---|
| app/services/ffmpeg_service.py:77 | trim_scene subprocess 인코딩 미지정 수정 (encoding='utf-8', errors='replace' 추가) |
| app/services/ffmpeg_service.py:104 | concat 1차 실패 시 오류 정보가 소실되던 문제 수정 — logger.warning으로 stderr 기록 후 재시도 |
| app/services/ffmpeg_service.py:1 | import logging 및 logger = logging.getLogger(__name__) 추가 |

### 테스트
- `python -B -m pytest tests -q`로 현재 회귀 검사를 실행한다.
