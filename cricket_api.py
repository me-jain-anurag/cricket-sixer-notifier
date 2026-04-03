"""
CricketData.org API wrapper.
Handles all interactions with the CricAPI v1 endpoints.
"""

import logging
import requests
from config import CRICKET_API_KEY, CRICKET_API_BASE, SERIES_FILTER

logger = logging.getLogger("cricket_api")


class CricketAPIError(Exception):
    """Raised when the Cricket Data API returns an error."""
    pass


def _get(endpoint: str, params: dict | None = None) -> dict:
    """Make an authenticated GET request to the CricAPI."""
    url = f"{CRICKET_API_BASE}/{endpoint}"
    all_params = {"apikey": CRICKET_API_KEY, "offset": 0}
    if params:
        all_params.update(params)

    try:
        resp = requests.get(url, params=all_params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        raise CricketAPIError(f"Request failed: {e}")

    if data.get("status") != "success":
        info = data.get("info", data.get("reason", "Unknown error"))
        raise CricketAPIError(f"API error: {info}")

    return data


# ─────────────────────────────────────────────────────────────
#  Series
# ─────────────────────────────────────────────────────────────

def get_series() -> list[dict]:
    """
    Fetch all current/upcoming series.
    Returns list of dicts with: id, name, startDate, endDate, odi, t20, test
    """
    data = _get("series")
    return data.get("data", [])


def get_series_filtered() -> list[dict]:
    """
    Fetch series filtered by SERIES_FILTER keywords.
    If no filter is set, returns all series.
    """
    all_series = get_series()
    if not SERIES_FILTER:
        return all_series

    filtered = []
    for series in all_series:
        name = series.get("name", "").lower()
        if any(keyword in name for keyword in SERIES_FILTER):
            filtered.append(series)
    return filtered


# ─────────────────────────────────────────────────────────────
#  Live / Current Matches
# ─────────────────────────────────────────────────────────────

def get_current_matches() -> list[dict]:
    """
    Fetch all currently live matches.
    Each match has: id, name, status, score[], series_id, matchType, etc.
    """
    data = _get("currentMatches")
    matches = data.get("data", [])
    # Filter out completed/upcoming — keep only live
    return [m for m in matches if m.get("matchStarted") and not m.get("matchEnded")]


# Common abbreviation → full name mappings for series matching
SERIES_ALIASES = {
    "ipl": ["indian premier league", "ipl"],
    "wc": ["world cup", "wc"],
    "world cup": ["world cup", "wc"],
    "bgt": ["border-gavaskar", "border gavaskar", "bgt"],
    "ashes": ["ashes"],
    "psl": ["pakistan super league", "psl"],
    "bbl": ["big bash league", "big bash", "bbl"],
    "cpl": ["caribbean premier league", "cpl"],
    "wtc": ["world test championship", "wtc"],
    "asia cup": ["asia cup"],
    "ct": ["champions trophy", "ct"],
}


def _expand_filter_keywords(keywords: list[str]) -> list[str]:
    """Expand abbreviations into all possible matching strings."""
    expanded = set()
    for kw in keywords:
        kw_lower = kw.lower()
        # Add the keyword itself
        expanded.add(kw_lower)
        # Add any alias expansions
        if kw_lower in SERIES_ALIASES:
            expanded.update(SERIES_ALIASES[kw_lower])
    return list(expanded)


def get_live_matches() -> list[dict]:
    """
    Get live matches filtered by series keywords.
    If no SERIES_FILTER is set, returns ALL live matches.
    Expands common abbreviations (e.g., IPL → Indian Premier League).
    """
    matches = get_current_matches()
    if not SERIES_FILTER:
        return matches

    expanded_keywords = _expand_filter_keywords(SERIES_FILTER)

    filtered = []
    for match in matches:
        match_name = match.get("name", "").lower()
        series_name = match.get("series_id", "").lower() if isinstance(match.get("series_id"), str) else ""
        combined = f"{match_name} {series_name}"
        if any(keyword in combined for keyword in expanded_keywords):
            filtered.append(match)
    return filtered


# ─────────────────────────────────────────────────────────────
#  Scorecard (Ball-by-ball detection via scorecard comparison)
# ─────────────────────────────────────────────────────────────

def get_match_scorecard(match_id: str) -> dict:
    """
    Fetch the full scorecard for a match.
    Returns the raw API response data.
    """
    data = _get("match_scorecard", {"id": match_id})
    return data.get("data", {})


def get_match_info(match_id: str) -> dict:
    """
    Fetch basic match info.
    """
    data = _get("match_info", {"id": match_id})
    return data.get("data", {})


# ─────────────────────────────────────────────────────────────
#  Ball-by-Ball (Fantasy API)
# ─────────────────────────────────────────────────────────────

def get_match_bbb(match_id: str) -> dict:
    """
    Fetch ball-by-ball data for a match (Fantasy API).
    Returns the raw API response data.
    """
    try:
        data = _get("match_bbb", {"id": match_id})
        return data.get("data", {})
    except CricketAPIError:
        # Ball-by-ball might not be available on the free plan for all matches
        # Fall back to scorecard-based detection
        logger.debug(f"Ball-by-ball not available for {match_id}, using scorecard")
        return {}


# ─────────────────────────────────────────────────────────────
#  Score parsing utilities
# ─────────────────────────────────────────────────────────────

def parse_score_string(score_list: list[dict]) -> str:
    """
    Parse the score array from currentMatches into a readable string.
    Input format:  [{"r": 205, "w": 3, "o": 18.2, "inning": "Team A Inning 1"}, ...]
    Output format: "Team A: 205/3 (18.2 ov)"
    """
    if not score_list:
        return "Score unavailable"

    parts = []
    for s in score_list:
        inning = s.get("inning", "Unknown")
        # Clean up inning name (remove " Inning 1" etc.)
        team = inning.replace(" Inning 1", "").replace(" Inning 2", " (2nd)")
        runs = s.get("r", 0)
        wickets = s.get("w", 0)
        overs = s.get("o", 0)
        parts.append(f"{team}: {runs}/{wickets} ({overs} ov)")

    return " | ".join(parts)


def extract_match_teams(match: dict) -> tuple[str, str]:
    """Extract team names from a match dict."""
    teams = match.get("teams", [])
    if len(teams) >= 2:
        return teams[0], teams[1]
    name = match.get("name", "Unknown vs Unknown")
    if " vs " in name:
        parts = name.split(" vs ", 1)
        return parts[0].strip(), parts[1].strip()
    return "Team A", "Team B"
