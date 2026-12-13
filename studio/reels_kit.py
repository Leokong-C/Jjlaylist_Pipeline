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
from publish_instagram import caption

KST = dt.timezone(dt.timedelta(hours=9))
WD = "월화수목금토일"


def load(slug):
    return json.loads((RELEASES_DIR / slug / "plan.json").read_text(encoding="utf-8"))


def needs_kit(plan) -> bool:
    yt = plan.get("youtube", {})
    return (bool(plan.get("approved")) and bool(yt.get("album")) and not str(yt["album"]).startswith("DRY")
            and not plan.get("instagram", {}).get("kit"))


def build(slug):
    d = RELEASES_DIR / slug
    plan = load(slug)
    bible = yaml.safe_load(BIBLE_FILE.read_text(encoding="utf-8"))
    project, tags = bible["project"]["name"], bible.get("release", {}).get("tags", [])
    base = dt.datetime.fromisoformat(plan["youtube"]["album_at"])
    out = Path("reels") / slug
    out.mkdir(parents=True, exist_ok=True)
    items = []
    for i, t in enumerate(plan["tracks"], 1):
        if not t.get("short"):
            continue
        when = (base + dt.timedelta(days=i)).astimezone(KST)
        cap = caption(plan, t, project, tags)
        name = f"{t['no']:02d}"
        (out / f"{name}_caption.txt").write_text(cap, encoding="utf-8")
        items.append({"no": t["no"], "title": t["title"], "video": str(d / t["short"]["file"]),
                      "video_name": f"{slug}_{name}.mp4", "caption_file": str(out / f"{name}_caption.txt"),
                      "caption": cap, "when": when.strftime("%Y-%m-%d %H:%M"),
                      "when_label": f"{when:%m/%d}({WD[when.weekday()]}) {when:%H:%M}"})
    kit = {"slug": slug, "album": plan["album_title"], "album_url": f"https://youtu.be/{plan['youtube']['album']}",
           "items": items}
    (out / "kit.json").write_text(json.dumps(kit, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"slug": slug, "n": len(items)}, ensure_ascii=False))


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
    a = ap.parse_args()
    if a.list:
        for x in sorted(RELEASES_DIR.glob("*/plan.json")):
            if needs_kit(json.loads(x.read_text(encoding="utf-8"))):
                print(x.parent.name)
    elif a.build:
        build(a.build)
    elif a.mark:
        mark(*a.mark)
    else:
        ap.print_help(); sys.exit(1)


if __name__ == "__main__":
    main()
