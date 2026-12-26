"""
render_album.py · STEP 4 — 풀앨범 영상 + 챕터 설명란 + 곡별 쇼츠
──────────────────────────────────────────────────────────────
필요: releases/<slug>/art/cover.(png|jpg)  ← 직접 만든 커버 (없으면 임시 커버 생성)

출력:
  video/full_album.mp4     16:9, 곡마다 '현재 곡' 표시가 바뀌는 정지화면 영상
  video/description.txt    콘셉트 + 챕터 타임스탬프 + AI 사용 고지
  video/thumbnail.jpg
  shorts/NN.mp4            9:16, 후렴 30초 + hook_line 자막

사용법:
  python render_album.py --slug <slug>
  python render_album.py --slug <slug> --no-shorts
  python render_album.py --slug <slug> --hook "1:62,3:48"   # 곡별 쇼츠 시작초 지정
"""
import argparse, json, subprocess, yaml
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from config import BIBLE_FILE, FFMPEG, font_path, release_dir

W, H = 1920, 1080
SW, SH = 1080, 1920

def ts(sec: float) -> str:
    s = int(sec); h, m = divmod(s, 3600); m, s = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

def load_cover(d: Path, plan: dict) -> Image.Image:
    for ext in ("png", "jpg", "jpeg", "webp"):
        p = d / "art" / f"cover.{ext}"
        if p.exists():
            return Image.open(p).convert("RGB")
    print("⚠️  art/cover.* 없음 → 임시 커버 생성 (업로드 전 교체 권장)")
    img = Image.new("RGB", (1500, 1500), (16, 24, 48))
    dr = ImageDraw.Draw(img)
    dr.text((750, 750), plan["album_title"], font=ImageFont.truetype(font_path(), 90),
            fill=(220, 240, 235), anchor="mm")
    img.save(d / "art" / "cover.png")
    return img

def fit(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    l, t = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((l, t, l + w, t + h))

def wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) > max_w and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    return lines + [cur]

def wrap_words(draw, text, font, max_w):
    lines, cur = [], ""
    for w in text.split(" "):
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) > max_w and cur:
            lines.append(cur); cur = w
        else:
            cur = test
    return lines + [cur]

def album_frame(cover, plan, project, idx) -> Image.Image:
    bg = fit(cover, W, H).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), 0.45)
    side = 760
    bg.paste(cover.resize((side, side), Image.LANCZOS), (140, (H - side) // 2))
    dr = ImageDraw.Draw(bg)
    fp = font_path()
    f_big, f_mid, f_small = (ImageFont.truetype(fp, s) for s in (58, 34, 30))
    x = 140 + side + 90; y = 190
    dr.text((x, y), project, font=f_small, fill=(180, 200, 200)); y += 55
    for line in wrap(dr, plan["album_title"], f_big, W - x - 100):
        dr.text((x, y), line, font=f_big, fill="white"); y += 72
    y += 30
    rows = list(enumerate(plan["tracks"]))
    if plan.get("series") == "lofi" and len(rows) > 8:      # 20곡 플리: 현재 곡 주변 7줄만
        lo = max(0, min(idx - 2, len(rows) - 7)) if idx >= 0 else 0
        rows = rows[lo:lo + 7]
    for i, t in rows:
        on = i == idx
        txt = f"{'▶ ' if on else '   '}{t['no']:02d}  {t['title']}"
        txt = wrap(dr, txt, f_mid, W - x - 100)[0]
        dr.text((x, y), txt, font=f_mid, fill=(255, 255, 255) if on else (150, 160, 165)); y += 58
    return bg

def short_frame(cover, project, track) -> Image.Image:
    bg = fit(cover, SW, SH).filter(ImageFilter.GaussianBlur(35))
    bg = Image.blend(bg, Image.new("RGB", (SW, SH), (0, 0, 0)), 0.4)
    side = 900
    bg.paste(cover.resize((side, side), Image.LANCZOS), ((SW - side) // 2, 380))
    dr = ImageDraw.Draw(bg); fp = font_path()
    f_hook, f_t = ImageFont.truetype(fp, 64), ImageFont.truetype(fp, 40)
    y = 1360
    en = track.get("hook_line_en")
    if en:                                               # 영어(크게) + 한국어(작게) 두 줄 — 글로벌 노출용
        y = 1330
        for line in wrap_words(dr, en, f_hook, SW - 140):
            dr.text((SW // 2, y), line, font=f_hook, fill="white", anchor="ma"); y += 80
        y += 10
        f_ko = ImageFont.truetype(fp, 46)
        for line in wrap(dr, track.get("hook_line", ""), f_ko, SW - 160):
            dr.text((SW // 2, y), line, font=f_ko, fill=(240, 196, 110), anchor="ma"); y += 60
        tail = f"Seoul Weather Lofi · {track['title']}"
    else:
        for line in wrap(dr, track.get("hook_line", ""), f_hook, SW - 140):
            dr.text((SW // 2, y), line, font=f_hook, fill="white", anchor="ma"); y += 84
        tail = f"{project} · {track['title']}"
    dr.text((SW // 2, 1720), tail, font=f_t, fill=(200, 210, 210), anchor="ma")
    return bg

def run(cmd):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *cmd], check=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--no-shorts", action="store_true")
    ap.add_argument("--shorts-only", action="store_true", help="풀앨범은 건너뛰고 쇼츠만 다시 렌더")
    ap.add_argument("--hook", default="", help="곡번호:시작초,... (기본: 곡 길이의 40%%)")
    ap.add_argument("--short-len", type=int, default=30)
    a = ap.parse_args()
    d = release_dir(a.slug)
    plan = json.loads((d / "plan.json").read_text(encoding="utf-8"))
    bible = yaml.safe_load(BIBLE_FILE.read_text(encoding="utf-8"))
    project = bible["project"]["name"]
    lofi = plan.get("series") == "lofi"
    if lofi:
        project = f"{project} · {bible.get('lofi', {}).get('name', 'lo-fi')}"
    tracks = [t for t in plan["tracks"] if t.get("audio")]
    if len(tracks) != len(plan["tracks"]):
        raise SystemExit("입고 안 된 곡이 있습니다. ingest.py 먼저 실행하세요.")
    cover = load_cover(d, plan)
    tmp = d / "video" / "_frames"; tmp.mkdir(parents=True, exist_ok=True)
    if plan.get("series") == "archive":                      # 이전 곡 재사용 쇼츠 묶음: 앨범 없이 쇼츠만
        project = f"{bible['project']['name']} · {bible.get('lofi', {}).get('name', 'lo-fi')}"
        return render_shorts(d, plan, tracks, cover, project, tmp, a, {}, every=True)
    if a.shorts_only:
        hooks = {int(k): float(v) for k, v in (p.split(":") for p in a.hook.split(",") if p)}
        return render_shorts(d, plan, tracks, cover, project, tmp, a, hooks, every=not lofi)

    # 1) 곡별 프레임 + concat 리스트
    lst, chapters, t0 = [], [], 0.0
    for i, t in enumerate(tracks):
        fpath = tmp / f"{t['no']:02d}.png"
        album_frame(cover, plan, project, i).save(fpath)
        lst += [f"file '{fpath.as_posix()}'", f"duration {t['duration']}"]
        chapters.append(f"{ts(t0)} {t['no']:02d}. {t['title']}")
        t0 += t["duration"]
    last_frame = (tmp / "{:02d}.png".format(tracks[-1]["no"])).as_posix()
    lst.append(f"file '{last_frame}'")
    (tmp / "frames.txt").write_text("\n".join(lst), encoding="utf-8")
    (tmp / "audio.txt").write_text("\n".join(f"file '{(d / t['audio']).as_posix()}'" for t in tracks), encoding="utf-8")

    # 2) 풀앨범 영상 (정지화면 → 인코딩 가벼움)
    full = d / "video" / "full_album.mp4"
    run(["-f", "concat", "-safe", "0", "-i", str(tmp / "frames.txt"),
         "-f", "concat", "-safe", "0", "-i", str(tmp / "audio.txt"),
         "-vf", "fps=2,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
         "-tune", "stillimage", "-crf", "20", "-c:a", "aac", "-b:a", "256k",
         "-shortest", "-movflags", "+faststart", str(full)])
    custom = next((d / "art" / f"thumbnail.{e}" for e in ("png", "jpg", "jpeg", "webp") if (d / "art" / f"thumbnail.{e}").exists()), None)
    if custom:                                              # 직접 만든 16:9 썸네일이 있으면 그대로 사용
        fit(Image.open(custom).convert("RGB"), 1280, 720).save(d / "video" / "thumbnail.jpg", quality=92)
    else:
        album_frame(cover, plan, project, -1).convert("RGB").save(d / "video" / "thumbnail.jpg", quality=92)

    # 3) 설명란
    tl = "\n".join(chapters)
    if lofi:
        L = bible.get("lofi", {})
        w = plan.get("weather", {})
        wline = f"🌦 {w.get('place','')} {w.get('date','')} 저녁 {w.get('evening_ko','')} · {w.get('t_min','')}~{w.get('t_max','')}°C\n\n" if w else ""
        tags = (plan.get("tags") or []) + L.get("tags_base", [])
        desc = (f"{plan['concept']}\n\n{wline}🎧 Tracklist\n{tl}\n\n"
                f"ℹ️ {L.get('ai_disclosure', bible['project'].get('ai_disclosure',''))}\n\n"
                + " ".join("#" + t.replace(" ", "") for t in list(dict.fromkeys(tags))[:8]))
    else:
        desc = (f"{plan['concept']}\n\n🎧 Tracklist\n{tl}\n\n"
                f"ℹ️ {bible['project'].get('ai_disclosure','')}\n\n"
                + " ".join("#" + t.replace(" ", "") for t in bible.get("release", {}).get("tags", [project])[:5]))
    (d / "video" / "description.txt").write_text(desc, encoding="utf-8")
    print(f"✅ 풀앨범 영상 → {full}  ({ts(t0)})")

    # 4) 쇼츠
    if a.no_shorts:
        return
    hooks = {int(k): float(v) for k, v in (p.split(":") for p in a.hook.split(",") if p)}
    render_shorts(d, plan, tracks, cover, project, tmp, a, hooks, every=not lofi)

def render_shorts(d, plan, tracks, cover, project, tmp, a, hooks, every=False):
    (d / "shorts").mkdir(exist_ok=True)
    for t in tracks:
        if not every and not t.get("want_short"):            # 로파이는 고른 3곡만 쇼츠
            continue
        prev = (t.get("short") or {}).get("start")          # 이전에 정한 구간 유지 (CI 재렌더 대비)
        start = hooks.get(t["no"], prev if prev is not None else round(t["duration"] * 0.4, 1))
        start = max(0, min(start, t["duration"] - a.short_len))
        fimg = tmp / f"short_{t['no']:02d}.png"
        tc = Image.open(d / t["cover"]).convert("RGB") if t.get("cover") and (d / t["cover"]).exists() else cover
        short_frame(tc, project, t).save(fimg)
        out = d / "shorts" / f"{t['no']:02d}.mp4"
        L = a.short_len
        run(["-loop", "1", "-framerate", "2", "-i", str(fimg),
             "-ss", str(start), "-t", str(L), "-i", str(d / t["audio"]),
             "-af", f"afade=t=in:d=0.5,afade=t=out:st={L-1.5}:d=1.5",
             "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
             "-c:a", "aac", "-b:a", "192k", "-t", str(L), "-movflags", "+faststart", str(out)])
        t["short"] = {"file": str(out.relative_to(d)), "start": start}
        print(f"  🎬 쇼츠 {t['no']:02d} ({start:.0f}s~)")
    (d / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
