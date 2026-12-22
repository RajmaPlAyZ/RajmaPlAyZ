"""Update only the numeric fields in the two profile cards."""
import json
import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from itertools import groupby
from pathlib import Path
from urllib.request import Request, urlopen

QUERY = """query($user: String!, $cursor: String, $start: DateTime!, $end: DateTime!) {
  user(login: $user) {
    contributionsCollection(from: $start, to: $end) { contributionYears contributionCalendar {
      totalContributions
      weeks { contributionDays { date contributionCount } }
    } }
    repositories(first:100,after:$cursor,privacy:PUBLIC,ownerAffiliations:OWNER) {
      nodes { isFork primaryLanguage { name } }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""


def query(document, **variables):
    payload = json.dumps({"query": document, "variables": variables}).encode()
    request = Request("https://api.github.com/graphql", data=payload, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Content-Type": "application/json",
    })
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"][0]["message"])
    return result["data"]["user"]


def lifetime(user, years):
    # Use whole calendar years so the rolling window is never counted twice.
    fields = "".join(
        f'year{y}: contributionsCollection(from:"{y}-01-01T00:00:00Z", to:"{y}-12-31T23:59:59Z")'
        '{ contributionCalendar { totalContributions } }' for y in years
    )
    if not fields:
        return 0
    totals = query("query($user: String!) { user(login: $user) {" + fields + "} }", user=user)
    return sum(totals[f"year{y}"]["contributionCalendar"]["totalContributions"] for y in years)


def read_stats():
    # Match the profile's 53 Sunday-based columns, including today's India date.
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    start = today - timedelta(weeks=52, days=(today.weekday() + 1) % 7)
    variables = {"user": os.environ["GITHUB_REPOSITORY_OWNER"],
                 "start": f"{start}T00:00:00Z", "end": f"{today}T23:59:59Z"}
    repos = []
    while True:
        user = query(QUERY, **variables)
        page = user["repositories"]
        repos.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            activity = user["contributionsCollection"]
            return activity["contributionCalendar"], repos, lifetime(variables["user"], activity["contributionYears"])
        variables["cursor"] = page["pageInfo"]["endCursor"]


def metrics(calendar, repos, all_time):
    counts = [d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]]
    if not counts or sum(counts) != calendar["totalContributions"]:
        raise ValueError("Incomplete contribution calendar")
    streak = max((sum(1 for _ in days) for active, days in groupby(counts, bool) if active), default=0)
    original = [r for r in repos if not r["isFork"]]
    languages = {r["primaryLanguage"]["name"] for r in original if r["primaryLanguage"]}
    return {
        "activity": {"lifetime": all_time, "total": sum(counts), "active": sum(map(bool, counts)), "streak": streak},
        "repositories": {"total": len(repos), "original": len(original), "languages": len(languages)},
    }


def update(stats):
    for card, values in stats.items():
        path = Path("assets") / f"{card}.svg"
        svg = path.read_text(encoding="utf-8")
        for field, value in values.items():
            svg, matches = re.subn(f'(<text id="{field}"[^>]*>)[0-9,]+</text>',
                                   rf'\g<1>{value:,}</text>', svg)
            if matches != 1:
                raise ValueError(f"Missing or duplicate field {field} in {path}")
        path.write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    update(metrics(*read_stats()))
