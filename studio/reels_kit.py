"""
reels_kit.py · 인스타그램 릴스 반자동 키트 (Meta 개발자 계정 없이)
──────────────────────────────────────────────────────────────
승인·유튜브 업로드가 끝난 릴리스마다 한 번:
  1) 쇼츠 mp4 + 곡별 캡션을 GitHub Release(reels-<slug>)에 올리고 (휴대폰에서 바로 다운로드)
  2) 곡별 '예약 게시 권장 시각'(= 유튜브 쇼츠 공개 시각)과 캡션을 메일로 보낸다
→ 성주는 인스타 앱 '예약 게시'로 릴리스당 한 번만 걸어두면 끝.

  python reels_kit.py --list                 # 키트를 만들 릴리스 slug 출력
  python reels_kit.py --build <slug>         # reels/<slug>/ 에 캡션·목록 작성 (kit.json)
  python reels_kit.py --mark <slug> <url>    # plan.json에 키트 완료 기록
"""
import argparse, datetime as dt, json, sys
from pathlib import Path
import yaml
from config import BIBLE_FILE, RELEASES_DIR
import publish
from publish_instagram import caption

KST = dt.timezone(dt.timedelta(hours=9))
WD = "월화수목금토일"


def load(slug):
    return json.loads((RELEASES_DIR / slug / "plan.json").read_text(encoding="utf-8"))


def needs_kit(plan) -> bool:
    yt = plan.get("youtube", {})
    if plan.get("series") == "archive":
        has = any(yt.get(f"short_{t['no']}") for t in plan["tracks"])
        return bool(plan.get("approved")) and has and not plan.get("instagram", {}).get("kit")
    return (bool(plan.get("approved")) and bool(yt.get("album")) and not str(yt["album"]).startswith("DRY")
            and not plan.get("instagram", {}).get("kit"))


def build(slug):
    d = RELEASES_DIR / slug
    plan = load(slug)
    bible = yaml.safe_load(BIBLE_FILE.read_text(encoding="utf-8"))
    project, tags = bible["project"]["name"], bible.get("release", {}).get("tags", [])
    out = Path("reels") / slug
    out.mkdir(parents=True, exist_ok=True)
    items = []
    for i, t in enumerate([x for x in plan["tracks"] if x.get("short")], 1):   # 유튜브 쇼츠와 같은 날짜
        w = publish.short_when(plan, t, i)
        if not w:
            continue
        when = w.astimezone(KST)
        cap = caption(plan, t, project, tags)
        name = f"{t['no']:02d}"
        (out / f"{name}_caption.txt").write_text(cap, encoding="utf-8")
        items.append({"no": t["no"], "title": t["title"], "video": str(d / t["short"]["file"]),
                      "video_name": f"{slug}_{name}.mp4", "caption_file": str(out / f"{name}_caption.txt"),
                      "caption": cap, "when": when.strftime("%Y-%m-%d %H:%M"),
                      "when_label": f"{when:%m/%d}({WD[when.weekday()]}) {when:%H:%M}"})
    aid = plan["youtube"].get("album") or publish.latest_album(dt.datetime.now(KST))
    kit = {"slug": slug, "album": plan.get("album_title", slug), "album_url": f"https://youtu.be/{aid}" if aid else "",
           "items": items}
    (out / "kit.json").write_text(json.dumps(kit, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"slug": slug, "n": len(items)}, ensure_ascii=False))


def feed(out_dir):
    """키트가 만들어진 모든 릴리스의 릴스 예약 목록 → 공개 JSON/MD (Muse 같은 에이전트가 매일 읽어 예약)."""
    bible = yaml.safe_load(BIBLE_FILE.read_text(encoding="utf-8"))
    project, tags = bible["project"]["name"], bible.get("release", {}).get("tags", [])
    now = dt.datetime.now(KST)
    items = []
    for f in sorted(RELEASES_DIR.glob("*/plan.json")):
        plan = json.loads(f.read_text(encoding="utf-8"))
        kit = plan.get("instagram", {}).get("kit")
        yt = plan.get("youtube", {})
        if not kit or not (yt.get("album_at") or plan.get("series") == "archive"):
            continue
        slug = f.parent.name
        dl = kit.replace("/releases/tag/", "/releases/download/")
        for i, t in enumerate([x for x in plan["tracks"] if x.get("short")], 1):
            w = publish.short_when(plan, t, i)
            if not w or not yt.get(f"short_{t['no']}"):
                continue
            when = w.astimezone(KST)
            items.append({"id": f"{slug}#{t['no']:02d}", "publish_at": when.isoformat(timespec="minutes"),
                          "status": "upcoming" if when > now else "past",
                          "video_url": f"{dl}/{slug}_{t['no']:02d}.mp4",
                          "caption": caption(plan, t, project, tags), "ai_label": True,
                          "youtube_short": f"https://youtube.com/shorts/{yt.get('short_' + str(t['no']), '')}",
                          "album": plan.get("album_title", "")})
    items.sort(key=lambda x: x["publish_at"])
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / "feed.json").write_text(json.dumps({"account": "@j_jlaylist", "timezone": "Asia/Seoul",
        "updated": now.isoformat(timespec="minutes"), "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# @j_jlaylist 릴스 예약 목록 (자동 생성)", "",
          f"갱신: {now:%Y-%m-%d %H:%M} KST · 기계용: `feed.json`", ""]
    for x in items:
        if x["status"] != "upcoming":
            continue
        md += [f"## {x['publish_at'][:16].replace('T', ' ')} — {x['album']} ({x['id']})", "",
               f"- 영상: {x['video_url']}", "- AI 정보 라벨: 켜기", "", "```", x["caption"], "```", ""]
    (out / "FEED.md").write_text("\n".join(md), encoding="utf-8")
    print(f"feed: {len(items)}개 ({sum(x['status'] == 'upcoming' for x in items)}개 예정)")


def mark(slug, url):
    p = RELEASES_DIR / slug / "plan.json"
    plan = json.loads(p.read_text(encoding="utf-8"))
    plan.setdefault("instagram", {})["kit"] = url
    p.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--build")
    ap.add_argument("--mark", nargs=2)
    ap.add_argument("--feed", metavar="OUT_DIR")
    a = ap.parse_args()
    if a.list:
        for x in sorted(RELEASES_DIR.glob("*/plan.json")):
            if needs_kit(json.loads(x.read_text(encoding="utf-8"))):
                print(x.parent.name)
    elif a.build:
        build(a.build)
    elif a.mark:
        mark(*a.mark)
    elif a.feed:
        feed(a.feed)
    else:
        ap.print_help(); sys.exit(1)


if __name__ == "__main__":
    main()
