# J_Jlaylist v1 아카이브 목록 (이전 PC → 구글 드라이브)

- 위치: 구글 드라이브 `J_Jlaylist 아카이브 / 01_v1_음원 / _다른PC_미분류` (폴더 ID `1jQBNKQyMf9Dg-PvLoaGkmx_0w3VImG8b`)
- 업로드: 2026-12-25, 성주가 직접 업로드 / 목록 작성: Claude (드라이브 검색 결과 기준)
- 내용: v1(시티팝·로파이 자동화 채널, 2026년 4~9월) 프로젝트 폴더 전체

## 한눈에 보기

| 구분 | 위치 | 개수 | 용량 | 비고 |
|---|---|---|---|---|
| 원본 음원 | `music/` | mp3 101 | 0.6GB | Mureka 다운로드 원본 |
| 처리 음원 | `music/processed/` | mp3 394 | 3.1GB | 곡당 2개 버전, 정리된 음원 |
| Pond5용 | `music/pond5_wav/` | wav 63 | 1.9GB | Pond5 등록용 변환본 |
| 믹스 영상 | `output/`, `output/mixes/` | mp4 84 | 19.6GB | 30~40분 믹스 완성본 |
| 숏츠 영상 | `output/shorts/` | mp4 71 | 0.2GB | 시티팝 숏츠 |
| 썸네일 배경 | `thumbnails/backgrounds/*` | jpg 774+ | – | cafe_rain 316, midnight_drive 198, melancholy 100, dawn_morning 80, night_drive 80, neon_city(미집계) |
| 썸네일 결과 | `thumbnails/output_v3/` 외 | jpg 64+ | – | output, output_v2, backup_v51 미집계 |
| 강의 영상 | `edu_pipeline/output/` | mp4 7 | – | AutoDock Vina 입문 (Sungjoo in Silico 시험작) |
| 코드 | 루트 | py 약 80 | – | generator·mixer·uploader·thumbnail·SEO·Pond5·blog 스크립트 |
| 기록 | `logs/`, `weekly_reports/`, `backup_metadata/`, `*.json` | – | – | 업로드·메타데이터·SEO 로그 |
| 기타 | `Idea/`, `assets/`, `output/blog_posts/naver/`, `output/reels/`, `.github/workflows/` | – | – | |

이미지·영상은 드라이브 검색이 한 번에 1,000개까지만 돌려줘서 일부 폴더가 빠졌어요(실제로는 더 많음).

## 기존 아카이브와 겹치는 정도

- 음원 mp3 495개 = 곡 241개(대부분 2개 버전). `01_v1_음원/Mureka_전체`의 카탈로그(`mureka_catalog_504.json`, 504개)와 곡 이름으로 대조하면 **239곡이 이미 들어 있음**.
- 남은 2곡(Neon S.O.S. / ネオンのSOS, Coffee then / コーヒーその先)도 기호 표기 차이로 보임 → **새로 건진 곡은 사실상 없음**.
- 그래서 음원은 백업이 하나 더 생긴 것이고, 이 폴더에만 있는 건 처리본(`processed`)·Pond5 wav·믹스/숏츠 영상·배경 이미지·코드·로그.

## 보안 정리 (성주 직접)

다음 파일은 키·토큰이라 드라이브에서 삭제(휴지통 비우기까지) 필요. 비공개 상태이지만 평문 보관은 위험. Claude 커넥터 권한으로는 삭제 불가.

- `.env`, `claude_api_key.txt`, `client_secret.json`, `token.pickle`, `token_old.pickle.bak`
- `claude_api_key.txt`의 키가 아직 유효하면 Anthropic 콘솔에서 폐기·재발급.

## 다시 쓸 만한 것

- **배경 이미지 풀**(약 1,500장, 무드별 폴더): 날씨 로파이 숏츠 배경이나 시험용으로 재활용 가능. 다만 시티팝 톤이라 지금 브랜드(남색·창가 책상)와는 결이 다름.
- **Pond5 wav 63개 + `pond5_metadata.json`**: 스톡 음원 판매를 다시 시도한다면 그대로 사용 가능.
- **v1 코드·로그**: 전자책 원고의 "1차 실패 사례" 근거 자료(업로드 로그, SEO 로그, 주간 분석 결과).
- **AutoDock 강의 영상**: Sungjoo in Silico를 다시 시작할 때 참고용.
