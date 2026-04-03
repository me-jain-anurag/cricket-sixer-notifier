#!/usr/bin/env python3
"""
🏏 Cricket Sixer Notifier
Get notified on WhatsApp/Telegram every time a SIX is hit!

Usage:
  python main.py monitor --series IPL       Monitor IPL matches
  python main.py monitor --series "World Cup" --fours --wickets
  python main.py list-series                Show available series
  python main.py list-matches               Show current live matches
  python main.py test-notify                Send a test notification
  python main.py --help                     Show this help
"""

import sys
import logging
import argparse

# ── Logging setup ────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-5s │ %(message)s",
    datefmt="%H:%M:%S",
)


def cmd_monitor(args):
    """Start the live match monitor."""
    import config
    config.validate()

    # CLI overrides for series filter
    if args.series:
        config.SERIES_FILTER = [kw.strip().lower() for kw in args.series]

    # CLI overrides for event types
    if args.fours:
        config.NOTIFY_ON_FOURS = True
    if args.wickets:
        config.NOTIFY_ON_WICKETS = True

    from monitor import Monitor
    monitor = Monitor()
    monitor.run()


def cmd_list_series(args):
    """List available cricket series."""
    from cricket_api import get_series, CricketAPIError

    print("\n📋 Available Series:\n")
    try:
        series_list = get_series()
        if not series_list:
            print("   No series found.")
            return

        for i, s in enumerate(series_list, 1):
            name = s.get("name", "Unknown")
            start = s.get("startDate", "?")
            end = s.get("endDate", "?")
            odi = s.get("odi", 0)
            t20 = s.get("t20", 0)
            test = s.get("test", 0)

            formats = []
            if odi:
                formats.append(f"{odi} ODI")
            if t20:
                formats.append(f"{t20} T20")
            if test:
                formats.append(f"{test} Test")
            fmt_str = ", ".join(formats) if formats else "TBD"

            print(f"  {i:3}. {name}")
            print(f"       📅 {start} → {end}  |  {fmt_str}")
            print(f"       🆔 {s.get('id', 'N/A')}")
            print()

    except CricketAPIError as e:
        print(f"   ❌ Error: {e}")


def cmd_list_matches(args):
    """List currently live matches."""
    from cricket_api import get_current_matches, parse_score_string, CricketAPIError

    print("\n📺 Live Matches:\n")
    try:
        matches = get_current_matches()
        if not matches:
            print("   No live matches right now. 😴")
            print("   Try again when a match is in progress.\n")
            return

        for i, m in enumerate(matches, 1):
            name = m.get("name", "Unknown")
            status = m.get("status", "")
            match_type = m.get("matchType", "").upper()
            venue = m.get("venue", "Unknown Venue")
            score = parse_score_string(m.get("score", []))

            print(f"  {i:3}. {name} [{match_type}]")
            print(f"       📊 {score}")
            print(f"       📍 {venue}")
            print(f"       🏷️  {status}")
            print(f"       🆔 {m.get('id', 'N/A')}")
            print()

    except CricketAPIError as e:
        print(f"   ❌ Error: {e}")


def cmd_test_notify(args):
    """Send a test notification to verify setup."""
    from config import validate, NOTIFICATION_METHOD
    validate()

    from notifier import send_notification
    from datetime import datetime

    now = datetime.now().strftime("%I:%M %p, %d %b %Y")

    test_msg = (
        f"🏏💥 TEST — SIX!\n"
        f"\n"
        f"🏟️ CSK vs MI (Test Match)\n"
        f"🏏 MS Dhoni smashed a SIX!\n"
        f"🎯 Bowler: Jasprit Bumrah\n"
        f"📊 CSK: 156/3 (15.2 ov)\n"
        f"\n"
        f"✅ If you received this, your {NOTIFICATION_METHOD} "
        f"notifications are working!\n"
        f"⏰ {now}"
    )

    print(f"\n📱 Sending test notification via {NOTIFICATION_METHOD}...")
    success = send_notification(test_msg)

    if success:
        print("✅ Test notification sent successfully!")
        print(f"   Check your {NOTIFICATION_METHOD} for the message.\n")
    else:
        print("❌ Failed to send test notification.")
        print("   Check your .env configuration and try again.\n")


def main():
    parser = argparse.ArgumentParser(
        prog="cricket-sixer",
        description="🏏 Cricket Sixer Notifier — Get notified on every SIX!",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py monitor -s IPL              Monitor IPL matches\n"
            "  python main.py monitor -s 'World Cup'      Monitor World Cup\n"
            "  python main.py monitor -s IPL --fours      Also notify on fours\n"
            "  python main.py monitor -s IPL --wickets    Also notify on wickets\n"
            "  python main.py list-series                 See available series\n"
            "  python main.py list-matches                See live matches\n"
            "  python main.py test-notify                 Test notification setup\n"
        ),
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # monitor
    sub_monitor = subparsers.add_parser(
        "monitor",
        help="Start monitoring live matches for sixes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub_monitor.add_argument(
        "-s", "--series",
        nargs="+",
        metavar="KEYWORD",
        help="Series keyword(s) to monitor (e.g., IPL, 'World Cup', Ashes). "
             "Overrides SERIES_FILTER in .env",
    )
    sub_monitor.add_argument(
        "--fours",
        action="store_true",
        default=False,
        help="Also send notifications for FOURS (default: sixes only)",
    )
    sub_monitor.add_argument(
        "--wickets",
        action="store_true",
        default=False,
        help="Also send notifications for WICKETS (default: sixes only)",
    )
    sub_monitor.set_defaults(func=cmd_monitor)

    # list-series
    sub_series = subparsers.add_parser(
        "list-series", help="List available cricket series"
    )
    sub_series.set_defaults(func=cmd_list_series)

    # list-matches
    sub_matches = subparsers.add_parser(
        "list-matches", help="List currently live matches"
    )
    sub_matches.set_defaults(func=cmd_list_matches)

    # test-notify
    sub_test = subparsers.add_parser(
        "test-notify", help="Send a test notification"
    )
    sub_test.set_defaults(func=cmd_test_notify)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()
