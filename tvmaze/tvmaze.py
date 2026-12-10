"""Search TVmaze shows from the command line.

Run ``python tvmaze.py "The Office"`` or start without a query to be prompted.
"""

import argparse
import json
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://api.tvmaze.com/search/shows"
USER_AGENT = "TVmazeShowFinder/1.0"


class TvmazeError(Exception):
    """Raised when a TVmaze request fails or returns invalid data."""


def search_shows(query: str) -> list[dict[str, Any]]:
    request = Request(
        f"{API_URL}?{urlencode({'q': query})}",
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    try:
        with urlopen(request, timeout=15) as response:
            results = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code == 429:
            message = "TVmaze rate limit reached. Wait a moment and try again."
        else:
            message = f"TVmaze returned HTTP {error.code}."
        raise TvmazeError(message) from error
    except URLError as error:
        raise TvmazeError(f"Could not connect to TVmaze: {error.reason}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise TvmazeError("TVmaze returned an invalid response.") from error

    if not isinstance(results, list):
        raise TvmazeError("TVmaze returned an unexpected response.")
    return [
        result["show"]
        for result in results
        if isinstance(result, dict) and isinstance(result.get("show"), dict)
    ]


def format_rating(show: dict[str, Any]) -> str:
    average = (show.get("rating") or {}).get("average")
    return f"{average:.1f} / 10" if isinstance(average, (int, float)) else "Not rated"


def format_schedule(show: dict[str, Any]) -> str:
    schedule = show.get("schedule") or {}
    days = schedule.get("days") or []
    time = schedule.get("time")
    if not days and not time:
        return "Not listed"

    parts = [", ".join(days)] if days else []
    if time:
        parts.append(f"at {time}")

    network = show.get("network") or {}
    web_channel = show.get("webChannel") or {}
    network_country = network.get("country") or {}
    channel_country = web_channel.get("country") or {}
    timezone = network_country.get("timezone") or channel_country.get("timezone")
    airtime = " ".join(parts)
    return f"{airtime} ({timezone})" if timezone else airtime


def choose_show(shows: list[dict[str, Any]]) -> dict[str, Any] | None:
    for index, show in enumerate(shows, start=1):
        premiered = show.get("premiered") or "Premiere date not listed"
        print(f"{index}. {show.get('name', 'Untitled show')} — {premiered}; "
              f"rating: {format_rating(show)}")

    if len(shows) == 1:
        return shows[0]

    while True:
        choice = input("Choose a show number, or q to quit: ").strip().casefold()
        if choice in {"q", "quit"}:
            return None
        try:
            selected_index = int(choice) - 1
        except ValueError:
            print("Enter a number from the list, or q to quit.")
            continue
        if 0 <= selected_index < len(shows):
            return shows[selected_index]
        print(f"Choose a number between 1 and {len(shows)}.")


def print_show_details(show: dict[str, Any]) -> None:
    runtime = show.get("averageRuntime")
    if runtime is None:
        runtime = show.get("runtime")
    runtime_text = f"{runtime} minutes" if runtime is not None else "Not listed"
    network = show.get("network") or {}
    web_channel = show.get("webChannel") or {}
    channel = network.get("name") or web_channel.get("name") or "Not listed"
    genres = ", ".join(show.get("genres") or []) or "Not listed"

    print(f"\n{show.get('name', 'Untitled show')}")
    print("-" * len(show.get("name", "Untitled show")))
    print(f"Rating: {format_rating(show)}")
    print(f"Airtime: {format_schedule(show)}")
    print(f"Episode runtime: {runtime_text}")
    print(f"Network / platform: {channel}")
    print(f"Genres: {genres}")
    print(f"Language: {show.get('language') or 'Not listed'}")
    print(f"Status: {show.get('status') or 'Not listed'}")
    print(f"Premiered: {show.get('premiered') or 'Not listed'}")
    if show.get("ended"):
        print(f"Ended: {show['ended']}")
    if show.get("url"):
        print(f"TVmaze: {show['url']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Search TVmaze for a show.")
    parser.add_argument("query", nargs="?", help="show title to search for")
    query = (parser.parse_args().query or input("Show name: ")).strip()
    if not query:
        parser.error("enter a show name to search")

    try:
        shows = search_shows(query)
    except TvmazeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if not shows:
        print("No shows found. Try another title.")
        return 0

    selected_show = choose_show(shows)
    if selected_show is not None:
        print_show_details(selected_show)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
