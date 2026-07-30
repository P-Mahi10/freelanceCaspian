# Relay

Relay is an AI communications assistant for freelancers that automatically responds to clients while maintaining a complete conversation history for the owner.

It uses Caspian to receive and send Email and Telegram messages, Gemini to draft professional replies, and SQLite to persist clients and conversations.

## Workflow

1. The owner claims Relay with `OWNER_CLAIM_CODE`.
2. A client sends a message through Email or Telegram.
3. Relay stores the client and incoming message.
4. Gemini generates a reply and Relay sends it directly to the client.
5. Relay stores the outgoing response. The owner can inspect it later.

If Gemini is unavailable, Relay stores the incoming message and sends the client a short fallback message instead of crashing.

## Owner commands

```
help
list
view <n>
history <n>
reply <n> <text>
```

`list` displays each client with their channel and latest incoming message. `view <n>` displays the client details, latest incoming message, latest AI response, and the last ten messages. `reply <n> <text>` remains available for manual follow-up.

## Setup

Create `.env` from `.env.example` and provide:

```
GEMINI_API_KEY=...
OWNER_CLAIM_CODE=...
RELAY_EMAIL_USERNAME=relay
TELEGRAM_BOT_TOKEN=...
```

Install the dependencies, then run:

```
python -m relay.agent
```
