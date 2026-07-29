# Relay

Relay is a human-in-the-loop messaging agent for one owner managing many clients across channels.

Problem it solves:

- One person (the owner) needs one inbox-like control point across Telegram and email (with Slack/Discord later).
- Client messages can arrive from multiple channels and threads.
- Every outbound message must be approved by the owner before sending.

Relay uses Caspian to unify inbound events and channel delivery, then drafts suggested replies with Gemini for review.

## How it works

1. Caspian delivers inbound messages through one `on_message` handler.
2. If owner is not claimed yet, only a message exactly matching `OWNER_CLAIM_CODE` claims ownership.
3. Client messages are logged and drafted by the LLM, but clients only get a neutral acknowledgement.
4. Owner receives a proactive card with the draft and can issue `send <n>` or `reply <n> <text>`.
5. Nothing is auto-sent to clients.

## Setup

1. Create and activate a virtual environment.
2. Install project dependencies:

```bash
pip install -e .[dev]
```

3. Copy `.env.example` to `.env` and fill values.
4. Start Relay:

```bash
python -m relay.agent
```

## Environment variables

Required or commonly required:

- `CASPIAN_API_KEY`
- `GEMINI_API_KEY`
- `OWNER_CLAIM_CODE`

Optional with defaults:

- `CASPIAN_BASE_URL` (default in example: `https://api.trycaspianai.com`)
- `RELAY_LLM_MODEL` (default: `gemini-2.5-flash`)
- `RELAY_EMAIL_USERNAME` (default: `relay`)
- `TELEGRAM_BOT_TOKEN` (optional; leave empty to run email-only)
- `RELAY_DB_PATH` (default: `relay.db`)

## First-run walkthrough

1. Start Relay.
2. From your owner identity, send exactly the value of `OWNER_CLAIM_CODE`.
3. From a second identity (a client), send a message to the Relay channel.
4. Relay will acknowledge client receipt and notify the owner with draft + commands.
5. Owner sends either:

- `send <n>` to send the stored draft.
- `reply <n> <text>` to override and send custom text.

## Owner commands

- `help`
- `list`
- `send <n>`
- `reply <n> <text>`
- `history <n>`

## Caspian usage in Relay

- Single `on_message` handler handles all connected channels.
- `conversation_id` is used for proactive sends back to the owner and clients.
- Owner review payload uses Caspian `blocks` (`heading` + `card`) for readable triage.

## Security design notes

- Owner claim requires explicit shared secret (`OWNER_CLAIM_CODE`), preventing first-contact takeover.
- Outbound client messages are never auto-sent; owner approval is mandatory by command.
- `.env` is gitignored and secrets are not logged.
- SQL statements are fully parameterized.

## Tests

Run:

```bash
pytest
```

All tests are offline and use stubs/fakes for network-facing integrations.
