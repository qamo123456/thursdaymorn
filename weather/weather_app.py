import json
import threading
import urllib.error
import urllib.parse
import urllib.request
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Rime fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Heavy drizzle",
    56: "Light freezing drizzle",
    57: "Heavy freezing drizzle",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Light rain showers",
    81: "Rain showers",
    82: "Heavy rain showers",
    85: "Light snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Heavy thunderstorm with hail",
}


def request_json(endpoint, parameters):
    url = f"{endpoint}?{urllib.parse.urlencode(parameters)}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "WeatherApp/1.0"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("The weather service returned an unexpected response.")
    return payload


def fetch_weather(place):
    locations = request_json(
        GEOCODING_URL,
        {"name": place, "count": 5, "language": "en", "format": "json"},
    ).get("results", [])
    if not locations:
        raise ValueError(f"No matching location found for “{place}”.")

    location = locations[0]
    forecast = request_json(
        FORECAST_URL,
        {
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "is_day,precipitation,weather_code,cloud_cover,wind_speed_10m,"
                "wind_direction_10m,wind_gusts_10m"
            ),
            "hourly": (
                "temperature_2m,apparent_temperature,precipitation_probability,"
                "precipitation,weather_code,relative_humidity_2m,"
                "wind_speed_10m,wind_direction_10m"
            ),
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_sum,precipitation_probability_max,"
                "wind_speed_10m_max,sunrise,sunset,uv_index_max"
            ),
            "forecast_days": 10,
            "timezone": "auto",
        },
    )
    if not all(key in forecast for key in ("current", "hourly", "daily")):
        raise ValueError("The weather service returned incomplete forecast data.")

    parts = [location.get("name"), location.get("admin1"), location.get("country")]
    label = ", ".join(dict.fromkeys(part for part in parts if part))
    return label, forecast


def weather_description(code):
    try:
        return WEATHER_CODES.get(int(code), "Unknown conditions")
    except (TypeError, ValueError):
        return "Unknown conditions"


def display_number(value, unit="", digits=0):
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}{unit}"


def compass_direction(degrees):
    if degrees is None:
        return "N/A"
    directions = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")
    direction = directions[int((degrees % 360) / 22.5 + 0.5) % 16]
    return f"{direction} ({degrees:.0f}°)"


def format_time(value):
    try:
        return datetime.fromisoformat(value).strftime("%H:%M")
    except (TypeError, ValueError):
        return "N/A"


class WeatherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Weather Forecast")
        self.root.geometry("1020x760")
        self.root.minsize(820, 620)

        self.location_text = tk.StringVar()
        self.status_text = tk.StringVar(value="Enter a city or postal code to get started.")
        self.place_text = tk.StringVar(value="Weather forecast")
        self.summary_text = tk.StringVar(value="Search for a location to see current conditions.")
        self.current_time_text = tk.StringVar()
        self.detail_values = {}

        self._build_interface()

    def _build_interface(self):
        container = ttk.Frame(self.root, padding=16)
        container.pack(fill="both", expand=True)

        ttk.Label(
            container,
            text="Weather Forecast",
            font=("Segoe UI", 22, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            container,
            text="Current conditions, today's hourly detail, and a 10-day outlook",
        ).pack(anchor="w", pady=(2, 14))

        search = ttk.Frame(container)
        search.pack(fill="x", pady=(0, 8))
        ttk.Label(search, text="Location:").pack(side="left", padx=(0, 8))
        self.location_entry = ttk.Entry(search, textvariable=self.location_text)
        self.location_entry.pack(side="left", fill="x", expand=True)
        self.location_entry.bind("<Return>", self._on_return)
        self.search_button = ttk.Button(
            search,
            text="Get forecast",
            command=self.load_forecast,
        )
        self.search_button.pack(side="left", padx=(8, 0))

        ttk.Label(container, textvariable=self.status_text).pack(
            anchor="w", pady=(0, 8)
        )
        ttk.Label(
            container,
            textvariable=self.place_text,
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w")

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True, pady=(8, 8))

        today_tab = ttk.Frame(notebook, padding=12)
        outlook_tab = ttk.Frame(notebook, padding=12)
        notebook.add(today_tab, text="Today")
        notebook.add(outlook_tab, text="10-day outlook")
        self._build_today_tab(today_tab)
        self._build_outlook_tab(outlook_tab)

        ttk.Label(
            container,
            text="Forecast data provided by Open-Meteo. Temperatures in °C, wind in km/h, precipitation in mm.",
        ).pack(anchor="w")

    def _build_today_tab(self, parent):
        current = ttk.LabelFrame(parent, text="Current conditions", padding=12)
        current.pack(fill="x")
        ttk.Label(
            current,
            textvariable=self.summary_text,
            font=("Segoe UI", 17, "bold"),
        ).pack(anchor="w")
        ttk.Label(current, textvariable=self.current_time_text).pack(
            anchor="w", pady=(2, 10)
        )

        details = ttk.Frame(current)
        details.pack(fill="x")
        labels = (
            ("Feels like", "feels_like"),
            ("Humidity", "humidity"),
            ("Precipitation", "precipitation"),
            ("Cloud cover", "cloud_cover"),
            ("Wind", "wind"),
            ("Wind gusts", "wind_gusts"),
        )
        for index, (caption, key) in enumerate(labels):
            row, column = divmod(index, 3)
            cell = ttk.Frame(details, padding=(0, 3, 18, 3))
            cell.grid(row=row, column=column, sticky="w")
            ttk.Label(cell, text=f"{caption}:").pack(side="left")
            value = tk.StringVar(value="N/A")
            self.detail_values[key] = value
            ttk.Label(cell, textvariable=value, font=("Segoe UI", 9, "bold")).pack(
                side="left", padx=(4, 0)
            )

        ttk.Label(
            parent,
            text="Hourly forecast for the rest of today",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(14, 6))
        columns = (
            "time", "conditions", "temperature", "feels", "rain_chance",
            "precipitation", "humidity", "wind",
        )
        headings = (
            "Time", "Conditions", "Temp", "Feels like", "Rain chance",
            "Precip.", "Humidity", "Wind",
        )
        widths = (72, 150, 70, 80, 90, 75, 80, 100)
        self.hourly_table = self._make_table(parent, columns, headings, widths, height=13)

    def _build_outlook_tab(self, parent):
        ttk.Label(
            parent,
            text="Daily conditions, temperature range, precipitation, wind, UV, and daylight",
        ).pack(anchor="w", pady=(0, 8))
        columns = (
            "date", "conditions", "low", "high", "precipitation",
            "rain_chance", "wind", "uv", "sunrise", "sunset",
        )
        headings = (
            "Day", "Conditions", "Low", "High", "Precip.",
            "Rain chance", "Max wind", "UV max", "Sunrise", "Sunset",
        )
        widths = (92, 148, 58, 58, 82, 92, 82, 65, 72, 72)
        self.daily_table = self._make_table(parent, columns, headings, widths, height=12)

    @staticmethod
    def _make_table(parent, columns, headings, widths, height):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        table = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            height=height,
        )
        for column, heading, width in zip(columns, headings, widths):
            table.heading(column, text=heading)
            table.column(column, width=width, minwidth=48, anchor="center")

        vertical = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return table

    def load_forecast(self):
        place = self.location_text.get().strip()
        if not place:
            messagebox.showinfo("Location needed", "Enter a city or postal code first.")
            self.location_entry.focus_set()
            return

        self.search_button.configure(state="disabled")
        self.status_text.set("Getting location and forecast...")
        threading.Thread(
            target=self._load_in_background,
            args=(place,),
            daemon=True,
        ).start()

    def _on_return(self, event):
        self.load_forecast()
        return "break" if event is not None else None

    def _load_in_background(self, place):
        try:
            result = fetch_weather(place)
            self.root.after(0, self._show_forecast, result)
        except json.JSONDecodeError:
            self.root.after(
                0,
                self._show_error,
                "The weather service returned unreadable data. Please try again.",
            )
        except (
            urllib.error.URLError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
        ) as error:
            self.root.after(0, self._show_error, str(error))

    def _show_error(self, message):
        self.search_button.configure(state="normal")
        self.status_text.set("Forecast could not be loaded.")
        messagebox.showerror("Weather forecast error", message)

    def _show_forecast(self, result):
        self.search_button.configure(state="normal")
        place, forecast = result
        current = forecast["current"]
        units = forecast.get("current_units", {})
        hourly = forecast["hourly"]
        daily = forecast["daily"]

        self.place_text.set(place)
        self.status_text.set("Forecast loaded successfully.")
        self.summary_text.set(
            f"{weather_description(current.get('weather_code'))}  |  "
            f"{display_number(current.get('temperature_2m'), units.get('temperature_2m', '°C'), 1)}"
        )
        self.current_time_text.set(
            f"At {current.get('time', 'unknown local time')} local time"
        )
        self.detail_values["feels_like"].set(
            display_number(current.get("apparent_temperature"), units.get("apparent_temperature", "°C"), 1)
        )
        self.detail_values["humidity"].set(
            display_number(current.get("relative_humidity_2m"), units.get("relative_humidity_2m", "%"))
        )
        self.detail_values["precipitation"].set(
            display_number(current.get("precipitation"), units.get("precipitation", " mm"), 1)
        )
        self.detail_values["cloud_cover"].set(
            display_number(current.get("cloud_cover"), units.get("cloud_cover", "%"))
        )
        self.detail_values["wind"].set(
            f"{display_number(current.get('wind_speed_10m'), units.get('wind_speed_10m', ' km/h'), 1)}, "
            f"{compass_direction(current.get('wind_direction_10m'))}"
        )
        self.detail_values["wind_gusts"].set(
            display_number(current.get("wind_gusts_10m"), units.get("wind_gusts_10m", " km/h"), 1)
        )

        self._fill_hourly(hourly, current.get("time", ""))
        self._fill_daily(daily)

    def _fill_hourly(self, hourly, current_time):
        self.hourly_table.delete(*self.hourly_table.get_children())
        today = current_time.split("T", 1)[0]
        for index, timestamp in enumerate(hourly.get("time", [])):
            if timestamp.split("T", 1)[0] != today or timestamp < current_time:
                continue
            self.hourly_table.insert(
                "",
                "end",
                values=(
                    format_time(timestamp),
                    weather_description(hourly["weather_code"][index]),
                    display_number(hourly["temperature_2m"][index], "°C", 1),
                    display_number(hourly["apparent_temperature"][index], "°C", 1),
                    display_number(hourly["precipitation_probability"][index], "%"),
                    display_number(hourly["precipitation"][index], " mm", 1),
                    display_number(hourly["relative_humidity_2m"][index], "%"),
                    f"{display_number(hourly['wind_speed_10m'][index], ' km/h', 1)}, "
                    f"{compass_direction(hourly['wind_direction_10m'][index])}",
                ),
            )

    def _fill_daily(self, daily):
        self.daily_table.delete(*self.daily_table.get_children())
        dates = daily.get("time", [])
        for index, date_text in enumerate(dates):
            day = datetime.fromisoformat(date_text).strftime("%a %d %b")
            self.daily_table.insert(
                "",
                "end",
                values=(
                    day,
                    weather_description(daily["weather_code"][index]),
                    display_number(daily["temperature_2m_min"][index], "°C", 1),
                    display_number(daily["temperature_2m_max"][index], "°C", 1),
                    display_number(daily["precipitation_sum"][index], " mm", 1),
                    display_number(daily["precipitation_probability_max"][index], "%"),
                    display_number(daily["wind_speed_10m_max"][index], " km/h", 1),
                    display_number(daily["uv_index_max"][index], "", 1),
                    format_time(daily["sunrise"][index]),
                    format_time(daily["sunset"][index]),
                ),
            )


def main():
    root = tk.Tk()
    WeatherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
