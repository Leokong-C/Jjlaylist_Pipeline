"""영어 기본 + 한국어 번역(유튜브 localizations) 문구 — 글로벌 노출용.

plan.json 필드 (없으면 한국어만 사용):
  album_title_en, youtube_title_en, concept_en, thumb_title_en, thumb_chip_en
  tracks[].hook_line_en, tracks[].shorts_caption_en
"""
BRAND_EN = "Seoul Weather Lofi"
TAGS_EN = ["lofi", "lofi hip hop", "study music", "focus music", "chill beats",
           "no lyrics", "Seoul", "Seoul Weather Lofi", "winter lofi", "1 hour study music"]


def has_en(plan) -> bool:
    return bool(plan.get("youtube_title_en") or plan.get("series") == "archive")


def tags(plan, base):
    return list(dict.fromkeys([*TAGS_EN, *base]))[:30] if has_en(plan) else base


def album_title_en(plan):
    if plan.get("youtube_title_en"):
        return plan["youtube_title_en"][:100]
    w = plan.get("weather", {})
    return f"{w.get('emoji', '')} {plan.get('album_title_en', '')} | {BRAND_EN} · 1 Hour Study Music (No Lyrics)".strip()[:100]


def album_head_en(plan):
    w = plan.get("weather", {})
    when = f" ({w['date']})" if w.get("date") else ""
    return (f"{plan.get('concept_en', '').strip()}\n\n"
            f"🎧 1 hour · about 20 instrumental lofi tracks · no lyrics\n"
            f"🌦 Planned from Seoul's real weather forecast for the publish day{when}\n"
            f"🌙 New playlist at 9 PM KST · Shorts & Reels every day\n"
            f"Music made with Mureka AI, curated and mastered by a human. Art: AI-generated, edited.")


def album_desc_en(plan, ko_desc):
    return f"{album_head_en(plan)}\n\n——— 한국어 ———\n{ko_desc}"[:5000]


def short_title_en(plan, t):
    return f"{t.get('hook_line_en') or t['title']} | {BRAND_EN} - {t['title']}"[:100]


def short_desc_en(plan, t, ko_caption, link_line):
    yt_link = link_line.replace("1시간 플레이리스트", "1-hour playlist").replace("풀앨범", "Full album").replace("채널", "channel")
    return (f"{t.get('shorts_caption_en', '')}\n{ko_caption}\n\n{yt_link}"
            f"#shorts #lofi #studymusic #SeoulWeatherLofi #로파이 #공부음악")[:5000]


def localized(title_en, desc_en, title_ko, desc_ko):
    """videos.insert/update 용 snippet 일부 + localizations."""
    return ({"title": title_en[:100], "description": desc_en[:5000], "defaultLanguage": "en"},
            {"ko": {"title": title_ko[:100], "description": desc_ko[:5000]}})
