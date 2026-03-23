from src.skills.base import PebbleBaseSkill


class WeatherSkill(PebbleBaseSkill):
    """Get current weather and forecasts via wttr.in or Open-Meteo."""

    name = "weather"
    description = "Get current weather and forecasts for any location. Use when: user asks about weather, temperature, or forecasts."

    def run(self, location: str = "", **kwargs):
        if not location:
            location = "London"

        r = subprocess.run(  # type: ignore[name-defined]
            ["curl", "-s", f"wttr.in/{location}?format=j1"],
            capture_output=True,
            text=True,
            timeout=10,
        )

        if r.returncode != 0:
            return f"Weather unavailable: {r.stderr}"

        import json

        try:
            data = json.loads(r.stdout)
            current = data.get("current_condition", [{}])[0]
            temp = current.get("temp_C", "N/A")
            condition = current.get("weatherDesc", [{}])[0].get("value", "N/A")
            humidity = current.get("humidity", "N/A")
            wind = current.get("windspeedKmph", "N/A")

            return f"🌤️ **{location}**\n\nTemperature: {temp}°C\nCondition: {condition}\nHumidity: {humidity}%\nWind: {wind} km/h"
        except json.JSONDecodeError:
            return r.stdout[:500]
