# records — J_Jlaylist 기록 원본

이 폴더의 MD 파일이 **모든 기록의 원본**이다. 여기를 고치면:

| 대상 | 방식 |
| --- | --- |
| GitHub | 커밋이 곧 기록 (이력 보존) |
| 노션 | `main`에 push되면 Actions(`records_sync.yml`)가 노션 페이지를 자동 갱신 |
| 옵시디언 | `python tools/sync_obsidian.py "<볼트 경로>" --pull` (작업 스케줄러 등록 시 자동) |

- 시작점: [J_Jlaylist-MOC](J_Jlaylist-MOC.md)
- 새 기록은 같은 형식(frontmatter + `[[위키링크]]`)으로 이 폴더에 추가
- 노션 쪽에서 고친 내용은 다음 동기화 때 덮어써지므로, 수정은 항상 여기서
