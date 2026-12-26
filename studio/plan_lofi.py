"""
plan_lofi.py · 날씨 로파이 시리즈 기획 — 공개일(내일) 실제 날씨 → 1시간 연주곡 플레이리스트
──────────────────────────────────────────────────────────────
J_Jlaylist 극장과 병행하는 두 번째 시리즈. 가사 없는 공부·작업용 로파이.
공개일 저녁 날씨(Open-Meteo)를 읽어 Claude가 제목·소개·커버 프롬프트·Mureka 연주곡 프롬프트를 짠다.
Mureka 웹은 한 번 생성에 2곡이 나오므로, 프롬프트 N개 → 곡 2N개 (기본 10개 → 20곡, 약 1시간).

  python plan_lofi.py                       # 내일 서울 날씨로 기획
  python plan_lofi.py --day today --prompts 9
  python plan_lofi.py --mock                # API·인터넷 없이 구조 테스트

출력: releases/<slug>/plan.json, releases/<slug>/lofi_sheet.md
곡 파일: inbox/<slug>/NN_*.mp3 (프롬프트 k의 결과 2개 = 곡 2k-1, 2k) → ingest.py --slug <slug>
"""
import argparse, json, re, datetime as dt
import yaml
from config import BIBLE_FILE, release_dir
from plan_release import call_claude

SCHEMA = """{
  "album_title": "플레이리스트 한국어 제목 (감성 문장, 25자 이내, 이모지 없이)",
  "youtube_title": "유튜브 제목 — 형식 규칙을 지킬 것 (100자 이내)",
  "album_title_en": "영어 제목 (자연스러운 영어, 45자 이내, 예: Snowy Sunday Night Desk)",
  "thumb_title_en": "썸네일용 영어 제목 2줄, \\n 으로 구분 (줄당 24자 이내)",
  "concept_en": "concept의 자연스러운 영어 버전 (서울 날씨 맥락 유지)",
  "slug": "lofi-영문-소문자-하이픈 (날짜 포함, 예: lofi-20261214-snowy-library)",
  "concept": "설명란 첫 단락 2~3문장. 공개일 날씨와 그 시간대 장면을 구체적으로",
  "cover_prompt": "커버(1:1) 이미지 프롬프트, 영어. 날씨가 보이는 창가가 있는 아늑한 공부 공간, 사람 얼굴 없음, 일러스트 배경화풍",
  "tags": ["유튜브 태그 10개, 한국어 위주"],
  "prompts": [
    {"style": "Mureka 연주곡 프롬프트, 영어 300~500자. 장르·악기·질감·BPM·날씨 소리(빗소리 등) 포함, 보컬 없음",
     "names": ["곡명1", "곡명2"]}
  ],
  "shorts": [
    {"prompt_index": 1, "hook_line": "쇼츠 자막 한 줄 (한국어, 20자 이내)", "caption": "쇼츠 설명 1문장",
     "hook_line_en": "영어 자막 한 줄 (45자 이내)", "caption_en": "영어 설명 1문장"}
  ]
}"""


def build_prompt(bible, w, n):
    lofi = bible.get("lofi", {})
    return f"""너는 공부·작업용 로파이 플레이리스트 채널의 음악 감독이다.
아래 시리즈 규칙과 '공개일 날씨'를 바탕으로, 1시간짜리 가사 없는 플레이리스트를 기획하라.

[시리즈 규칙]
{yaml.safe_dump(lofi, allow_unicode=True, sort_keys=False)}

[공개일 날씨 — {w['place']} {w['date']}({w['weekday']}) 저녁 21시 공개]
{json.dumps(w, ensure_ascii=False)}

[규칙]
- prompts는 정확히 {n}개. 처음→끝으로 갈수록 집중이 깊어지는 흐름(도입·몰입·마무리)으로 배열.
- 모든 곡이 같은 날씨·같은 공간 안에 있게 하되, 악기 구성과 BPM(65~90)을 조금씩 바꿔 지루하지 않게.
- style에 실존 아티스트·곡명·채널명 금지. 보컬·허밍·가사 금지(instrumental 명시).
- names는 프롬프트마다 2개. 영어 한 단어 조어(예: 날씨·빛·종이·온기를 섞은 느낌), 전체에서 겹치지 않게.
- shorts는 3개, 서로 다른 prompt_index(1부터).
- youtube_title 형식: {lofi.get('youtube_title_format', '{emoji} {title} | 오늘의 날씨 로파이 (가사X)')}
  ({{emoji}}는 날씨 이모지 {w['emoji']}, {{title}}은 album_title)
- 반드시 아래 JSON 스키마로만 답하라. 다른 텍스트 금지.

{SCHEMA}"""


def mock(w, n):
    return {"album_title": "눈 오는 밤의 도서관 창가", "youtube_title": f"{w['emoji']} 눈 오는 밤의 도서관 창가 | 오늘의 날씨 로파이 (가사X)",
            "slug": f"lofi-{w['date'].replace('-', '')}-mock", "concept": "테스트 소개.",
            "cover_prompt": "cozy library window, snow outside", "tags": ["로파이", "공부음악"],
            "prompts": [{"style": "lofi hip hop, instrumental, soft piano, vinyl crackle, 72 BPM",
                         "names": [f"Mock{i}a", f"Mock{i}b"]} for i in range(1, n + 1)],
            "shorts": [{"prompt_index": i, "hook_line": "집중 시작", "caption": "테스트"} for i in (1, 4, 8)]}


def to_plan(raw, w, n):
    tracks, no = [], 1
    for k, p in enumerate(raw["prompts"][:n], 1):
        for name in (p["names"] + ["", ""])[:2]:
            tracks.append({"no": no, "title": name or f"Track {no}", "prompt": k, "style": p["style"],
                           "role": "lofi", "lyrics": ""})
            no += 1
    shorts = {}
    for s in raw.get("shorts", [])[:3]:
        idx = 2 * int(s["prompt_index"]) - 1                 # 해당 프롬프트의 첫 곡
        shorts[idx] = s
    for t in tracks:
        if t["no"] in shorts:
            t["hook_line"] = shorts[t["no"]]["hook_line"]
            t["shorts_caption"] = shorts[t["no"]]["caption"]
            t["want_short"] = True
            t["hook_line_en"] = shorts[t["no"]].get("hook_line_en", "")
            t["shorts_caption_en"] = shorts[t["no"]].get("caption_en", "")
    slug = re.sub(r"[^a-z0-9-]", "", raw.get("slug", "").lower()) or f"lofi-{w['date'].replace('-', '')}"
    if not slug.startswith("lofi-"):
        slug = "lofi-" + slug
    return {"series": "lofi", "album_title": raw["album_title"], "album_title_en": raw.get("album_title_en", ""),
            "youtube_title": raw["youtube_title"][:100],
            "youtube_title_en": (f"{w.get('emoji', '')} {raw['album_title_en']} | Seoul Weather Lofi · 1 Hour Study Music"[:95]
                                 if raw.get("album_title_en") else ""),
            "thumb_title_en": raw.get("thumb_title_en", ""), "concept_en": raw.get("concept_en", ""), "slug": slug, "concept": raw["concept"],
            "cover_prompt": raw["cover_prompt"], "tags": raw.get("tags", [])[:15], "weather": w,
            "prompts": [p["style"] for p in raw["prompts"][:n]], "tracks": tracks,
            "created": dt.datetime.now().isoformat(timespec="seconds")}


def write_sheet(plan, out):
    w = plan["weather"]
    L = [f"# {plan['youtube_title']}", "",
         f"공개일 날씨: {w['place']} {w['date']}({w['weekday']}) 저녁 {w['evening_ko']} · {w['t_min']}~{w['t_max']}°C", "",
         plan["concept"], "", f"**커버 프롬프트:** `{plan['cover_prompt']}`", "",
         "## Mureka 웹 생성 방법", "커스텀 탭 → 가사 비움 + **기악(연주곡) 켜기** → 음악 스타일에 아래 프롬프트 → 노래 제목에 첫 곡명 → 만들기",
         "결과 2개를 `inbox/<slug>/` 에 곡 번호대로 저장 (예: 프롬프트 1 → 01_a.mp3, 02_b.mp3)", ""]
    for k, style in enumerate(plan["prompts"], 1):
        pair = [t for t in plan["tracks"] if t["prompt"] == k]
        L += ["---", f"## 프롬프트 {k:02d} → 곡 " + ", ".join(f"{t['no']:02d} {t['title']}" for t in pair), "",
              "```", style, "```", ""]
    out.write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", default="tomorrow", choices=["today", "tomorrow"])
    ap.add_argument("--prompts", type=int)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--weather-file", help="날씨 JSON을 직접 지정 (Open-Meteo에 못 닿을 때)")
    ap.add_argument("--raw-file", help="기획 JSON(SCHEMA 형식)을 직접 지정 — API 호출 없이 plan.json 생성")
    a = ap.parse_args()
    bible = yaml.safe_load(BIBLE_FILE.read_text(encoding="utf-8"))
    lofi = bible.get("lofi", {})
    n = a.prompts or lofi.get("prompts_per_release", 10)
    loc = lofi.get("location", {})
    if a.mock:
        w = {"place": "서울", "date": dt.date.today().isoformat(), "weekday": "일", "season": "winter",
             "day_ko": "눈", "day_en": "snow", "evening_ko": "눈", "evening_en": "snow", "emoji": "❄️",
             "t_min": -3, "t_max": 2, "evening_temp": -1, "precip_mm": 3, "precip_prob": 80,
             "snow_cm": 2, "wind_max": 10, "sunset": "17:15"}
        raw = mock(w, n)
    elif a.weather_file:
        w = json.loads(open(a.weather_file, encoding="utf-8").read())
        raw = (json.loads(open(a.raw_file, encoding="utf-8").read()) if a.raw_file
               else call_claude(build_prompt(bible, w, n)))
    else:
        from weather import forecast
        w = forecast(loc.get("lat", 37.5665), loc.get("lon", 126.9780), loc.get("name", "서울"), a.day)
        raw = call_claude(build_prompt(bible, w, n))
    plan = to_plan(raw, w, n)
    d = release_dir(plan["slug"])
    (d / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    write_sheet(plan, d / "lofi_sheet.md")
    print(f"✅ 날씨 로파이 기획 → {d}\n   {plan['youtube_title']}\n   곡 {len(plan['tracks'])}개 (프롬프트 {n}개)")


if __name__ == "__main__":
    main()
