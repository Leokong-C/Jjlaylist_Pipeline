---
tags:
  - j-jlaylist
  - 아키텍처
  - 아카이브
up: "[[J_Jlaylist-MOC]]"
updated: 2026-11-25
---

# J_Jlaylist v1 자동화 구조 (아카이브)

일본 시티팝/로파이 BGM을 Mureka로 생성해 10곡 믹스·쇼츠로 자동 업로드하던 구조.

## 흐름
`mureka_generator.py` → `music/*.mp3` push → **pipeline.yml** → `mixer.py`(10곡 믹스) → `generator.py`(FFmpeg 렌더) → `metadata.py`(Claude) → `uploader.py` → 쇼츠 생성·업로드 → `update_pipeline.py`(상태 페이지)

## 주요 스크립트
| 파일 | 역할 |
| --- | --- |
| `mureka_generator.py` | Mureka 공식 API (`/v1/song/generate`, `/v1/song/query`) |
| `mixer.py` · `batch_mix.py` | 10곡 믹스 MP4 |
| `generator.py` | FFmpeg 렌더링 |
| `metadata.py` | Claude로 제목·설명·태그 |
| `thumnail_generator.py` · `thumbnail_auto*.py` · `thumbnail_v3_restore.py` | Pillow 썸네일 (v3 → v5.1 → v3 복원) |
| `seo_title_updater.py` · `batch_update_metadata.py` | 기존 영상 SEO 일괄 수정 |
| `analyzer.py` | YouTube Analytics + Claude 주간 분석, GitHub Issue 생성 |
| `shorts_generator.py` · `shorts_uploader.py` | 쇼츠 |
| `reels_exporter.py` · `blog_generator.py` | 미완성 |

## 워크플로 상태 (2026-11-25)
| 워크플로 | 상태 |
| --- | --- |
| J_Jlaylist Auto Pipeline | 활성 (MP3 push/수동일 때만 실행) |
| Metadata Daily Batch Update | **해제** |
| Thumbnail v3 Daily Restore | **해제** |
| Weekly Channel Analyzer | **해제** |

## 시크릿
`TOKEN_PICKLE_B64` · `ANTHROPIC_API_KEY` · `MAIL_USERNAME` · `MAIL_PASSWORD` · `MAIL_TO`

## 보존 자산
자동화 코드, 배경 이미지 1,555장, 음원 카탈로그, 만료 없는 OAuth 토큰(Production)
