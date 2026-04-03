# Cricket Sixer Notifier

Get notified on Telegram or WhatsApp every time a six is hit in a live cricket match. Works with any series — IPL, World Cup, Ashes, whatever's on.

## What you need

- Python 3.10+
- A free API key from [CricketData.org](https://cricketdata.org/member.aspx)
- A Telegram bot (free, 2 min) or Twilio WhatsApp sandbox (free, 5 min)

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/cricket-sixer-notifier.git
cd cricket-sixer-notifier
python -m venv venv && source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env   # then fill in your API keys
```

### Setting up Telegram (recommended)

1. Message **@BotFather** on Telegram, send `/newbot`, follow prompts — you'll get a **bot token**
2. Message **@userinfobot** — it'll give you your **chat ID**
3. Open your new bot and tap **Start** (required before it can message you)

### Setting up Twilio WhatsApp (alternative)

1. Sign up at [twilio.com](https://www.twilio.com/try-twilio)
2. Go to Messaging > Try it out > Send a WhatsApp message
3. Send the join code from your phone, copy your Account SID and Auth Token

### .env config

```env
CRICKET_API_KEY=your_key_here
NOTIFICATION_METHOD=telegram        # or twilio, or console
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

## Usage

```bash
# Monitor IPL for sixes
python main.py monitor --series IPL

# Monitor World Cup, also get wicket alerts
python main.py monitor --series "World Cup" --wickets

# Monitor all live matches
python main.py monitor

# Browse available series
python main.py list-series

# Check what's live right now
python main.py list-matches

# Test that notifications work
python main.py test-notify
```

### CLI flags for `monitor`

| Flag | What it does |
|---|---|
| `-s`, `--series` | Filter by series (e.g. IPL, Ashes) |
| `--fours` | Also notify on fours |
| `--wickets` | Also notify on wickets |

By default, only sixes trigger notifications.

## Configuration reference

All set via `.env`. CLI flags override these at runtime.

| Variable | Description | Default |
|---|---|---|
| `CRICKET_API_KEY` | CricketData.org key | required |
| `NOTIFICATION_METHOD` | `telegram`, `twilio`, or `console` | `telegram` |
| `SERIES_FILTER` | Comma-separated keywords | all matches |
| `POLL_INTERVAL` | Seconds between checks | `30` |
| `NOTIFY_ON_FOURS` | Notify on fours | `false` |
| `NOTIFY_ON_WICKETS` | Notify on wickets | `false` |

## Project structure

```
main.py           CLI entry point
monitor.py        Polling loop and event detection
cricket_api.py    CricketData.org API wrapper
notifier.py       Telegram, Twilio, and console backends
config.py         Config loader and validator
.env.example      Config template
```

## Free tier limits

- CricketData.org free plan has a daily request quota — enough for 1-2 matches at 30s polling
- Telegram Bot API has no practical limits
- Twilio sandbox needs the join code re-sent every 72 hours

## License

MIT
