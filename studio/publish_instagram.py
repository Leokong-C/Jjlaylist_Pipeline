"""
publish_instagram.py · 인스타그램 @j_jlaylist 릴스 자동 게시
──────────────────────────────────────────────────────────────
- 대상: 메일 승인을 거쳐 유튜브에 올라간 릴리스(plan.json approved + youtube.album)만
- 시점: 유튜브 쇼츠 공개 시각(풀앨범 공개 다음날부터 하루 1개, 21:00 KST)이 지난 곡의 쇼츠를 릴스로
- 방식: Instagram API with Instagram Login · 재개 가능 업로드(파일 직접 전송, 공개 URL 불필요)
- AI 생성 표시(is_ai_generated=true) 자동, 결과 media id는 plan.json의 instagram 항목에 기록 → 중복 없음

필요 시크릿: IG_USER_ID, IG_ACCESS_TOKEN (장기 토큰, 60일) · 선택: GH_SECRETS_PAT (토큰 자동 갱신 저장용)

  python publish_instagram.py --dry-run          # 게시 대상만 출력 (토큰 있으면 계정 확인까지)
  python publish_instagram.py                    # 게시
  python publish_instagram.py --slug <slug> --now   # 공개 시각 무시하고 지금 올릴 수 있는 것 모두
"""
import argparse, datetime as dt, json, os, subprocess, sys, time
from pathlib import Path
import requests, yaml
from config import BIBLE_FILE, RELEASES_DIR

KST = dt.timezone(dt.timedelta(hours=9))
API = "https://graph.instagram.com/v23.0"
USERNAME = os.getenv("IG_USERNAME", "j_jlaylist")


def token() -> str:
    t = os.getenv("IG_ACCESS_TOKEN", "").strip()
    if not t:
        raise SystemExit("❌ IG_ACCESS_TOKEN 시크릿이 없습니다.")
    return t


def check_account(tok: str) -> str:
    r = requests.get(f"{API}/me", params={"fields": "user_id,username,account_type", "access_token": tok}, timeout=20)
    if r.status_code >= 400:
        raise SystemExit(f"❌ 인스타그램 인증 실패 {r.status_code}: {r.text[:300]}")
    me = r.json()
    if me.get("username", "").lower() != USERNAME.lower():
        raise SystemExit(f"❌ 인증된 계정이 다릅니다: @{me.get('username')} (기대: @{USERNAME})")
    print(f"🔐 인스타그램 확인: @{me['username']} ({me.get('account_type')})")
    return str(os.getenv("IG_USER_ID") or me.get("user_id"))


def refresh(tok: str):
    """장기 토큰 연장(60일). 새 토큰이 나오면 GH_SECRETS_PAT가 있을 때 시크릿을 갱신한다."""
    r = requests.get(f"{API.rsplit('/', 1)[0]}/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": tok}, timeout=20)
    if r.status_code >= 400:
        print(f"   ⚠️ 토큰 연장 실패(발급 24시간 이내면 정상): {r.text[:200]}")
        return
    new, days = r.json().get("access_token"), int(r.json().get("expires_in", 0)) // 86400
    print(f"   🔄 토큰 연장: {days}일 유효")
    if new and new != tok:
        pat, repo = os.getenv("GH_SECRETS_PAT"), os.getenv("GITHUB_REPOSITORY")
        if pat and repo:
            subprocess.run(["gh", "secret", "set", "IG_ACCESS_TOKEN", "--repo", repo, "--body", new],
                           env={**os.environ, "GH_TOKEN": pat}, check=False)
            print("   🔑 IG_ACCESS_TOKEN 시크릿 갱신")
        else:
            print("::IG_TOKEN_ROTATED:: 새 토큰이 발급됐지만 GH_SECRETS_PAT가 없어 시크릿을 못 바꿨습니다.")


def due_reels(d: Path, now: dt.datetime, ignore_time=False):
    plan = json.loads((d / "plan.json").read_text(encoding="utf-8"))
    yt, ig = plan.get("youtube", {}), plan.get("instagram", {})
    if not plan.get("approved") or not yt.get("album") or str(yt["album"]).startswith("DRY"):
        return plan, []
    base = dt.datetime.fromisoformat(yt["album_at"])
    out = []
    for i, t in enumerate([x for x in plan["tracks"] if x.get("short")], 1):   # 유튜브 쇼츠와 같은 순서
        if ig.get(f"reel_{t['no']}") or not t.get("short"):
            continue
        when = base + dt.timedelta(days=i)               # 유튜브 쇼츠 공개 시각과 같게
        if ignore_time or when <= now:
            out.append(t)
    return plan, out


def caption(plan, t, project, tags):
    yt = plan.get("youtube", {})
    en = t.get("hook_line_en")
    if en and plan.get("series") in ("lofi", "archive"):     # 영어 먼저 + 한국어 (글로벌 노출)
        src = (f"🌦 Seoul Weather Lofi · 오늘의 날씨 로파이 — {t['title']}" if plan.get("series") == "archive" else
               f"🌦 Seoul Weather Lofi · {plan.get('album_title_en') or plan['album_title']} — {t['title']}")
        htags = ["lofi", "studymusic", "lofihiphop", "focusmusic", "SeoulWeatherLofi", "chillbeats"] + \
                [x.replace(" ", "") for x in ((plan.get("tags") or [])[:4] + ["로파이", "공부음악"])]
        return "\n".join([en, t.get("hook_line", ""), "",
                          t.get("shorts_caption_en", ""), t.get("shorts_caption", ""), "", src,
                          "1-hour playlist on YouTube @J_Jlaylist (link in bio) · 1시간 플레이리스트는 프로필 링크에서", "",
                          "Instrumental made with Mureka AI, curated by a human. · Mureka AI 연주곡, 기획·선곡은 사람이 했습니다.", "",
                          " ".join("#" + x for x in dict.fromkeys(htags))[:600]])[:2200]
    if plan.get("series") == "archive":
        return "\n".join([t.get("hook_line", ""), "", t.get("shorts_caption", ""), "",
                          f"🌦 오늘의 날씨 로파이 · J_Jlaylist 보관함 — {t['title']}",
                          "1시간 플레이리스트는 유튜브 @J_Jlaylist 에서 (프로필 링크)", "",
                          "Mureka AI로 만든 연주곡입니다. 기획·선곡은 사람이 했습니다.", "",
                          " ".join("#" + x.replace(" ", "") for x in ((plan.get("tags") or []) + ["로파이", "공부음악"])[:12])])[:2200]
    lines = [t.get("hook_line", ""), "", t.get("shorts_caption", ""), "",
             (f"🌦 오늘의 날씨 로파이 · 『{plan['album_title']}』 — {t['title']}" if plan.get("series") == "lofi" else
              f"🎭 {project} 극장 · 『{plan['album_title']}』 {t['no']}번째 장면 「{t['title']}」"),
             (f"1시간 플레이리스트는 유튜브 @J_Jlaylist 에서 (프로필 링크)" if plan.get("series") == "lofi" else
              f"풀앨범은 유튜브 @J_Jlaylist 에서 (프로필 링크)") if yt.get("album") else "",
             "", ("Mureka AI로 만든 연주곡입니다. 기획·선곡은 사람이 했습니다." if plan.get("series") == "lofi" else
                  "AI 보컬로 만든 곡입니다. 작사·기획·프로듀싱은 사람이 했습니다."), "",
             " ".join("#" + x.replace(" ", "") for x in ((plan.get("tags") or []) + ["로파이", "공부음악"] if plan.get("series") == "lofi" else tags)[:12])]
    return "\n".join(l for l in lines if l is not None)[:2200]


def post_reel(uid, tok, video: Path, cap: str, cover_ms: int = 3000) -> str:
    r = requests.post(f"{API}/{uid}/media", timeout=30, data={
        "media_type": "REELS", "upload_type": "resumable", "caption": cap,
        "share_to_feed": "true", "thumb_offset": str(cover_ms), "is_ai_generated": "true",
        "access_token": tok})
    if r.status_code >= 400:
        raise RuntimeError(f"컨테이너 생성 실패 {r.status_code}: {r.text[:300]}")
    cid, uri = r.json()["id"], r.json().get("uri") or f"https://rupload.facebook.com/ig-api-upload/v23.0/{r.json()['id']}"
    data = video.read_bytes()
    u = requests.post(uri, data=data, timeout=300, headers={
        "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(data))})
    if u.status_code >= 400:
        raise RuntimeError(f"영상 전송 실패 {u.status_code}: {u.text[:300]}")
    for _ in range(60):                                  # 최대 ~10분
        s = requests.get(f"{API}/{cid}", params={"fields": "status_code,status", "access_token": tok}, timeout=20).json()
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"처리 실패: {s}")
        time.sleep(10)
    else:
        raise TimeoutError(cid)
    p = requests.post(f"{API}/{uid}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=30)
    if p.status_code >= 400:
        raise RuntimeError(f"게시 실패 {p.status_code}: {p.text[:300]}")
    return p.json()["id"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--now", action="store_true", help="공개 시각 무시")
    ap.add_argument("--max", type=int, default=3, help="한 번에 최대 게시 수")
    a = ap.parse_args()
    bible = yaml.safe_load(BIBLE_FILE.read_text(encoding="utf-8"))
    project = bible["project"]["name"]
    tags = bible.get("release", {}).get("tags", [project])
    now = dt.datetime.now(KST)
    dirs = [RELEASES_DIR / a.slug] if a.slug else sorted(x for x in RELEASES_DIR.glob("*") if (x / "plan.json").exists())
    jobs = []
    for d in dirs:
        plan, todo = due_reels(d, now, a.now)
        jobs += [(d, plan, t) for t in todo]
    if not jobs:
        print("::RESULT::IG_NOTHING_TO_DO"); return
    print(f"📋 게시 대상 {len(jobs)}개: " + ", ".join(f"{d.name}#{t['no']}" for d, _, t in jobs))
    tok = os.getenv("IG_ACCESS_TOKEN", "").strip()
    if a.dry_run and not tok:
        print("::RESULT::IG_DRYRUN_" + str(len(jobs))); return
    tok = token(); uid = check_account(tok)
    if a.dry_run:
        for d, plan, t in jobs:
            print(f"   [DRY] {d.name} #{t['no']} {t['title']}\n{caption(plan, t, project, tags)}\n")
        print("::RESULT::IG_DRYRUN_" + str(len(jobs))); return
    refresh(tok)
    done = 0
    for d, plan, t in jobs[: a.max]:
        video = d / t["short"]["file"]
        if not video.exists():
            subprocess.run([sys.executable, "render_album.py", "--slug", d.name], check=True)
        print(f"▶ [{d.name}] 릴스 {t['no']:02d} {t['title']}")
        try:
            mid = post_reel(uid, tok, video, caption(plan, t, project, tags))
        except Exception as e:
            print(f"   ❌ {e}"); continue
        plan = json.loads((d / "plan.json").read_text(encoding="utf-8"))     # 최신본에 기록
        plan.setdefault("instagram", {})[f"reel_{t['no']}"] = mid
        plan["instagram"][f"reel_{t['no']}_at"] = dt.datetime.now(KST).isoformat(timespec="minutes")
        (d / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   ✅ media {mid}"); done += 1
    print(f"::RESULT::IG_POSTED_{done}")


if __name__ == "__main__":
    main()
