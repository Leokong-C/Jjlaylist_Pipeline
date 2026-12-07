---
tags:
  - j-jlaylist
  - 교훈
up: "[[J_Jlaylist-MOC]]"
updated: 2026-11-25
---

# J_Jlaylist 교훈 — 다시 만들 때 먼저 읽을 것

## 전략
- **자동화 성공 ≠ 사업 성공.** 파이프라인은 완벽했지만 아무도 듣지 않았다.
- YouTube의 inauthentic content 정책은 *대량 생성 AI 오디오 + 스톡 비주얼*을 정확히 겨냥한다 — v1이 그 패턴이었다.
- Pond5 · AudioJungle · Artlist · Epidemic Sound 등 주요 스톡 플랫폼은 AI 음악을 금지한다 (Pond5 등록 계획 폐기).
- 반복 패턴: 트렌드에 끌림 → 기술 도전 → 시장 실패 → 흥미 하락. **콘셉트 검증을 코드보다 먼저.**
- 쇼츠가 롱폼보다 나았다.
- 팔리는 건 음악이 아니라 **세계관과 사람** → [[밤하늘극장-벤치마크]]

## 기술
- OAuth 토큰은 Testing 모드에서 7일 후 만료 — Production 전환 필수.
- GitHub Actions: **Re-run은 이전 커밋을 실행**한다. 코드 수정 후엔 Run workflow.
- 모델명은 deprecate된다 — 한 곳(환경변수)에서만 관리.
- Windows CMD: `findstr` 대신 PowerShell `Select-String`/Python, 여러 줄 `python -c` 불가 → `.py` 파일, 파일명 대소문자로 Git 스테이징 실패 주의.
- `batch_log.json`은 list일 수도 dict일 수도 → `isinstance` 체크.
- YouTube API: `channels().list()` → `playlistItems().list()` (search mine=True 쓰지 말 것). 쿼터 10,000/일, 업로드 1,600 → **하루 최대 6개**. 이미 공개된 영상 재예약은 `invalidPublishAt`.
- 사람이 안 보는 채널에 매일 도는 Claude API 워크플로는 비용만 쓴다 → 상태 점검 시 같이 끌 것.
