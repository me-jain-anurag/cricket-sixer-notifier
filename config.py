"""
Configuration loader for Cricket Sixer Notifier.
Reads from .env file and validates required fields.
"""

import os
import sys
from dotenv import load_dotenv

# Load .env from project root
load_dotenv()


def _require(key: str) -> str:
    """Get a required env variable or exit with a helpful message."""
    value = os.getenv(key, "").strip()
    if not value or value.startswith("your_"):
        print(f"\n❌ Missing required config: {key}")
        print(f"   Please set it in your .env file. See .env.example for help.\n")
        sys.exit(1)
    return value


def _optional(key: str, default: str = "") -> str:
    """Get an optional env variable with a default."""
    return os.getenv(key, default).strip()


# ── Cricket Data API ─────────────────────────────────────────
CRICKET_API_KEY = _require("CRICKET_API_KEY")
CRICKET_API_BASE = "https://api.cricapi.com/v1"

# ── Series Filter ────────────────────────────────────────────
_raw_filter = _optional("SERIES_FILTER", "")
SERIES_FILTER: list[str] = [
    keyword.strip().lower()
    for keyword in _raw_filter.split(",")
    if keyword.strip()
]

# ── Notification Method ──────────────────────────────────────
NOTIFICATION_METHOD = _optional("NOTIFICATION_METHOD", "console").lower()

# ── Telegram ─────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = _optional("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _optional("TELEGRAM_CHAT_ID")

# ── Twilio WhatsApp ──────────────────────────────────────────
TWILIO_ACCOUNT_SID = _optional("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = _optional("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_FROM = _optional("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
TWILIO_WHATSAPP_TO = _optional("TWILIO_WHATSAPP_TO")

# ── Polling ──────────────────────────────────────────────────
POLL_INTERVAL = int(_optional("POLL_INTERVAL", "120"))

# ── Event Preferences ────────────────────────────────────────
NOTIFY_ON_FOURS = _optional("NOTIFY_ON_FOURS", "false").lower() == "true"
NOTIFY_ON_WICKETS = _optional("NOTIFY_ON_WICKETS", "false").lower() == "true"


def validate():
    """Validate that the chosen notification method has its required config."""
    if NOTIFICATION_METHOD == "telegram":
        if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN.startswith("your_"):
            print("\n❌ Telegram selected but TELEGRAM_BOT_TOKEN is missing.")
            print("   Create a bot via @BotFather on Telegram to get your token.\n")
            sys.exit(1)
        if not TELEGRAM_CHAT_ID or TELEGRAM_CHAT_ID.startswith("your_"):
            print("\n❌ Telegram selected but TELEGRAM_CHAT_ID is missing.")
            print("   Message @userinfobot on Telegram to get your chat ID.\n")
            sys.exit(1)

    elif NOTIFICATION_METHOD == "twilio":
        for key in ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_TO"]:
            val = globals().get(key, "")
            if not val or val.startswith("your_"):
                print(f"\n❌ Twilio selected but {key} is missing.")
                print("   Sign up at https://www.twilio.com/try-twilio\n")
                sys.exit(1)

    elif NOTIFICATION_METHOD != "console":
        print(f"\n❌ Unknown NOTIFICATION_METHOD: '{NOTIFICATION_METHOD}'")
        print("   Choose one of: telegram, twilio, console\n")
        sys.exit(1)
