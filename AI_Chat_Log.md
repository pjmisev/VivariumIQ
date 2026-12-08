# AI Usage Declaration and Chat Log — VivariumIQ

I used **DeepSeek V4.1 Flash** (via the Kilo coding assistant) throughout the development of
VivariumIQ, from the first FastAPI backend scaffold in early October 2026 through to the AWS
deployment and the Raspberry Pi telemetry node in December.

VivariumIQ is an IoT remote monitoring and behavioural tracking system for exotic pet
enclosures, made up of two repositories: **VivariumIQ**, the cloud-hosted FastAPI backend, REST
API and dashboard, and **VivariumIQ-Node**, the Raspberry Pi node that reads the sensors and
publishes telemetry.

I used the assistant to sanity-check design decisions, look up library and API specifics, and
draft documentation. The architecture, implementation, hardware wiring and testing were mine;
every suggestion was adapted to the project and checked against the running system.

The prompts used across the project included the following. For each, I've noted the
interaction, the guidance I took, and what I implemented and committed.

- "how should i structure a fastapi app so the routes and models don't all end up dumped in main.py?"
- "whats the cleanest way to model the users, enclosures and sensor readings in sqlalchemy?"
- "i want jwt auth where a node can only report for the account that owns it, whats the right dependency pattern?"
- "how do i make an endpoint only let a user read or change their own records?"
- "whats a sensible way to roll raw readings up into hourly averages and a daily view?"
- "im receiving node messages over mqtt with paho, how do i get them into the async database safely?"
- "how do i put the owner's jwt inside the mqtt payload and check it server side so nobody can spoof a node?"
- "what does a solid mysqldump backup script look like with retention and tight permissions?"
- "whats the cleanest way to add a jinja layout and tailwind without a frontend build step?"
- "im moving the api to async sqlalchemy, whats the right way to split the routers and run background jobs on the loop?"
- "my mqtt callback runs in its own thread, how do i hand work back to the asyncio loop?"
- "for the node, how do i refresh the jwt automatically before it expires?"
- "how do i add tls to the node's mqtt connection and to mosquitto?"
- "im swapping the light sensor for a pir and want to run the node in docker on the pi with gpio access, whats the approach?"
- "for prod im only containerising the api since the db and mosquitto are on the host, is host networking the right call?"
- "my readme doesn't match what the system does and a few database names are misleading, how do i fix the names safely?"
- "the brief says to secure the pub-sub channels, how do i lock down mosquitto with passwords and acls?"
- "how do i work out if a node is offline without a last_seen that only updates when a message arrives?"
- "a load of my endpoints have no login at all, how do i require auth and only return the caller's data?"
- "i've got a default SECRET_KEY fallback, the brief treats default server config as a zero, how should i handle it?"
- "my hourly summary is a cron job, how do i run it inside the app?"
- "my barometer is a QMP6988, not a bmp280, and there's no adafruit driver, whats the best approach?"
- "my i2c writes to the sensor fail with errno 121 but reads work fine, why would that be?"
- "provisioning a broker password for every node by hand makes setup painful, how can i automate it?"
- "my dht22 keeps giving checksum errors on the pi, is my wiring wrong or the driver?"
- "my nginx config fails with duplicate ssl directives and mosquitto won't start because of the password file permissions, whats going on?"
- "im moving from bcrypt to argon2id, whats the recommended way to add it?"

The output was used to research and understand FastAPI and SQLAlchemy patterns, JWT and
ownership dependencies, MQTT with paho and Mosquitto, Docker and nginx configuration, the
QMP6988 register map, and Argon2id hashing. All code was written, reviewed and tested as part
of the project; the AI output was used as guidance and verified against the running system.

---

## 1. Project Scaffolding and the First API (2–23 October 2026)

**Purpose:** To get a clean FastAPI project off the ground rather than a single growing file.

**Input:** how should i structure a fastapi app so the routes and models don't all end up dumped in main.py?

**Response:** Keep the app assembly and the database engine in dedicated modules, put the models
in one module, and keep the request handling separate, so the app can grow without a monolith.
Start with SQLAlchemy 2 style models with explicit relationships.

**Implementation:** I set up the project layout, then added the data models and a first API for
the telemetry, aligning the conventions with the class guidance. I fixed a wrong reading id
reference shortly after.

---

## 2. Authentication, JWT and Ownership (4 November 2026)

**Purpose:** To add login and make sure a node or user can only touch their own data.

**Input:** i want jwt auth where a node can only report for the account that owns it, whats the
right dependency pattern?

**Response:** Issue a signed JWT on login, resolve the current user in a dependency, and enforce
ownership either by comparing the token's user id with the record owner or with a
"self" dependency for `/me`-style routes. Hash passwords properly rather than storing them.

**Implementation:** I added password hashing, JWT helpers, login and a protected current-user
endpoint, a `require_self` dependency, and applied ownership checks across the node, alert and
account endpoints, and documented which endpoints need a token.

---

## 3. Hourly and Daily Summaries (5–6 November 2026)

**Purpose:** To turn the raw stream into information, as the brief's real-time processing asks.

**Input:** whats a sensible way to roll raw readings up into hourly averages and a daily view?

**Response:** Keep one summary row per enclosure per hour (unique on node and hour), let the job
upsert so re-running is safe, and build the daily view from the hourly table rather than the raw
rows, so it stays cheap.

**Implementation:** I added the summary table, model, the calculation job and the hourly and
daily endpoints.

---

## 4. Receiving Telemetry Over MQTT (6 November 2026)

**Purpose:** To accept node telemetry over the broker instead of HTTP.

**Input:** im receiving node messages over mqtt with paho, how do i get them into the async
database safely? And how do i stop somebody spoofing another node?

**Response:** Subscribe to the topic tree and, because paho's callbacks run in their own thread,
hand the database work back to the app's event loop. Put the owner's JWT inside each payload and
decode it server side, then check it matches the node's owner before storing.

**Implementation:** I added the Mosquitto broker and the paho listener, the node-scoped ingest
endpoints, a heartbeat endpoint that marks the node active, and integration tests for the JWT
auth. I copied the sensor code in and documented the node flow.

---

## 5. Automated Database Backups (1 November 2026)

**Purpose:** To avoid losing data on the server.

**Input:** what does a solid mysqldump backup script look like with retention and tight
permissions?

**Response:** Use `mysqldump --single-transaction` for a consistent dump without locking, gzip
it, set a restrictive umask so only the owner can read it, and prune old files. Run it from cron
and test a restore.

**Implementation:** I added the backup script and cron entry, with six-day retention.

---

## 6. The Web Dashboard and Frontend (13 November 2026)

**Purpose:** To give users something to actually use, with a landing page, auth screens and a
live dashboard.

**Input:** whats the cleanest way to add a jinja layout and tailwind without a frontend build
step?

**Response:** Use a base layout with blocks, and vendor Tailwind and the chart library so there's
no build step or runtime CDN dependency. Keep the JavaScript small and progressively enhance the
rendered pages.

**Implementation:** I added the branding, the Tailwind design system and landing page, the login
and registration screens, the authenticated shell and live dashboard, the enclosure list and
detail views, alerts and profile settings, and species presets with per-node targets. I removed
the earlier favourites feature across API, schema and UI, and added rendered-page smoke tests.

---

## 7. Async Refactor and Router Split (14–18 November 2026)

**Purpose:** To make the API non-blocking and stop `main.py` becoming a monolith.

**Input:** im moving the api to async sqlalchemy, whats the right way to split the routers and
run background jobs on the loop?

**Response:** Use the async engine and async sessions throughout, give the session its own
shared dependency, and group the routes into APIRouter modules by resource. Background and
threaded work should be handed back to the event loop rather than blocking it.

**Implementation:** I moved the database and auth to async sessions, added the shared session
dependency, split the routes into per-resource routers, moved the MQTT ingestion and the hourly
summary job onto the event loop, and ran the test suite against the async engine. I documented
the new layout.

---

## 8. Node: Getting Readings to the Cloud (1–7 November 2026)

**Purpose:** To build the Raspberry Pi node that reads the sensors and publishes them.

**Input:** for the node, how do i refresh the jwt automatically before it expires? And how do i
structure the node so the sensors and the broker stay separate?

**Response:** Split the code into sensors, telemetry, config and MQTT modules, keep settings in a
central `.env`, and refresh the token proactively in the background before the expiry, saving
the new one back to `.env`.

**Implementation:** I added the DHT22, BMP280 and light-sensor test scripts, an MQTT publisher,
a one-time registration script, central `.env` config, the auto-refresh of the JWT, and an
interactive setup that logs in, registers the node and starts the loop.

---

## 9. Node: Encrypting MQTT and Moving to 8883 (8 November 2026)

**Purpose:** To secure the telemetry in transit.

**Input:** how do i add tls to the node's mqtt connection and to mosquitto?

**Response:** Verify the broker's certificate against the system CA store on the node with
`tls_set`, and add a TLS listener on 8883 to Mosquitto using a real certificate, so the node can
verify the hostname instead of trusting anything.

**Implementation:** I implemented MQTT encryption, moved the node to port 8883, added a TLS
listener config for Mosquitto and documented the TLS settings.

---

## 10. Node: PIR Sensor and a Container Runtime (11 November 2026)

**Purpose:** To use a motion sensor and run the node reproducibly on the Pi.

**Input:** im swapping the light sensor for a pir and want to run the node in docker on the pi
with gpio access, whats the approach?

**Response:** Replace the light reads with a PIR on a single GPIO, and give the node a container
that has access to the Pi's GPIO and I2C devices, mounting `.env` so settings persist across
rebuilds. Restructure the code into a package so it can run as a module.

**Implementation:** I replaced the light sensor with the PIR, added a containerised runtime and
restructured the node into a package, and rewrote the README.

---

## 11. Production Deployment Model (26 November 2026)

**Purpose:** To separate the production deployment from the development stack.

**Input:** for prod im only containerising the api since the db and mosquitto are on the host, is
host networking the right call?

**Response:** Host networking is reasonable when the database and broker are on the host, since
`localhost` inside the container is the host. Keep a separate production compose file with only
the API, bind it to loopback and let nginx expose it, and require the key variables so a
misconfigured deploy fails loudly.

**Implementation:** I added the production compose file, host networking, the loopback bind and
the required environment variables, and documented the self-hosted database and broker.

---

## 12. Consistent Naming for the Enclosure Domain (3 December 2026)

**Purpose:** To make the README and database vocabulary match what the system actually does.

**Input:** my readme doesn't match what the system does and a few database names are misleading,
how do i fix the names safely?

**Response:** Rewrite the prose and rename the model and table where the name is misleading,
updating every reference in the same change. Leave the MQTT topic prefix alone since deployed
nodes use it. If old databases matter, a `RENAME TABLE` covers it; otherwise treat the schema as
fresh.

**Implementation:** I reworded the README around enclosure and behavioural monitoring and
renamed the reading table and model to match, updating the model, schema, MQTT listener,
watchdog, summary job, routes and tests, and treating the schema as fresh.

---

## 13. Securing the Publish/Subscribe Channels (4 December 2026)

**Purpose:** To stop anyone on the network publishing to the broker, as the brief requires.

**Input:** the brief says to secure the pub-sub channels, how do i lock down mosquitto with
passwords and acls?

**Response:** Use the broker's controls: `allow_anonymous false`, a `password_file` and an
`acl_file`, following least privilege — a backend account that can only read the telemetry tree,
and a device account that can only publish. Keep the plaintext listener on loopback and put TLS
on 8883.

**Implementation:** I added the password and ACL files, username/password support to the
listener, and documented provisioning the accounts.

---

## 14. Deriving Enclosure Status with a Watchdog (5 December 2026)

**Purpose:** To make enclosures show as offline when they stop reporting.

**Input:** how do i work out if a node is offline without a last_seen that only updates when a
message arrives?

**Response:** Derive the status from the newest reading timestamp, since readings are written by
both paths, and take `now` from the database clock so timezone doesn't matter. Run it as a
background task and only act when the status actually changes.

**Implementation:** I added `node_watchdog.py`, an async task started from the lifespan, with
tests.

---

## 15. Locking Down the Unauthenticated Endpoints (7 December 2026)

**Purpose:** To close the endpoints that had no login, which the brief treats as a zero.

**Input:** a load of my endpoints have no login at all, how do i require auth and only return the
caller's data?

**Response:** Add the current-user dependency and scope every query to the owner, not just check
that a token exists. Remove the unused bulk write endpoints entirely, since they're an anonymous
write path.

**Implementation:** I required auth and owner scoping on the node, reading, diagnostic and
summary routes, removed the legacy bulk write endpoints and the public user listing, scoped
alerts to the owner, and updated the tests.

---

## 16. Failing Fast on Missing Configuration (8 December 2026)

**Purpose:** To remove the default secrets, which the brief treats as a zero.

**Input:** i've got a default SECRET_KEY fallback, the brief treats default server config as a
zero, how should i handle it?

**Response:** Fail fast: raise at startup if the signing key or database URL is unset, and make
Compose require them so a misconfigured deploy can't silently run with a known secret.

**Implementation:** I removed the hardcoded `SECRET_KEY` and database fallbacks, required them in
Compose, and updated the docs and tests.

---

## 17. Running the Hourly Summary In-App (8 December 2026)

**Purpose:** To make the data processing part of the deployed app rather than a cron job.

**Input:** my hourly summary is a cron job, how do i run it inside the app?

**Response:** Run it as a background asyncio task started from the lifespan, on an interval, and
cancel it on shutdown. Make the write an upsert so re-running for the same hour is safe.

**Implementation:** I moved the aggregation into an in-app scheduler started with the app and
kept the manual script entry point.

---

## 18. Sensors: the QMP6988 Barometer and DHT22 Reliability (8 December 2026)

**Purpose:** To support the actual barometer and make the flaky sensor usable.

**Input:** my barometer is a QMP6988, not a bmp280, and there's no adafruit driver, whats the
best approach?

**Response:** Port the reference implementation: read and parse the on-chip calibration
coefficients, apply the datasheet compensation, convert to hPa, and probe the two I2C addresses.

**Input:** my i2c writes to the sensor fail with errno 121 but reads work fine, why would that be?

**Response:** A few boards NAK the standalone write while combined write-then-read transactions
succeed, so send each register write as a combined write-then-read and treat the soft reset as
best-effort.

**Input:** my dht22 keeps giving checksum errors on the pi, is my wiring wrong or the driver?

**Response:** If it reads even occasionally the wiring is fine — the bit-banged driver is
timing-sensitive. Retry each read and carry the previous good value forward.

**Implementation:** I added a QMP6988 driver to `node/sensors.py` (address auto-detect,
best-effort reset, combined write, hPa output), added a hardware test script, swapped the BMP280
dependency out, and made the sampling loop retry the DHT22 and fall back to its last good value.

---

## 19. Automatic Broker Credentials and Deployment Hardening (8 December 2026)

**Purpose:** To remove the manual broker steps and fix the issues hit during the AWS deployment.

**Input:** provisioning a broker password for every node by hand makes setup painful, how can i
automate it? And my nginx config fails with duplicate ssl directives and mosquitto won't start
because of the password file permissions, whats going on?

**Response:** Use one publish-only device account and have the API hand its credentials to the
node over an authenticated request, so setup configures itself; the JWT in each payload still
enforces per-node ownership. For the config, certbot's include already sets the TLS protocols
and ciphers so don't redeclare them, and the broker's password file must be root-owned but
group-readable by `mosquitto`. Add a certbot deploy hook so the broker cert never goes stale.

**Implementation:** I added `GET /api/node/{id}/mqtt` and the `MQTT_DEVICE_*` settings, made
`setup_node.py` fetch and save the credentials, fixed the nginx config, committed the site
config and a certbot renewal hook, and added a script that provisions broker users with the
correct ownership and permissions.

---

## 20. Migrating Password Hashing to Argon2id (8 December 2026)

**Purpose:** To replace bcrypt with Argon2id.

**Input:** im moving from bcrypt to argon2id, whats the recommended way to add it?

**Response:** Use `argon2-cffi` and its `PasswordHasher`, which defaults to the Argon2id variant.
Make verification return `False` on any unknown or invalid hash instead of raising, so a bad row
is a normal failed login rather than a 500, and update the dependency and lockfile together.

**Implementation:** I replaced bcrypt with `argon2-cffi` in `auth.py`, updated the dependency and
`uv.lock`, and updated the README and landing page.

---

All code was written, reviewed and tested as part of the project; the AI output was used as
guidance and checked against the running system.
