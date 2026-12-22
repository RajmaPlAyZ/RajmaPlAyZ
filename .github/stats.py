"""Update only the numeric fields in the two profile cards."""
import json
import os
import re
from itertools import groupby
from pathlib import Path
from urllib.request import Request, urlopen

QUERY = """query($user: String!, $cursor: String) {
  user(login: $user) {
    contributionsCollection { contributionCalendar {
      totalContributions
      weeks { contributionDays { date contributionCount } }
    } }
    repositories(first:100,after:$cursor,privacy:PUBLIC,ownerAffiliations:OWNER) {
      nodes { isFork primaryLanguage { name } }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""


def read_stats():
    variables = {"user": os.environ["GITHUB_REPOSITORY_OWNER"]}
    repos = []
    while True:
        payload = json.dumps({"query": QUERY, "variables": variables}).encode()
        request = Request("https://api.github.com/graphql", data=payload, headers={
            "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
            "Content-Type": "application/json",
        })
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result.get("errors"):
            raise RuntimeError(result["errors"][0]["message"])
        user = result["data"]["user"]
        page = user["repositories"]
        repos.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            return user["contributionsCollection"]["contributionCalendar"], repos
        variables["cursor"] = page["pageInfo"]["endCursor"]


def metrics(calendar, repos):
    counts = [d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]]
    if not counts or sum(counts) != calendar["totalContributions"]:
        raise ValueError("Incomplete contribution calendar")
    streak = max((sum(1 for _ in days) for active, days in groupby(counts, bool) if active), default=0)
    original = [r for r in repos if not r["isFork"]]
    languages = {r["primaryLanguage"]["name"] for r in original if r["primaryLanguage"]}
    return {
        "activity": {"total": sum(counts), "active": sum(map(bool, counts)), "streak": streak},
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
