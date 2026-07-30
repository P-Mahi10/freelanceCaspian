# Relay

Relay is a human-in-the-loop communications assistant for freelancers. It uses Caspian for Email and Telegram, Gemini only to draft replies, and SQLite to retain clients and conversation history.

Relay never automatically replies to clients. Every client message is acknowledged, drafted, and sent to the owner for review.

## Flow

1. The owner sends the configured `OWNER_CLAIM_CODE`.
2. Relay responds: `Ownership claimed successfully. Relay is ready. Type 'help' to see available commands.`
3. A client message is stored and receives: `Thanks! I'll get back to you shortly.`
4. Relay proactively sends the owner the client name, channel, original message, draft, and review commands.
5. The owner sends `send <n>` to deliver the stored draft, or `reply <n> <text>` to send an edited message.

## Owner commands

```
help
list
history <n>
send <n>
reply <n> <text>
```

## Setup

Create `.env` from `.env.example` and provide:

```
GEMINI_API_KEY=...
OWNER_CLAIM_CODE=...
RELAY_EMAIL_USERNAME=relay
TELEGRAM_BOT_TOKEN=...
```

Install the project dependencies, then run:

```
python -m relay.agent
```
