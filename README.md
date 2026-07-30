# Relay

Relay is a multi-channel AI communications assistant for freelancers built on the Caspian SDK. It automatically manages conversations across email and Telegram using a single communication layer while maintaining persistent conversation history and customizable owner profiles.

## Problem

Freelancers often manage client conversations across email, messaging apps, and other platforms. Keeping replies timely, professional, and consistent is difficult when each channel has its own inbox. Relay provides one lightweight service that receives multi-channel messages, generates replies with the freelancer's profile in mind, and preserves every conversation for later review.

## Features

- Email support
- Telegram support
- Caspian SDK integration for unified communications
- Gemini AI-generated replies
- SQLite client and conversation history
- Editable freelancer profile for more representative replies
- Conversation inspection with owner commands
- Multi-channel architecture ready for additional connectors

## Architecture

```text
Client
  ↓
Caspian
  ↓
Relay
  ↓
Gemini
  ↓
Client
  ↓
SQLite
```

Relay stores the incoming message, uses Gemini with the freelancer profile and prior conversation context, sends the generated response, and stores the outgoing message.

## Installation

```bash
git clone <your-repository-url>
cd relay
pip install -e .[dev]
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

- Python
- Gemini
- Caspian SDK
- SQLite

## Future Improvements

- Slack support
- Discord support
- CRM integration
- Custom AI personas
- Analytics dashboard
- Optional human approval mode

## License

MIT
