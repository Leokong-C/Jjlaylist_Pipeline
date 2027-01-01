#!/usr/bin/env python3
"""
@J_Jlaylist 채널 정리 (v1 → v2 전환)

- v1(시티팝 믹스 시절) 공개 영상을 '비공개'로 전환한다. 삭제하지 않는다.
- v2(studio/releases/*/plan.json 에 기록된 영상, 2026-12-01 이후 게시분, 예약 영상)는 건드리지 않는다.
- 바뀐 영상 목록은 records/channel_cleanup_log.json 에 남겨 --revert 로 되돌릴 수 있다.
- --branding: 채널 설명 교체 + (studio/branding/banner.jpg 가 있으면) 배너 교체.
- --thumbs slug1,slug2: 해당 릴리스 앨범 썸네일을 art/thumbnail.jpg 로 교체.

사용:
  python channel_cleanup.py                 # dry-run (목록만)
  python channel_cleanup.py --apply         # 실제 비공개 전환
  python channel_cleanup.py --revert        # 로그에 있는 영상을 다시 공개
  python channel_cleanup.py --branding      # 설명·배너 교체
"""
import argparse
import re, json, glob, datetime as dt
from pathlib import Path
import publish

ROOT = Path(__file__).resolve().parent
LOG = ROOT.parent / "records" / "channel_cleanup_log.json"
CUTOFF = "2026-12-01T00:00:00Z"

DESCRIPTION = """Seoul Weather Lofi — 1-hour study & work playlists made from Seoul's real weather on the day (no lyrics)

☁️ Cloudy days, ❄️ snowy nights, ⛅ evenings when the clouds clear… Each playlist's music and art are planned from the forecast for its publish day.
🎧 1 hour · about 20 instrumental lofi / chillhop tracks
🌙 New playlist at 9 PM KST · Shorts every day
Music: generated with Mureka, then curated and mastered by a human / Art: AI-generated, edited

——— 한국어 ———
오늘의 날씨 로파이 — 그날 서울의 실제 날씨로 만드는 1시간 공부·작업 플레이리스트 (가사 없음)

☁️ 흐린 날, ❄️ 눈 오는 밤, ⛅ 구름이 걷힌 저녁… 공개되는 날의 예보를 보고 곡과 그림을 준비합니다.
🎧 1시간 · 약 20곡 · 가사 없는 로파이 / 칠합
🌙 공개: 저녁 9시 (KST)

J_Jlaylist 극장 — 한 사람의 이야기를 따라가는 짧은 앨범 시리즈도 가끔 올라옵니다.

음악: Mureka로 생성 후 직접 선곡·마스터링 / 그림: AI 생성 후 편집
문의: 채널 정보의 이메일"""


def keep_ids():
    ids = set()
    for f in glob.glob(str(ROOT / "releases" / "*" / "plan.json")):
        p = json.load(open(f, encoding="utf-8"))
        ids.update(v for k, v in (p.get("youtube") or {}).items() if not k.endswith("_at") and isinstance(v, str))
    return ids


def all_videos(yt):
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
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
        r = yt.videos().list(part="snippet,status", id=",".join(ids[i:i + 50])).execute()
        vids += r["items"]
    return vids


def set_privacy(yt, v, privacy):
    st = v["status"]
    body = {"id": v["id"], "status": {
        "privacyStatus": privacy,
        "embeddable": st.get("embeddable", True),
        "license": st.get("license", "youtube"),
        "publicStatsViewable": st.get("publicStatsViewable", True),
        "selfDeclaredMadeForKids": st.get("madeForKids", False),
    }}
    yt.videos().update(part="status", body=body).execute()


def cleanup(yt, apply):
    keep = keep_ids()
    vids = all_videos(yt)
    targets = []
    for v in vids:
        s, st = v["snippet"], v["status"]
        if v["id"] in keep or st.get("publishAt") or s["publishedAt"] >= CUTOFF:
            continue
        if st["privacyStatus"] != "public":
            continue
        targets.append(v)
    print(f"전체 {len(vids)}개 · 보존 {len(vids) - len(targets)}개 · 비공개 전환 대상 {len(targets)}개")
    for v in targets:
        print(f"  - {v['snippet']['publishedAt'][:10]} {v['id']} {v['snippet']['title'][:60]}")
    kept = [v for v in vids if v not in targets]
    print("\n보존 목록:")
    for v in kept:
        print(f"  = {v['snippet']['publishedAt'][:10]} {v['id']} [{v['status']['privacyStatus']}] {v['snippet']['title'][:60]}")
    if not apply:
        print("\n::RESULT::DRY_RUN")
        return
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    done = 0
    for v in targets:
        try:
            set_privacy(yt, v, "private")
            log.append({"id": v["id"], "title": v["snippet"]["title"], "from": "public",
                        "to": "private", "at": dt.datetime.utcnow().isoformat() + "Z"})
            done += 1
        except Exception as e:  # quota 등
            print(f"  ⚠️ {v['id']} 실패: {e}")
            break
    LOG.parent.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n✅ 비공개 전환 {done}/{len(targets)}개 (로그: records/channel_cleanup_log.json)")
    print(f"::RESULT::PRIVATE_{done}_OF_{len(targets)}")


def revert(yt):
    log = json.loads(LOG.read_text(encoding="utf-8"))
    ids = [e["id"] for e in log if e["to"] == "private"]
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet,status", id=",".join(ids[i:i + 50])).execute()["items"]:
            set_privacy(yt, v, "public")
            print(f"  ↩ {v['id']} {v['snippet']['title'][:60]}")
    print("::RESULT::REVERTED")


def thumbs(yt, slugs):
    from googleapiclient.http import MediaFileUpload
    for slug in slugs:
        d = ROOT / "releases" / slug
        p = json.load(open(d / "plan.json", encoding="utf-8"))
        vid = (p.get("youtube") or {}).get("album")
        th = d / "art" / "thumbnail.jpg"
        if vid and th.exists():
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(th), mimetype="image/jpeg")).execute()
            print(f"🖼 {slug} → {vid} 썸네일 교체")
    print("::RESULT::THUMBS_DONE")


def reschedule(yt, apply):
    """예약된(아직 공개 전) 쇼츠를 하루 1개로 다시 배치. 순서는 현재 예정일 → 릴리스 → 곡 번호."""
    import publish as P
    now = dt.datetime.now(P.KST)
    pend, fixed = [], set()
    for slug, p in P.all_plans():
        log = p.get("youtube", {})
        for i, t in enumerate(P.short_tracks(p), 1):
            vid = log.get(f"short_{t['no']}")
            w = P.short_when(p, t, i)
            if not vid or not w:
                continue
            if w <= now + dt.timedelta(hours=3):
                fixed.add(w.astimezone(P.KST).date()); continue
            pend.append((w, slug, t["no"], vid))
    # 겹치는 날은 더 최근 릴리스 쇼츠를 남기고, 밀린 쇼츠는 원래 날짜 이후 첫 빈 날로 (이동 최소화)
    pend.sort(key=lambda x: (x[0].astimezone(P.KST).date(), x[1]), reverse=False)
    taken, keep, defer = set(fixed), [], []
    byday = {}
    for it in pend:
        byday.setdefault(it[0].astimezone(P.KST).date(), []).append(it)
    for day in sorted(byday):
        items = sorted(byday[day], key=lambda x: x[1], reverse=True)   # slug(날짜) 최신 우선
        if day in taken:
            defer += items; continue
        keep.append((items[0], items[0][0])); taken.add(day); defer += items[1:]
    moves = list(keep)
    for it in sorted(defer):
        d0 = it[0].astimezone(P.KST)
        nw = P.free_slot(d0 - dt.timedelta(days=1), taken); taken.add(nw.date())
        moves.append((it, nw))
    plan_cache = {}
    for (w, slug, no, vid), nw in sorted(moves, key=lambda m: m[1]):
        nw = nw.astimezone(P.KST)
        moved = nw.date() != w.astimezone(P.KST).date()
        print(f"  {'→' if moved else '='} {slug[:38]:38s} #{no:02d}  {w:%m/%d} → {nw:%m/%d}")
        if moved and apply:
            v = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
            yt.videos().update(part="status", body={"id": vid, "status": {
                "privacyStatus": "private", "publishAt": nw.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "embeddable": v.get("embeddable", True), "license": v.get("license", "youtube"),
                "publicStatsViewable": v.get("publicStatsViewable", True),
                "selfDeclaredMadeForKids": v.get("madeForKids", False), "containsSyntheticMedia": True}}).execute()
        p = plan_cache.setdefault(slug, json.loads((ROOT / "releases" / slug / "plan.json").read_text(encoding="utf-8")))
        p["youtube"][f"short_{no}_at"] = nw.replace(hour=P.PUBLISH_HOUR, minute=0, second=0, microsecond=0).isoformat()
    if apply:
        for slug, p in plan_cache.items():
            (ROOT / "releases" / slug / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"::RESULT::RESCHEDULED_{len(pend)}{'' if apply else '_DRY'}")


def localize(yt, apply, only=None):
    """예약(공개 전) 영상 제목·설명을 영어 기본 + 한국어 번역으로, 앨범 썸네일은 영어판으로 교체."""
    import i18n, publish as P
    now = dt.datetime.now(P.KST) - dt.timedelta(days=2)   # 막 공개된 4호도 포함
    jobs = []
    for slug, p in P.all_plans():
        if only and slug not in only:
            continue
        log = p.get("youtube", {})
        if p.get("youtube_title_en") and log.get("album") and log.get("album_at") and dt.datetime.fromisoformat(log["album_at"]) > now:
            jobs.append((slug, p, None, log["album"]))
        for t in p.get("tracks", []):
            vid, at = log.get(f"short_{t['no']}"), log.get(f"short_{t['no']}_at")
            if vid and at and t.get("hook_line_en") and dt.datetime.fromisoformat(at) > now:
                jobs.append((slug, p, t, vid))
    n, failed = 0, []
    for slug, p, t, vid in jobs:
        v = yt.videos().list(part="snippet,localizations", id=vid).execute()["items"]
        if not v:
            print(f"  ⚠️ {vid} 없음"); continue
        sn = v[0]["snippet"]
        ko_t, ko_d = sn["title"], sn.get("description", "")
        if sn.get("defaultLanguage") == "en":                 # 이미 적용됨 → 한국어는 번역본에서
            loc = (v[0].get("localizations") or {}).get("ko") or {}
            ko_t, ko_d = loc.get("title", ko_t), loc.get("description", ko_d)
        if t is None:
            if p.get("youtube_title") and p.get("concept_old"):          # 날씨로 제목이 바뀐 경우 한국어 제목도 plan 기준
                ko_t = p["youtube_title"]
            if p.get("concept_old") and p["concept_old"] in ko_d:     # 날씨 재확인으로 바뀐 소개 문구 반영
                ko_d = ko_d.replace(p["concept_old"], p["concept"])
            w = p.get("weather", {})
            ko_d = re.sub(r"^🌦 서울 .*$", f"🌦 서울 {w.get('date', '')} {w.get('evening_ko', '')} · {w.get('t_min')}~{w.get('t_max')}°C", ko_d, count=1, flags=re.M)
            en_t, en_d = i18n.album_title_en(p), i18n.album_desc_en(p, ko_d)
        else:
            link = next((l + "\n" for l in ko_d.splitlines() if "youtu.be/" in l or "@J_Jlaylist" in l), "")
            en_t, en_d = i18n.short_title_en(p, t), i18n.short_desc_en(p, t, t.get("shorts_caption", ""), link)
        print(f"  {'🌐' if apply else '·'} {slug[:34]:34s} {'album' if t is None else '#%02d' % t['no']:6s} {en_t[:70]}")
        if not apply:
            continue
        snip, loc = i18n.localized(en_t, en_d, ko_t, ko_d)
        clean = lambda x: x.replace("<", "‹").replace(">", "›")
        base = {"title": clean(snip["title"]), "description": clean(snip["description"]),
                "categoryId": sn.get("categoryId", "10"), "tags": sn.get("tags", []),
                "defaultLanguage": "en"}
        for k in ("defaultAudioLanguage",):
            if sn.get(k):
                base[k] = sn[k]
        loc = {"ko": {"title": clean(loc["ko"]["title"]), "description": clean(loc["ko"]["description"])}}
        tries = [("snippet,localizations", {"id": vid, "snippet": base, "localizations": loc}),
                 ("snippet,localizations", {"id": vid, "snippet": {**base, "tags": []}, "localizations": loc}),
                 ("snippet", {"id": vid, "snippet": base}),
                 ("snippet", {"id": vid, "snippet": {k: v for k, v in base.items() if k != "defaultLanguage"}})]
        ok = False
        for part, body in tries:
            try:
                yt.videos().update(part=part, body=body).execute(); ok = True; break
            except Exception as e:
                print(f"     ⚠️ {part} 실패: {str(e)[-160:]} | title={len(body['snippet']['title'])} desc={len(body['snippet']['description'])} lang={sn.get('defaultLanguage')}/{sn.get('defaultAudioLanguage')}")
        if not ok:
            failed.append(vid); continue
        if t is None:
            th = ROOT / "releases" / slug / "art" / "thumbnail.jpg"
            if th.exists():
                from googleapiclient.http import MediaFileUpload
                yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(th), mimetype="image/jpeg")).execute()
                print(f"     🖼 썸네일(영어판) 교체")
        n += 1
    print(f"::RESULT::LOCALIZED_{n}_OF_{len(jobs)}{'' if apply else '_DRY'}" + (f"_FAILED_{len(failed)}" if failed else ""))


def branding(yt):
    ch = yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
    bs = ch["brandingSettings"]
    bs.setdefault("channel", {})["description"] = DESCRIPTION
    bs["channel"]["keywords"] = '"Seoul Weather Lofi" "lofi hip hop" "focus music" Seoul "오늘의 날씨 로파이" 로파이 공부음악 작업용BGM 가사없는음악 lofi "study music" 플레이리스트'
    banner = ROOT / "branding" / "banner.jpg"
    if banner.exists():
        from googleapiclient.http import MediaFileUpload
        r = yt.channelBanners().insert(media_body=MediaFileUpload(str(banner), mimetype="image/jpeg")).execute()
        bs.setdefault("image", {})["bannerExternalUrl"] = r["url"]
        print("🖼 배너 업로드 완료")
    yt.channels().update(part="brandingSettings", body={"id": ch["id"], "brandingSettings": bs}).execute()
    print("✅ 채널 설명·키워드 교체 완료")
    print("::RESULT::BRANDING_DONE")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--branding", action="store_true")
    ap.add_argument("--thumbs", default="", help="쉼표로 구분한 slug 목록")
    ap.add_argument("--reschedule", action="store_true", help="예약 쇼츠를 하루 1개로 재배치")
    ap.add_argument("--localize", action="store_true", help="예약 영상 영어 기본+한국어 번역, 썸네일 영어판 + 채널 설명")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    yt = publish.youtube()
    if a.revert:
        revert(yt)
    elif a.branding:
        branding(yt)
    elif a.localize:
        localize(yt, not a.dry, set(x for x in a.thumbs.split(",") if x) or None)
        if not a.dry:
            branding(yt)
    elif a.reschedule:
        reschedule(yt, not a.dry)
    elif a.thumbs:
        thumbs(yt, [x for x in a.thumbs.split(",") if x])
    else:
        cleanup(yt, a.apply)
