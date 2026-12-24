#!/usr/bin/env python3
"""
주간 채널 리포트 (매주 월요일 아침 메일)

- v2(2026-12-01 이후) 공개 영상의 조회수·좋아요, 채널 구독자·총 조회수
- 지난주 스냅샷(records/weekly_stats.json)과 비교해 증감 표시
- 판단 기준: 숏츠 평균 조회수가 0에서 벗어나는지 (2026년 2월 채널 판단용)
"""
import json, datetime as dt
from pathlib import Path
import publish, notify

ROOT = Path(__file__).resolve().parent
SNAP = ROOT.parent / "records" / "weekly_stats.json"
CUTOFF = "2026-12-01T00:00:00Z"


def fetch(yt):
    ch = yt.channels().list(part="statistics,contentDetails", mine=True).execute()["items"][0]
    up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        tok = r.get("nextPageToken")
        if not tok:
            break
    vids = []
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,status,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()
        vids += r["items"]
    out = []
    for v in vids:
        s, st = v["snippet"], v["status"]
        if s["publishedAt"] < CUTOFF or st["privacyStatus"] != "public":
            continue
        import re
        m = re.match(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", v["contentDetails"]["duration"])
        secs = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
        out.append({"id": v["id"], "title": s["title"], "date": s["publishedAt"][:10],
                    "short": secs <= 180,
                    "views": int(v["statistics"].get("viewCount", 0)),
                    "likes": int(v["statistics"].get("likeCount", 0))})
    st = ch["statistics"]
    return {"at": dt.date.today().isoformat(), "subs": int(st.get("subscriberCount", 0)),
            "total_views": int(st.get("viewCount", 0)), "videos": out}


def main():
    yt = publish.youtube()
    now = fetch(yt)
    hist = json.loads(SNAP.read_text(encoding="utf-8")) if SNAP.exists() else []
    prev = hist[-1] if hist else None
    pv = {v["id"]: v["views"] for v in (prev or {}).get("videos", [])}

    shorts = [v for v in now["videos"] if v["short"]]
    albums = [v for v in now["videos"] if not v["short"]]
    avg = lambda xs: round(sum(x["views"] for x in xs) / len(xs), 1) if xs else 0
    d = lambda a, b: f"{a - b:+d}" if prev else "–"

    rows = "".join(
        f"<tr><td>{v['date']}</td><td>{'숏츠' if v['short'] else '앨범'}</td><td>{v['title'][:46]}</td>"
        f"<td align=right>{v['views']}</td><td align=right>{(v['views'] - pv[v['id']]) if v['id'] in pv else '신규'}</td></tr>"
        for v in sorted(now["videos"], key=lambda x: x["date"], reverse=True))
    signal = "🟢 노출이 풀리는 신호" if avg(shorts) >= 10 else ("🟡 조금씩 움직임" if avg(shorts) > 0 else "🔴 아직 0 — 노출 막힘 지속")
    html = f"""
<h2>J_Jlaylist 주간 리포트 · {now['at']}</h2>
<p><b>{signal}</b> (숏츠 평균 {avg(shorts)}회 · 앨범 평균 {avg(albums)}회)</p>
<ul>
<li>구독자 {now['subs']}명 ({d(now['subs'], prev['subs']) if prev else '–'})</li>
<li>채널 총 조회수 {now['total_views']}회 ({d(now['total_views'], prev['total_views']) if prev else '–'})</li>
<li>v2 공개 영상 {len(now['videos'])}개 (앨범 {len(albums)} · 숏츠 {len(shorts)})</li>
</ul>
<table border=1 cellpadding=4 cellspacing=0 style="border-collapse:collapse;font-size:13px">
<tr><th>공개일</th><th>종류</th><th>제목</th><th>조회수</th><th>지난주 대비</th></tr>{rows}</table>
<p style="color:#888">판단 기준: 2026년 2월까지 숏츠 평균이 계속 0이면 새 채널 이전을 다시 검토.<br>
노출수·클릭률은 YouTube 스튜디오 → 분석에서 확인.</p>"""
    notify.send(f"[J_Jlaylist] 주간 리포트 {now['at']} · 숏츠 평균 {avg(shorts)}회", html)
    hist.append(now)
    SNAP.parent.mkdir(exist_ok=True)
    SNAP.write_text(json.dumps(hist[-30:], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"::RESULT::SENT shorts_avg={avg(shorts)} albums_avg={avg(albums)}")


if __name__ == "__main__":
    main()
