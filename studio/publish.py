"""
publish.py · STEP 5 — J_Jlaylist 채널 업로드 (AI 합성 콘텐츠 표시 자동)
──────────────────────────────────────────────────────────────
- 업로드 전에 인증된 채널이 J_Jlaylist(@J_Jlaylist)인지 확인, 다르면 중단
- 풀앨범: 다음날 21:00 KST 예약 공개 (--publish-at으로 변경)
- 쇼츠:   풀앨범 공개 다음날부터, 전체 일정에서 비어 있는 날에 하루 1개씩 21:00 예약 (하루 1쇼츠)
- 하루 업로드 한도(기본 6개, YouTube 쿼터 10,000 / 업로드 1,600) 초과분은 다음 실행 때 이어서
- 업로드 결과(video id)는 plan.json의 youtube 항목에 기록 → 중복 업로드 없음

사용법:
  python publish.py --slug <slug> --dry-run
  python publish.py --slug <slug>
  python publish.py --slug <slug> --publish-at 2026-12-05T21:00
  (GitHub Actions에서는 autopublish.py가 자동 호출)
"""
import argparse, base64, json, os, pickle, datetime as dt, yaml
from config import BIBLE_FILE, TOKEN_PATH, SECRET_FILE, RELEASES_DIR, release_dir
import i18n

KST = dt.timezone(dt.timedelta(hours=9))
SCOPES = ["https://www.googleapis.com/auth/youtube"]
CHANNEL_ID = os.getenv("YT_CHANNEL_ID", "UCYuOzLTEVZX7frX-jqlmeMA")   # @J_Jlaylist
PUBLISH_HOUR = int(os.getenv("PUBLISH_HOUR_KST", "21"))

def youtube():
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    b64 = os.getenv("TOKEN_PICKLE_B64")
    if b64:                                   # GitHub Actions
        creds = pickle.loads(base64.b64decode(b64))
    elif TOKEN_PATH.exists():
        creds = pickle.loads(TOKEN_PATH.read_bytes())
    else:
        from google_auth_oauthlib.flow import InstalledAppFlow
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRET_FILE), SCOPES).run_local_server(port=0)
    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())
    if not b64:
        TOKEN_PATH.write_bytes(pickle.dumps(creds))
    yt = build("youtube", "v3", credentials=creds)
    ch = yt.channels().list(part="snippet", mine=True).execute()["items"][0]
    if ch["id"] != CHANNEL_ID:
        raise SystemExit(f"❌ 인증된 채널이 다릅니다: {ch['snippet']['title']} ({ch['id']})")
    print(f"🔐 채널 확인: {ch['snippet']['title']}")
    return yt

def next_slot(after: dt.datetime) -> dt.datetime:
    slot = (after + dt.timedelta(days=1)).astimezone(KST).replace(hour=PUBLISH_HOUR, minute=0, second=0, microsecond=0)
    return slot

def album_slot(plan, now: dt.datetime) -> dt.datetime:
    """날씨 로파이는 그 날씨의 날짜 21시에 공개 (이미 1시간 안쪽으로 지났으면 다음 슬롯)."""
    w = (plan.get("weather") or {}).get("date")
    if plan.get("series") == "lofi" and w:
        slot = dt.datetime.fromisoformat(w).replace(hour=PUBLISH_HOUR, tzinfo=KST)
        if slot > now + dt.timedelta(minutes=30):
            return slot
    return next_slot(now)

# ── 하루 1쇼츠 일정표 ─────────────────────────────────────────
# 모든 릴리스의 쇼츠(유튜브 숏츠 = 인스타 릴스)를 하루에 하나씩만 배정한다.
# 배정된 날짜는 plan.json youtube.short_<no>_at 에 기록 (없으면 예전 규칙: 앨범 공개일 + 순번).
def short_tracks(plan):
    return [x for x in plan["tracks"] if x.get("short")]

def short_when(plan, t, i):
    log = plan.get("youtube", {})
    at = log.get(f"short_{t['no']}_at")
    if at:
        return dt.datetime.fromisoformat(at)
    base = log.get("album_at")
    return dt.datetime.fromisoformat(base) + dt.timedelta(days=i) if base else None

def all_plans():
    for f in sorted(RELEASES_DIR.glob("*/plan.json")):
        yield f.parent.name, json.loads(f.read_text(encoding="utf-8"))

def taken_days(skip=None):
    """이미 업로드된 쇼츠가 차지한 날짜(KST) 집합. skip=(slug, no)는 제외."""
    days = set()
    for slug, p in all_plans():
        log = p.get("youtube", {})
        for i, t in enumerate(short_tracks(p), 1):
            if not log.get(f"short_{t['no']}") or skip == (slug, t["no"]):
                continue
            w = short_when(p, t, i)
            if w:
                days.add(w.astimezone(KST).date())
    return days

def free_slot(after: dt.datetime, taken: set) -> dt.datetime:
    d = (after + dt.timedelta(days=1)).astimezone(KST).replace(hour=PUBLISH_HOUR, minute=0, second=0, microsecond=0)
    while d.date() in taken:
        d += dt.timedelta(days=1)
    return d

def latest_album(when: dt.datetime):
    """when 시점까지 공개된(예약 포함) 로파이 앨범 중 가장 최근 것의 video id."""
    best = None
    for _, p in all_plans():
        log = p.get("youtube", {})
        if p.get("series") == "lofi" and log.get("album") and log.get("album_at"):
            at = dt.datetime.fromisoformat(log["album_at"])
            if at <= when and (best is None or at > best[0]):
                best = (at, log["album"])
    return best[1] if best else None

def body(title, desc, tags, when, en=None):
    """en=(title_en, desc_en) 이면 영어 기본 + 한국어 번역(localizations.ko)."""
    b = {"snippet": {"title": title[:100], "description": desc[:5000], "tags": tags,
                        "categoryId": "10", "defaultLanguage": "ko", "defaultAudioLanguage": "ko"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": True,
                       "publishAt": when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}}
    if en:
        snip, loc = i18n.localized(en[0], en[1], title, desc)
        b["snippet"].update(snip); b["snippet"]["defaultAudioLanguage"] = "zxx"
        b["localizations"] = loc
    return b

def upload(yt, path, b, thumb=None, dry=False):
    if dry:
        print(f"   [DRY] {b['snippet']['title']}  → {b['status']['publishAt']}")
        return "DRY_RUN"
    from googleapiclient.http import MediaFileUpload
    req = yt.videos().insert(part="snippet,status" + (",localizations" if "localizations" in b else ""), body=b,
                             media_body=MediaFileUpload(str(path), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    if thumb and Path(thumb).exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb))).execute()
        except Exception as e:
            print(f"   ⚠️ 썸네일 실패(채널 인증 필요할 수 있음): {e}")
    print(f"   ✅ https://youtu.be/{vid}  ({b['status']['publishAt']})")
    return vid

def publish_release(slug, yt, budget=6, publish_at=None, dry=False) -> int:
    """업로드한 개수를 반환. plan.json에 진행 상황 기록."""
    d = release_dir(slug)
    plan = json.loads((d / "plan.json").read_text(encoding="utf-8"))
    bible = yaml.safe_load(BIBLE_FILE.read_text(encoding="utf-8"))
    project = bible["project"]["name"]
    fmt = bible.get("release", {}).get("youtube_title_format", "[FULL ALBUM] {project} - {album}")
    tags = bible.get("release", {}).get("tags") or [project, bible["project"].get("name_en", ""), "플레이리스트"]
    archive = plan.get("series") == "archive"          # 이전 곡(v1) 재사용 쇼츠 묶음 — 앨범 없이 쇼츠만
    lofi = plan.get("series") in ("lofi", "archive")
    if lofi:
        L = bible.get("lofi", {})
        tags = [*(plan.get("tags") or []), *L.get("tags_base", [])]
        project = f"{project} · {L.get('name', 'lo-fi')}"
    tags = i18n.tags(plan, list(dict.fromkeys([*tags, plan.get("album_title", "")]))[:30])
    en = i18n.has_en(plan)
    album_title = plan.get("youtube_title") or fmt.format(project=project, album=plan.get("album_title", ""))
    log = plan.setdefault("youtube", {})
    used = 0
    def save():                                         # 업로드마다 기록 (도중 실패해도 중복 업로드 방지)
        if not dry:
            (d / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    if not archive and not log.get("album") and used < budget:
        when = publish_at or album_slot(plan, dt.datetime.now(KST))
        print(f"▶ [{slug}] 풀앨범")
        ko_desc = (d / "video" / "description.txt").read_text(encoding="utf-8")
        log["album"] = upload(yt, d / "video" / "full_album.mp4",
                              body(album_title, ko_desc, tags, when,
                                   (i18n.album_title_en(plan), i18n.album_desc_en(plan, ko_desc)) if en else None),
                              d / "video" / "thumbnail.jpg", dry)
        log["album_at"] = when.isoformat(); used += 1; save()
    if log.get("album") or archive:
        now = dt.datetime.now(KST)
        nb = plan.get("not_before")                    # 보관함 쇼츠: 이 날짜 이후의 빈 날만 사용 (정규 쇼츠 자리 보호)
        base = (dt.datetime.fromisoformat(log["album_at"]) if log.get("album_at") else
                dt.datetime.fromisoformat(nb).replace(tzinfo=KST) - dt.timedelta(days=1) if nb else now)
        prev = max(base, now)
        taken = taken_days()
        for i, t in enumerate(short_tracks(plan), 1):   # 쇼츠 있는 곡만, 전체 일정에서 비어 있는 날에 하루 1개씩
            key = f"short_{t['no']}"
            if log.get(key):
                prev = max(prev, short_when(plan, t, i))
                continue
            if used >= budget:
                print(f"   ⏸ 일일 한도 도달 — 남은 쇼츠는 다음 실행에서 업로드"); break
            when = free_slot(prev, taken)
            album_id = log.get("album") or latest_album(when)
            print(f"▶ [{slug}] 쇼츠 {t['no']:02d} → {when:%m/%d}")
            link = f"{'1시간 플레이리스트' if lofi else '풀앨범'}: https://youtu.be/{album_id}\n" if album_id else "1시간 플레이리스트: 채널 @J_Jlaylist\n"
            desc = (f"{t.get('shorts_caption','')}\n\n{link}"
                    f"#shorts #{project.split(' · ')[0].replace(' ','')}" + (" #로파이 #공부음악" if lofi else ""))
            short_en = ((i18n.short_title_en(plan, t), i18n.short_desc_en(plan, t, t.get('shorts_caption', ''), link))
                        if en and t.get("hook_line_en") else None)
            log[key] = upload(yt, d / t["short"]["file"],
                              body(f"{t['hook_line']} | {project} - {t['title']}", desc, tags, when, short_en), None, dry)
            log[f"{key}_at"] = when.isoformat()
            taken.add(when.date()); prev = when
            used += 1; save()
    if not dry:
        (d / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return used

def fully_published(plan) -> bool:
    log = plan.get("youtube", {})
    album_ok = plan.get("series") == "archive" or bool(log.get("album"))
    shorts = [t for t in plan["tracks"] if t.get("short") or (plan.get("series") == "archive")]
    return album_ok and bool(shorts) and all(log.get(f"short_{t['no']}") for t in shorts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--publish-at", help="KST, 예: 2026-12-05T21:00")
    ap.add_argument("--max-uploads", type=int, default=6)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    when = dt.datetime.fromisoformat(a.publish_at).replace(tzinfo=KST) if a.publish_at else None
    yt = None if a.dry_run else youtube()
    publish_release(a.slug, yt, a.max_uploads, when, a.dry_run)

from pathlib import Path
if __name__ == "__main__":
    main()
