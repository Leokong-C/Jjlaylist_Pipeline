---
tags:
  - j-jlaylist
  - 파이프라인
up: "[[J_Jlaylist-MOC]]"
status: 첫릴리스-승인대기
updated: 2026-12-12
---

# J_Jlaylist v2 — Studio 파이프라인

## 결정 (2026-11-25)
- 방향: **B안 세계관형 AI 아티스트** ([[밤하늘극장-벤치마크]] 참고)
- 보컬: **본인 목소리** — Mureka 보컬 레퍼런스(vocal_id)
- 음원 생성: **Mureka 공식 API** (v1도 Mureka). 비공식 계정 연동 서비스(useapi.net 등)는 쓰지 않음
- 업로드: 기존 **@J_Jlaylist 채널**, 업로드 전 **메일 승인**
- 범위: 자동화 구축 완료 (2026-12-02 dry-run 통과)

## 세계관 v1 — J_Jlaylist 극장 (2026-12-02, PR #80)
- 화자: **극장형 1인 뮤지컬** — 앨범 한 장 = 공연 한 편, 곡 = 장면 (서곡 → 1막 → 전환 → 클라이맥스 → 커튼콜). 모든 인물을 본인 목소리 하나로
- 사운드: 시네마틱 팝/뮤지컬 넘버 · 시티팝 · 어쿠스틱 발라드를 장면별로 섞음
- 가사 테마: 무대와 그 뒤 · 새벽의 일하는 사람 · 청춘의 불안과 위로
- 비주얼: 붉은 커튼 + 스포트라이트 하나 + 빈 객석, 앨범마다 같은 구도에 소품만 교체
- 이름: J_Jlaylist 유지 (시리즈명 J_Jlaylist 극장), 제목 `[J_Jlaylist 극장] {album} | FULL ALBUM`

## 흐름
```
bible.yaml → plan_release → generate_songs → ingest --pick → git push
 (사람)       Claude 기획      Mureka+내 목소리   (사람이 선택)     │
                                                                  ▼
                 GitHub Actions: 렌더 → 메일 승인 요청 → (승인) → 예약 업로드
```

| 단계 | 파일 | 사람이 할 일 |
| --- | --- | --- |
| 0 | `bible.yaml` | 세계관 작성 (최초 1회) |
| 0 | `generate_songs.py --upload-voice` | 15~30초 무반주 노래 녹음 등록 (최초 1회) |
| 1 | `plan_release.py --theme "…"` | `lyrics_sheet.md` 검토 |
| 2 | `generate_songs.py --slug` | — (곡당 후보 2개) |
| 3 | `ingest.py --pick "1a,2b,…"` | 후보 듣고 고르기 |
| 4 | `art/cover.png` | 커버 넣기 |
| 5 | `git push` | — |
| 6 | Actions `prepare` | 메일에서 *검토 · 승인하기* → **Approve and deploy** |
| 7 | Actions `publish` | YouTube Studio에서 공개 전 확인 |

## 업로드 규칙
- 비공개 + 예약 공개: 풀앨범 다음날 21:00 KST, 쇼츠는 그다음 날부터 하루 1개
- `containsSyntheticMedia=True` (AI 합성 콘텐츠 표시)
- 인증 채널 ID가 J_Jlaylist(`UCYuOzLTEVZX7frX-jqlmeMA`)가 아니면 중단
- 하루 6개 한도, 초과분은 매일 13:23 KST 이어서 (승인된 릴리스는 재승인 없음)
- 업로드 ID를 `plan.json`에 기록 → 중복 없음

## 남은 설정 (체크리스트)
- [x] GitHub Environments `youtube-publish` 승인자 설정 (dry-run에서 승인 대기 확인)
- [x] 진행 보고 Slack → 이메일 전환 (기존 MAIL_* 시크릿, PR #78 머지)
- [x] PR #77 머지 (2026-11-25)
- [ ] Mureka 문서에서 `files/upload`(purpose=vocal) · `vocal_id` 파라미터명 확인
- [x] Mureka API 잔액 확인 → $0, API 대신 **웹 구독 크레딧**으로 생성 (2026-12-07)
- [ ] 목소리 녹음 · 등록
- [x] `bible.yaml` 세계관 v1 작성 (PR #80)
- [x] dry-run 통과 (2026-12-02): 렌더 → 승인 메일 → 승인 → 채널 인증(J_Jlaylist) → 업로드 리허설 3건

## 웹 생성 방식 (2026-12-12~)
- Claude가 인앱 브라우저로 Mureka 웹 커스텀 탭에 제목·스타일·가사 입력 → V9.5, 같은 보컬 → 곡당 후보 2개(30골드)
- 받은 파일을 `inbox/<slug>/candidates/NN_a|b.mp3`로 두고 `ingest.py --pick`

## 의도적으로 수동으로 둔 것
후보곡 선택(사람이 만든 작품의 근거) · 커버 · 음원 유통(DistroKid 등 API 없음)
