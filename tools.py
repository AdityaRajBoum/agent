

def getCurrentTime():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def getWeatherStatus(city):
    import requests
    import os

    api_key = os.getenv("WEATHER_API_KEY")

    if not api_key:
        return "ERROR: WEATHER_API_KEY is not set."

    url = "https://api.openweathermap.org/data/2.5/weather"

    try:
        response = requests.get(
            url,
            params={
                "q": city,
                "appid": api_key,
                "units": "metric"
            },
            timeout=10
        )

        response.raise_for_status()
        data = response.json()

        return (
            f"Weather in {data['name']}: "
            f"{data['weather'][0]['description']}, "
            f"temperature {data['main']['temp']}°C, "
            f"feels like {data['main']['feels_like']}°C, "
            f"humidity {data['main']['humidity']}%, "
            f"wind speed {data['wind']['speed']} m/s."
        )

    except requests.RequestException as e:
        return f"Weather API request failed: {e}"
    except (KeyError, IndexError, ValueError) as e:
        return f"Invalid weather API response: {e}"


def getUserCity():
    return "Hyderabad"


Tool_Definitions = [
    {
        "type": "function",
        "name": "getWeatherStatus",
        "description": "Get the current weather for a specified city.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "The city to get weather for."
                }
            },
            "required": ["city"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "getCurrentTime",
        "description": "Get the current local system time.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "getUserCity",
        "description": (
            "Get the user's current city. "
            "Use this when the user asks for location-dependent "
            "information without specifying a city."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False
        },
        "strict": True
    }
]


available_functions = {
    "getWeatherStatus": getWeatherStatus,
    "getCurrentTime": getCurrentTime,
    "getUserCity": getUserCity
}
