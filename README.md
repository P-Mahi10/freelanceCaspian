# Relay

Relay is a multi-channel AI communications assistant for freelancers built on the Caspian SDK. It automatically manages conversations across email and Telegram using a single communication layer while maintaining persistent conversation history and customizable owner profiles.

## Problem

Freelancers often manage client conversations across email, messaging apps, and other platforms. Keeping replies timely, professional, and consistent is difficult when each channel has its own inbox. Relay provides one lightweight service that receives multi-channel messages, generates replies with the freelancer's profile in mind, and preserves every conversation for later review.

## Features

- Multi-channel messaging via Caspian (Email & Telegram)
- - AI-generated responses powered by an LLM (Google Gemini)
- Persistent SQLite conversation history
- Customizable freelancer profile
- Owner commands for viewing conversations
- Extensible architecture for additional communication channels


## Architecture

```text
             Email / Telegram
                    │
                    ▼
              Caspian SDK
                    │
                    ▼
                  Relay
          ┌─────────┴─────────┐
          ▼                   ▼
         LLM                SQLite
          │                   │
          └─────────┬─────────┘
                    ▼
              Client Response
```



## Why Caspian?

Relay uses Caspian as the communication layer, allowing the same application logic to work across Email and Telegram through a single `on_message` handler. This avoids writing platform-specific integrations while making it easy to support additional channels in the future.

## Installation

```bash
git clone https://github.com/P-Mahi10/freelanceCaspian.git
cd freelanceCaspian

pip install -e .[dev]

cp .env.example .env
```

Create a `.env` file from `.env.example`, then start Relay:

```bash
python -m relay.agent
```

## Environment Variables

| Variable | Purpose |
| --- | --- |
| `CASPIAN_API_KEY` | API key for the Caspian service. |
| `CASPIAN_BASE_URL` | Caspian API base URL; normally leave the default. |
| `GEMINI_API_KEY` | API key used for Gemini reply generation. |
| `RELAY_LLM_MODEL` | Gemini model name; defaults to `gemini-2.5-flash`. |
| `RELAY_EMAIL_USERNAME` | Email inbox username Relay connects to. |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token; leave empty to disable Telegram. |
| `OWNER_CLAIM_CODE` | Secret code used once to claim the Relay owner account. |
| `RELAY_DB_PATH` | SQLite database path; defaults to `relay.db`. |

## Commands

Send these commands from the claimed owner account.

| Command | Description | Example |
| --- | --- | --- |
| `help` | Show the available commands. | `help` |
| `list` | List stored clients, channels, and latest messages. | `list` |
| `view <n>` | Show client details, latest reply, and the last ten messages. | `view 1` |
| `history <n>` | Show the last ten messages for a client. | `history 1` |
| `reply <n> <text>` | Send a manual follow-up to a client. | `reply 1 Thanks for the details.` |
| `profile` | Display the freelancer profile used in Gemini prompts. | `profile` |
| `set business <text>` | Update the business description. | `set business AI & Full Stack Developer` |
| `set services <text>` | Update offered services. | `set services AI agents, Web Development, Automation` |
| `set tone <text>` | Update the writing tone. | `set tone Friendly but professional` |
| `set portfolio <text>` | Update the portfolio link or description. | `set portfolio https://github.com/username` |

## Example Workflow

1. The owner claims Relay using `OWNER_CLAIM_CODE`.
2. A client sends: “Do you build websites?”
3. Relay stores the message and uses Gemini to send a profile-aware response.
4. Later, the owner sends `view 1` to see the client information, latest reply, and conversation history.

## Technologies

- Python 3.11
- Google Gemini API
- Caspian SDK
- SQLite
- Pytest

## Future Improvements

- Slack support
- Discord support
- CRM integration
- Custom AI personas
- Analytics dashboard
- Optional human approval mode

## License

MIT
