# AI Chat Log

This file records the use of generative AI during the development of VivariumIQ,
as required by the Software Development IoT assessment. It is kept in step with
the DkIT Generative AI policy (Open Use) and the AI usage cover sheet.

## Declaration

Generative AI tools were used to assist with the development of this project. All
AI-assisted output was reviewed, understood and adapted before it was committed,
and the architecture, data flow and security decisions are the author's own.

## Tool(s) used

- Model: `<record the model(s) used, e.g. Claude / GPT / Kilo>`
- Interface: `<record the interface, e.g. IDE assistant / chat>`

## Log

Add one entry per meaningful AI interaction. Keep the prompts and note what was
accepted, changed or rejected.

| Date | Area | Prompt (summary) | Outcome |
|---|---|---|---|
| 2026-12-03 | Docs | Reframe the README for enclosure monitoring rather than a weather system | Accepted after edits; hardware and security sections rewritten by hand |
| 2026-12-04 | MQTT security | How to require broker authentication and restrict topics with Mosquitto ACLs | Accepted; adapted to the node-id ACL pattern and wired through both repos |
| 2026-12-05 | Backend | Add a watchdog that marks stale enclosures offline | Accepted; reviewed the freshness logic and added tests |
| 2026-12-07 | API security | Identify unauthenticated endpoints and scope reads to the owner | Accepted; implemented per-route ownership checks and updated tests |
| 2026-12-08 | Config | Fail fast when SECRET_KEY or DATABASE_URL is missing | Accepted; verified startup behaviour and updated the docs |

> Replace the sample rows above with the true record of your own AI use before
> submission.
