"""
Pluggable notification system.
Supports: Telegram Bot, Twilio WhatsApp, and Console output.
"""

import logging
import time
import requests

logger = logging.getLogger("notifier")

# Minimum gap between notifications (seconds) to avoid rate limits
MIN_NOTIFY_GAP = 1.5
_last_notify_time = 0.0


def _rate_limit():
    """Enforce minimum gap between notifications."""
    global _last_notify_time
    now = time.time()
    elapsed = now - _last_notify_time
    if elapsed < MIN_NOTIFY_GAP:
        time.sleep(MIN_NOTIFY_GAP - elapsed)
    _last_notify_time = time.time()


# ─────────────────────────────────────────────────────────────
#  Telegram Bot
# ─────────────────────────────────────────────────────────────

def send_telegram(message: str, bot_token: str, chat_id: str) -> bool:
    """Send a message via Telegram Bot API."""
    _rate_limit()
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
    }
    try:
        resp = requests.post(url, json=payload, timeout=10)
        if resp.status_code == 200 and resp.json().get("ok"):
            logger.info("✅ Telegram message sent")
            return True
        else:
            logger.error(f"Telegram error: {resp.text}")
            return False
    except requests.RequestException as e:
        logger.error(f"Telegram request failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────
#  Twilio WhatsApp
# ─────────────────────────────────────────────────────────────

def send_twilio_whatsapp(
    message: str,
    account_sid: str,
    auth_token: str,
    from_number: str,
    to_number: str,
) -> bool:
    """Send a WhatsApp message via Twilio API."""
    _rate_limit()
    try:
        from twilio.rest import Client
        client = Client(account_sid, auth_token)
        msg = client.messages.create(
            body=message,
            from_=from_number,
            to=to_number,
        )
        logger.info(f"✅ WhatsApp message sent (SID: {msg.sid})")
        return True
    except ImportError:
        logger.error("Twilio library not installed. Run: pip install twilio")
        return False
    except Exception as e:
        logger.error(f"Twilio error: {e}")
        return False


# ─────────────────────────────────────────────────────────────
#  Console (fallback for testing)
# ─────────────────────────────────────────────────────────────

def send_console(message: str) -> bool:
    """Just print to console. Useful for testing."""
    print(f"\n{'='*50}")
    print("📱 NOTIFICATION")
    print(f"{'='*50}")
    print(message)
    print(f"{'='*50}\n")
    return True


# ─────────────────────────────────────────────────────────────
#  Unified send function
# ─────────────────────────────────────────────────────────────

def send_notification(message: str) -> bool:
    """
    Send a notification using the configured method.
    Imports config here to avoid circular imports.
    """
    from config import (
        NOTIFICATION_METHOD,
        TELEGRAM_BOT_TOKEN,
        TELEGRAM_CHAT_ID,
        TWILIO_ACCOUNT_SID,
        TWILIO_AUTH_TOKEN,
        TWILIO_WHATSAPP_FROM,
        TWILIO_WHATSAPP_TO,
    )

    if NOTIFICATION_METHOD == "telegram":
        return send_telegram(message, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)

    elif NOTIFICATION_METHOD == "twilio":
        return send_twilio_whatsapp(
            message,
            TWILIO_ACCOUNT_SID,
            TWILIO_AUTH_TOKEN,
            TWILIO_WHATSAPP_FROM,
            TWILIO_WHATSAPP_TO,
        )

    else:  # console
        return send_console(message)
