"""
log_release.py — studio/releases/*/plan.json → records/J_Jlaylist-릴리스-기록.md

릴리스마다 한 섹션을 만들고, plan.json이 바뀌면(업로드 ID·공개일 추가 등) 그 섹션만 다시 쓴다.
전자책 원고 9장과 작업로그의 사례 자료가 된다. 표준 라이브러리만 사용.

  python tools/log_release.py          # 변경분 반영
"""
import json, re, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REL = ROOT / "studio" / "releases"
OUT = ROOT / "records" / "J_Jlaylist-릴리스-기록.md"
HEAD = """---
tags:
  - j-jlaylist
  - 릴리스
  - 전자책
up: "[[J_Jlaylist-MOC]]"
updated: {today}
---

# 릴리스 기록 (자동 생성)

> `tools/log_release.py`가 `studio/releases/*/plan.json`에서 만든다. 손으로 고치지 말고 plan.json을 고칠 것.
> 전자책 원고 9장([[J_Jlaylist-전자책-원고]])의 사례 자료.
"""


def mmss(sec):
    if not sec:
        return "—"
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def section(slug, p):
    tracks = p.get("tracks", [])
    total = sum(t.get("duration") or 0 for t in tracks)
    created = (p.get("created") or "")[:10]
    yt = p.get("youtube") or {}
    lines = [f"## {p.get('album_title', slug)}  `{slug}`", ""]
    lines += [f"- 기획일: {created or '—'} · 곡 수: {len(tracks)} · 총 길이: {mmss(total)}"]
    if p.get("album_title_en"):
        lines.append(f"- 영문: {p['album_title_en']}")
    if p.get("concept"):
        lines.append(f"- 콘셉트: {p['concept']}")
    vid = yt.get("album")
    if vid and not str(vid).startswith("DRYRUN"):
        when = (yt.get("album_at") or "")[:16].replace("T", " ")
        lines.append(f"- 풀앨범: https://youtu.be/{vid} {('(공개 ' + when + ')') if when else ''}")
    lines += ["", "| # | 역할 | 제목 | BPM | 선택 | 길이 | 쇼츠 |", "| ---: | --- | --- | ---: | --- | ---: | --- |"]
    for t in tracks:
        sid = yt.get(f"short_{t.get('no')}") or ""
        sid = "" if str(sid).startswith("DRYRUN") else sid
        lines.append(f"| {t.get('no')} | {t.get('role', '')} | {t.get('title', '')} | {t.get('bpm', '')} | "
                     f"{t.get('take', '—')} | {mmss(t.get('duration'))} | {('https://youtu.be/' + sid) if sid else '—'} |")
    lines.append("")
    return "\n".join(lines)


def main():
    plans = sorted(REL.glob("*/plan.json"), key=lambda f: json.loads(f.read_text(encoding="utf-8")).get("created", ""), reverse=True)
    body = [section(f.parent.name, json.loads(f.read_text(encoding="utf-8"))) for f in plans]
    today = dt.date.today().isoformat()
    text = HEAD.format(today=today) + "\n" + ("\n".join(body) if body else "_아직 릴리스 없음_\n")
    old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    norm = lambda s: re.sub(r"updated: .*", "", s)
    if norm(old) == norm(text):
        print("변경 없음")
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"✅ {OUT.name} 갱신 ({len(body)}개 릴리스)")


if __name__ == "__main__":
    main()
