"""
Match monitor — the heart of Cricket Sixer Notifier.
Polls live matches, detects sixes (and optionally fours/wickets),
and fires notifications.

API Budget Strategy (free plan = 100 calls/day):
- currentMatches: called once every DISCOVERY_INTERVAL cycles to find live matches
- match_scorecard: called once per match per cycle to detect boundary changes
- match_bbb: SKIPPED entirely (wastes hits, rarely available on free plan)
- Default poll interval: 120s → ~30 calls/hour for 1 match → 4h match = ~120 calls
"""

import logging
import time
import signal
import sys
from datetime import datetime

from cricket_api import (
    get_live_matches,
    get_match_scorecard,
    parse_score_string,
    extract_match_teams,
    CricketAPIError,
)
from notifier import send_notification
from config import POLL_INTERVAL, NOTIFY_ON_FOURS, NOTIFY_ON_WICKETS, SERIES_FILTER

logger = logging.getLogger("monitor")

# How often to re-fetch the match list (in multiples of POLL_INTERVAL)
# e.g., if POLL_INTERVAL=120 and DISCOVERY_INTERVAL=5, match list refreshes every 10 min
DISCOVERY_INTERVAL = 5


class APIBudget:
    """Tracks daily API call usage to avoid getting blocked."""

    def __init__(self, daily_limit: int = 100):
        self.daily_limit = daily_limit
        self.calls_made = 0
        self.warned = False

    def use(self, count: int = 1):
        self.calls_made += count
        remaining = self.daily_limit - self.calls_made
        if remaining <= 20 and not self.warned:
            logger.warning(
                f"⚠️  API budget low: ~{remaining} calls remaining today. "
                f"Consider increasing POLL_INTERVAL."
            )
            self.warned = True
        if remaining <= 5:
            logger.error(
                f"🛑 API budget nearly exhausted ({remaining} left). "
                f"Pausing to avoid getting blocked."
            )
            return False
        return True

    @property
    def remaining(self):
        return max(0, self.daily_limit - self.calls_made)


class MatchState:
    """Tracks the state of a single match to detect new events."""

    def __init__(self, match_id: str, match_name: str):
        self.match_id = match_id
        self.match_name = match_name
        self.known_sixes: int = 0
        self.known_fours: int = 0
        self.known_wickets: int = 0
        self.initialized: bool = False

    def __repr__(self):
        return f"MatchState({self.match_name})"


class Monitor:
    """Main monitoring loop."""

    def __init__(self):
        self.running = False
        self.match_states: dict[str, MatchState] = {}
        self.budget = APIBudget(daily_limit=100)
        self.cached_matches: list[dict] = []
        self.cycle_count = 0
        self._setup_signal_handlers()

    def _setup_signal_handlers(self):
        """Allow graceful shutdown on Ctrl+C."""
        signal.signal(signal.SIGINT, self._shutdown)
        signal.signal(signal.SIGTERM, self._shutdown)

    def _shutdown(self, signum, frame):
        print("\n\n🛑 Shutting down gracefully...")
        self.running = False

    def _format_six_message(
        self,
        batsman: str,
        bowler: str,
        match_name: str,
        score: str,
    ) -> str:
        """Format a beautiful six notification message."""
        now = datetime.now().strftime("%I:%M %p")
        msg = f"🏏💥 SIX!\n\n🏟️ {match_name}\n"
        if batsman:
            msg += f"🏏 {batsman} smashed a SIX!\n"
        if bowler:
            msg += f"🎯 Bowler: {bowler}\n"
        msg += f"📊 {score}\n⏰ {now}"
        return msg

    def _format_four_message(
        self,
        batsman: str,
        bowler: str,
        match_name: str,
        score: str,
    ) -> str:
        """Format a four notification message."""
        now = datetime.now().strftime("%I:%M %p")
        msg = f"🏏✨ FOUR!\n\n🏟️ {match_name}\n"
        if batsman:
            msg += f"🏏 {batsman} hit a FOUR!\n"
        if bowler:
            msg += f"🎯 Bowler: {bowler}\n"
        msg += f"📊 {score}\n⏰ {now}"
        return msg

    def _format_wicket_message(
        self,
        batsman: str,
        bowler: str,
        match_name: str,
        score: str,
        dismissal: str = "",
    ) -> str:
        """Format a wicket notification message."""
        now = datetime.now().strftime("%I:%M %p")
        msg = f"🚨 WICKET!\n\n🏟️ {match_name}\n"
        if batsman:
            msg += f"❌ {batsman} is OUT!\n"
        if dismissal:
            msg += f"📋 {dismissal}\n"
        if bowler:
            msg += f"🎯 Bowler: {bowler}\n"
        msg += f"📊 {score}\n⏰ {now}"
        return msg

    def _detect_events_from_scorecard(
        self, state: MatchState, scorecard: dict, match: dict
    ):
        """
        Detect sixes/fours/wickets by comparing current scorecard totals
        against the last known state.
        """
        match_name = match.get("name", state.match_name)
        score_str = parse_score_string(match.get("score", []))

        # Parse scorecard innings
        scorecard_data = scorecard if isinstance(scorecard, dict) else {}
        innings_list = scorecard_data.get("scorecard", [])
        if not innings_list:
            innings_list = scorecard_data.get("innings", [])

        total_sixes = 0
        total_fours = 0
        total_wickets = 0
        last_six_batsman = ""
        last_four_batsman = ""
        last_wicket_batsman = ""
        last_bowler = ""

        for innings in innings_list:
            batting = innings.get("batting", [])
            for bat in batting:
                sixes = bat.get("6s", bat.get("sixes", 0))
                fours = bat.get("4s", bat.get("fours", 0))
                if isinstance(sixes, int):
                    total_sixes += sixes
                if isinstance(fours, int):
                    total_fours += fours
                if sixes and isinstance(sixes, int):
                    last_six_batsman = bat.get("batsman", {})
                    if isinstance(last_six_batsman, dict):
                        last_six_batsman = last_six_batsman.get("name", "Unknown")
                if fours and isinstance(fours, int):
                    last_four_batsman = bat.get("batsman", {})
                    if isinstance(last_four_batsman, dict):
                        last_four_batsman = last_four_batsman.get("name", "Unknown")

            bowling = innings.get("bowling", [])
            for bowl in bowling:
                wickets = bowl.get("w", bowl.get("wickets", 0))
                if isinstance(wickets, int):
                    total_wickets += wickets
                if wickets and isinstance(wickets, int):
                    last_bowler = bowl.get("bowler", {})
                    if isinstance(last_bowler, dict):
                        last_bowler = last_bowler.get("name", "Unknown")

            for bat in batting:
                dismissal = bat.get("dismissal", bat.get("dismissal-text", ""))
                if dismissal and str(dismissal).lower() not in ["not out", "batting", ""]:
                    wkt_batsman = bat.get("batsman", {})
                    if isinstance(wkt_batsman, dict):
                        last_wicket_batsman = wkt_batsman.get("name", "Unknown")
                    elif isinstance(wkt_batsman, str):
                        last_wicket_batsman = wkt_batsman

        # First time — record baseline, don't notify
        if not state.initialized:
            state.known_sixes = total_sixes
            state.known_fours = total_fours
            state.known_wickets = total_wickets
            state.initialized = True
            logger.info(
                f"📊 Baseline for {match_name}: "
                f"{total_sixes} 6s, {total_fours} 4s, {total_wickets} wkts"
            )
            return

        # Detect new sixes
        new_sixes = total_sixes - state.known_sixes
        if new_sixes > 0:
            for _ in range(new_sixes):
                msg = self._format_six_message(
                    batsman=last_six_batsman if isinstance(last_six_batsman, str) else "",
                    bowler=last_bowler if isinstance(last_bowler, str) else "",
                    match_name=match_name,
                    score=score_str,
                )
                logger.info(f"💥 SIX detected in {match_name}!")
                send_notification(msg)
            state.known_sixes = total_sixes

        # Detect new fours
        if NOTIFY_ON_FOURS:
            new_fours = total_fours - state.known_fours
            if new_fours > 0:
                for _ in range(new_fours):
                    msg = self._format_four_message(
                        batsman=last_four_batsman if isinstance(last_four_batsman, str) else "",
                        bowler=last_bowler if isinstance(last_bowler, str) else "",
                        match_name=match_name,
                        score=score_str,
                    )
                    logger.info(f"✨ FOUR detected in {match_name}!")
                    send_notification(msg)
                state.known_fours = total_fours

        # Detect wickets
        if NOTIFY_ON_WICKETS:
            new_wickets = total_wickets - state.known_wickets
            if new_wickets > 0:
                for _ in range(new_wickets):
                    msg = self._format_wicket_message(
                        batsman=last_wicket_batsman if isinstance(last_wicket_batsman, str) else "",
                        bowler=last_bowler if isinstance(last_bowler, str) else "",
                        match_name=match_name,
                        score=score_str,
                    )
                    logger.info(f"🚨 WICKET detected in {match_name}!")
                    send_notification(msg)
                state.known_wickets = total_wickets

    def _process_match(self, match: dict):
        """Process a single live match — fetch scorecard and detect events."""
        match_id = match.get("id", "")
        match_name = match.get("name", "Unknown Match")

        if not match_id:
            return

        # Get or create state for this match
        if match_id not in self.match_states:
            self.match_states[match_id] = MatchState(match_id, match_name)
            logger.info(f"🆕 Now monitoring: {match_name}")

        state = self.match_states[match_id]

        # Check API budget before making calls
        if not self.budget.use():
            return

        try:
            scorecard = get_match_scorecard(match_id)
            if scorecard:
                self._detect_events_from_scorecard(state, scorecard, match)
        except CricketAPIError as e:
            logger.warning(f"⚠️ Error fetching data for {match_name}: {e}")

    def _cleanup_ended_matches(self, live_match_ids: set[str]):
        """Remove state for matches that are no longer live."""
        ended = [mid for mid in self.match_states if mid not in live_match_ids]
        for mid in ended:
            name = self.match_states[mid].match_name
            logger.info(f"🏁 Match ended: {name}")
            del self.match_states[mid]

    def run(self):
        """Main monitoring loop."""
        self.running = True

        filter_text = ", ".join(SERIES_FILTER) if SERIES_FILTER else "ALL matches"
        print(f"\n🏏 Cricket Sixer Notifier is running!")
        print(f"📡 Monitoring: {filter_text}")
        print(f"⏱️  Polling every {POLL_INTERVAL} seconds")
        print(f"📱 Notifications via: {__import__('config').NOTIFICATION_METHOD}")
        print(f"💰 API budget: {self.budget.daily_limit} calls/day")
        print(f"   Press Ctrl+C to stop\n")

        while self.running:
            try:
                self.cycle_count += 1

                # Discover live matches periodically (not every cycle)
                if self.cycle_count == 1 or self.cycle_count % DISCOVERY_INTERVAL == 0:
                    if self.budget.use():
                        matches = get_live_matches()
                        self.cached_matches = matches

                        if matches:
                            live_ids = {m.get("id", "") for m in matches}
                            self._cleanup_ended_matches(live_ids)
                        elif self.match_states:
                            self._cleanup_ended_matches(set())

                matches = self.cached_matches

                if matches:
                    match_count = len(matches)
                    tracking = len(self.match_states)
                    logger.info(
                        f"📺 {match_count} live | "
                        f"Tracking: {tracking} | "
                        f"API: ~{self.budget.remaining} calls left"
                    )

                    for match in matches:
                        self._process_match(match)
                else:
                    logger.info(
                        f"😴 No live matches. "
                        f"API: ~{self.budget.remaining} calls left"
                    )

            except CricketAPIError as e:
                logger.error(f"❌ API error: {e}")
            except Exception as e:
                logger.error(f"❌ Unexpected error: {e}", exc_info=True)

            # Wait before next poll
            for _ in range(POLL_INTERVAL):
                if not self.running:
                    break
                time.sleep(1)

        print("👋 Monitor stopped. Goodbye!")
