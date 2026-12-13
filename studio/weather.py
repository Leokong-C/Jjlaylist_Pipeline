"""
weather.py · 날씨 로파이용 날씨 읽기 (Open-Meteo, API 키 불필요)

  python weather.py                 # 내일(공개일) 날씨 요약 출력
  python weather.py --day today
"""
import argparse, datetime as dt, json
import requests

KST = dt.timezone(dt.timedelta(hours=9))
WMO = {
    0: ("맑음", "clear", "☀️"), 1: ("대체로 맑음", "mostly clear", "🌤"), 2: ("구름 조금", "partly cloudy", "⛅"),
    3: ("흐림", "overcast", "☁️"), 45: ("안개", "fog", "🌫"), 48: ("서리 안개", "freezing fog", "🌫"),
    51: ("약한 이슬비", "light drizzle", "🌦"), 53: ("이슬비", "drizzle", "🌦"), 55: ("짙은 이슬비", "dense drizzle", "🌧"),
    56: ("어는 이슬비", "freezing drizzle", "🌧"), 57: ("어는 이슬비", "freezing drizzle", "🌧"),
    61: ("약한 비", "light rain", "🌧"), 63: ("비", "rain", "🌧"), 65: ("강한 비", "heavy rain", "🌧"),
    66: ("어는 비", "freezing rain", "🌧"), 67: ("어는 비", "freezing rain", "🌧"),
    71: ("약한 눈", "light snow", "🌨"), 73: ("눈", "snow", "❄️"), 75: ("함박눈", "heavy snow", "❄️"), 77: ("싸락눈", "snow grains", "🌨"),
    80: ("소나기", "rain showers", "🌦"), 81: ("소나기", "rain showers", "🌧"), 82: ("강한 소나기", "violent showers", "⛈"),
    85: ("눈 소나기", "snow showers", "🌨"), 86: ("강한 눈 소나기", "heavy snow showers", "❄️"),
    95: ("뇌우", "thunderstorm", "⛈"), 96: ("우박 뇌우", "thunderstorm with hail", "⛈"), 99: ("우박 뇌우", "thunderstorm with hail", "⛈"),
}


def forecast(lat=37.5665, lon=126.9780, place="서울", day="tomorrow") -> dict:
    r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=20, params={
        "latitude": lat, "longitude": lon, "timezone": "Asia/Seoul", "forecast_days": 3,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,snowfall_sum,wind_speed_10m_max,sunset",
        "hourly": "weather_code,temperature_2m"})
    r.raise_for_status()
    j = r.json()
    i = 0 if day == "today" else 1
    dly = {k: v[i] for k, v in j["daily"].items()}
    date = dly["time"]
    # 저녁(18~23시) 대표 날씨 — 영상이 21시에 공개되므로
    hrs = [(t, c, tt) for t, c, tt in zip(j["hourly"]["time"], j["hourly"]["weather_code"], j["hourly"]["temperature_2m"])
           if t.startswith(date) and 18 <= int(t[11:13]) <= 23]
    eve_code = max((c for _, c, _ in hrs), default=dly["weather_code"])
    eve_temp = round(sum(tt for *_, tt in hrs) / len(hrs), 1) if hrs else None
    ko, en, emoji = WMO.get(dly["weather_code"], ("날씨", "weather", "🌙"))
    eko, een, eemoji = WMO.get(eve_code, (ko, en, emoji))
    d = dt.date.fromisoformat(date)
    season = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
              6: "summer", 7: "summer", 8: "summer"}.get(d.month, "autumn")
    return {"place": place, "date": date, "weekday": "월화수목금토일"[d.weekday()], "season": season,
            "day_ko": ko, "day_en": en, "evening_ko": eko, "evening_en": een, "emoji": eemoji,
            "t_min": dly["temperature_2m_min"], "t_max": dly["temperature_2m_max"], "evening_temp": eve_temp,
            "precip_mm": dly["precipitation_sum"], "precip_prob": dly["precipitation_probability_max"],
            "snow_cm": dly["snowfall_sum"], "wind_max": dly["wind_speed_10m_max"], "sunset": dly["sunset"][11:16]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--day", default="tomorrow")
    print(json.dumps(forecast(day=ap.parse_args().day), ensure_ascii=False, indent=1))
