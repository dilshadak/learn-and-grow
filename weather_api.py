import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def get_weather(city: str, days: int = 3) -> dict:
    # 1. Convert city name -> latitude & longitude
    geo_resp = requests.get(
        GEOCODE_URL,
        params={"name": city, "count": 1, "language": "en", "format": "json"},
        timeout=10,
    )
    geo_resp.raise_for_status()
    results = geo_resp.json().get("results")
    if not results:
        raise ValueError(f"City '{city}' not found.")

    loc = results[0]

    # 2. Fetch current conditions + multi-day forecast
    weather_resp = requests.get(
        FORECAST_URL,
        params={
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "forecast_days": days,
            "timezone": "auto",
        },
        timeout=10,
    )
    weather_resp.raise_for_status()
    data = weather_resp.json()

    return {
        "location": f"{loc['name']}, {loc.get('country', '')}".strip(", "),
        "current": data["current"],
        "daily": data["daily"],
    }


if __name__ == "__main__":
    weather = get_weather("Pune", days=3)

    curr = weather["current"]
    print(f"=== {weather['location']} ===")
    print(f"Temperature : {curr['temperature_2m']} °C (Feels like {curr['apparent_temperature']} °C)")
    print(f"Humidity    : {curr['relative_humidity_2m']}%")
    print(f"Wind Speed  : {curr['wind_speed_10m']} km/h\n")

    print("3-Day Forecast:")
    daily = weather["daily"]
    for i, date in enumerate(daily["time"]):
        print(
            f"  {date}: {daily['temperature_2m_min'][i]}°C – {daily['temperature_2m_max'][i]}°C "
            f"(Rain: {daily['precipitation_sum'][i]} mm)"
        )