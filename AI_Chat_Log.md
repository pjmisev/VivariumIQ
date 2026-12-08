# AI Usage Declaration and Chat Log — VivariumIQ

I used **DeepSeek V4.1 Flash** (via the Kilo coding assistant) during the development of
VivariumIQ. VivariumIQ is an IoT remote monitoring and behavioural tracking system for exotic
pet enclosures, made up of two repositories: **VivariumIQ**, the cloud-hosted FastAPI backend,
REST API and dashboard, and **VivariumIQ-Node**, the Raspberry Pi telemetry node.

I used the assistant to sanity-check design decisions, look up library and API specifics, and
draft documentation. The architecture, implementation, hardware wiring and testing were mine;
every suggestion was adapted to the project and checked against the running system.

The prompts used included the following. For each, I've noted the interaction, the guidance I
took, and what I actually implemented and committed.

- "my readme reads like a weather station project but it actually monitors vivariums, whats the cleanest way to reframe it without breaking the code?"
- "the brief says to use the pub-sub service to secure the channels but right now anyone can connect to mosquitto, whats the simplest way to lock it down?"
- "my nodes never go offline in the ui because status only changes when a message arrives, how should i work out if a node is really offline?"
- "a load of my endpoints have no login at all, what's the cleanest way to require auth and only return the caller's data?"
- "i've got a default SECRET_KEY fallback in auth.py, the brief treats default server config as a zero, how should i handle it instead?"
- "my hourly summary is a cron job, i'd rather it ran inside the app so it's part of the deployment, whats a clean pattern?"
- "my barometer is a QMP6988, not a bmp280, and there's no adafruit driver for it, whats the best approach?"
- "my i2c writes to the sensor fail with errno 121 but reads work fine, why would that be?"
- "provisioning a broker password for every node by hand makes setup painful, how can i make it automatic without losing the security?"
- "my dht22 keeps giving checksum errors on the pi, is my wiring wrong or is it something else?"
- "im moving from bcrypt to argon2id, whats the recommended way to add it?"
- "my nginx config fails with duplicate ssl directives, and mosquitto won't start because of the password file permissions, whats going on?"

The output was used to research and understand Docker and nginx configuration, Mosquitto
password files and access control lists, Argon2id hashing, the QMP6988 register map and
compensation, and the mechanics of the paho MQTT client. All code was written, reviewed and
tested as part of the project; the AI output was used as guidance and verified against the
running system.

---

## 1. Reframing the Project Around Enclosures (3 December 2026)

**Purpose:** To stop the README and the schema reading like a weather project, since the
system monitors vivariums.

**Input:** my readme reads like a weather station project but it actually monitors vivariums,
whats the cleanest way to reframe it without breaking the code?

**Response:** Rewrite the prose around enclosure monitoring and leave the MQTT topic prefix
alone for now since deployed nodes use it, but rename the data identifiers properly: the table
and model names are safe to change as long as every reference is updated together. If old
databases matter, a `RENAME TABLE` covers it; otherwise treat the schema as fresh.

**Implementation:** I rewrote the README around enclosure and behavioural monitoring, removed
the "weather" framing, and later renamed `WeatherReading`/`weather_reading` to `Reading`/`reading`
across the model, schema, MQTT listener, watchdog, summary job, routes and tests, treating the
schema as fresh.

---

## 2. Securing the Publish/Subscribe Channels (4 December 2026)

**Purpose:** To stop anyone on the network from publishing to the broker, as the brief requires
channel access to be secured.

**Input:** the brief says to use the pub-sub service to secure the channels but right now anyone
can connect to mosquitto, whats the simplest way to lock it down?

**Response:** Use the broker's own controls: set `allow_anonymous false`, add a `password_file`
and an `acl_file`, and follow least privilege — one account that can only read the telemetry
tree for the backend, and one that can only publish for the devices. Keep the plaintext
listener on loopback and put the TLS listener on 8883 so the nodes talk over TLS.

**Implementation:** I added the password and ACL files, gave the API read access to `vivariumiq/#`
and the device account publish access, added username/password support to the listener, and
documented provisioning the accounts.

---

## 3. Deriving Enclosure Status with a Watchdog (5 December 2026)

**Purpose:** To make enclosures show as offline when they stop reporting.

**Input:** my nodes never go offline in the ui because status only changes when a message
arrives, how should i work out if a node is really offline?

**Response:** Don't rely on a `last_seen` that only updates on messages. Derive the status from
the newest reading timestamp, since readings are written by both the HTTP and MQTT paths, and
take `now` from the database clock so it lines up regardless of timezone. Run it as a
background task and only change the stored status when it actually differs.

**Implementation:** I added `node_watchdog.py`, an async task started from the app lifespan that
reconciles every enclosure's status against a timeout, with tests.

---

## 4. Locking Down the Unauthenticated Endpoints (7 December 2026)

**Purpose:** To close the endpoints that had no login, which the brief treats as a zero.

**Input:** a load of my endpoints have no login at all, what's the cleanest way to require auth
and only return the caller's data?

**Response:** Add the current-user dependency and scope every query to the owner rather than
just checking the token exists. Remove the unused bulk write endpoints entirely, since they're
an anonymous write path, and scope any listing endpoints to the caller too.

**Implementation:** I required authentication and owner scoping on the node, reading, diagnostic
and summary routes, removed the legacy `POST/PATCH/DELETE` reading and diagnostic endpoints,
removed the public user listing, scoped alerts to the owner, and updated the tests.

---

## 5. Failing Fast on Missing Configuration (8 December 2026)

**Purpose:** To remove the default secrets, which the brief treats as a zero.

**Input:** i've got a default SECRET_KEY fallback in auth.py, the brief treats default server
config as a zero, how should i handle it instead?

**Response:** Fail fast: raise at startup if the signing key or database URL is missing, and
make Compose require them with `:?` so a misconfigured deploy can't silently run with a known
secret. Keep the defaults out of the code entirely.

**Implementation:** I removed the hardcoded `SECRET_KEY` and database fallbacks so the API
raises if either is unset, made Compose require them, and updated the docs and tests.

---

## 6. Running the Hourly Summary In-App (8 December 2026)

**Purpose:** To make the data processing part of the deployed app rather than a cron job.

**Input:** my hourly summary is a cron job, i'd rather it ran inside the app so it's part of the
deployment, whats a clean pattern?

**Response:** Run it as a background asyncio task started from the lifespan, on an interval,
and cancel it on shutdown. Make the write an upsert so re-running for the same hour is safe.

**Implementation:** I moved the aggregation into an in-app scheduler started with the app, kept
the manual script entry point, and added an interval setting.

---

## 7. Supporting the QMP6988 Barometer (8 December 2026)

**Purpose:** To replace the BMP280 with the QMP6988, which has no Adafruit driver.

**Input:** my barometer is a QMP6988, not a bmp280, and there's no adafruit driver for it, whats
the best approach?

**Response:** Port the reference implementation: read the on-chip calibration coefficients,
parse them, apply the datasheet compensation, and convert the result to hPa. Probe the two I2C
addresses and validate the chip id.

**Input:** my i2c writes to the sensor fail with errno 121 but reads work fine, why would that be?

**Response:** A few boards NAK the standalone write transaction while combined write-then-read
transactions succeed, so send each register write as a combined write-then-read, and treat the
soft reset as best-effort rather than aborting on it.

**Implementation:** I added a QMP6988 driver to `node/sensors.py` (address auto-detect,
best-effort reset, combined write, hPa output), added a hardware test script, and swapped the
BMP280 dependency out.

---

## 8. Automatic Broker Credentials for Nodes (8 December 2026)

**Purpose:** To remove the manual per-node broker password step that made setup painful.

**Input:** provisioning a broker password for every node by hand makes setup painful, how can i
make it automatic without losing the security?

**Response:** Use one publish-only device account and have the API hand its credentials to the
node over an authenticated request, so setup configures itself. The per-node ownership is still
enforced by the JWT in each payload, so a device can't publish for an enclosure it doesn't own.

**Implementation:** I added `GET /api/node/{id}/mqtt` (ownership-checked), the `MQTT_DEVICE_*`
settings, and made `setup_node.py` fetch and save the credentials instead of prompting.

---

## 9. Making the DHT22 Reliable Enough (8 December 2026)

**Purpose:** To stop the DHT22 producing `n/a` on many samples.

**Input:** my dht22 keeps giving checksum errors on the pi, is my wiring wrong or is it
something else?

**Response:** If it reads even occasionally, the wiring is fine — the bit-banged DHT22 driver is
just timing-sensitive. Retry each read a couple of times and carry the previous good value
forward when all attempts fail.

**Implementation:** I made the sampling loop try the DHT22 up to three times per sample and
report the last good temperature and humidity if the current read fails.

---

## 10. Deployment Hardening (8 December 2026)

**Purpose:** To fix the nginx and Mosquitto issues hit during the AWS deployment.

**Input:** my nginx config fails with duplicate ssl directives, and mosquitto won't start because
of the password file permissions, whats going on?

**Response:** Certbot's `options-ssl-nginx.conf` already sets the TLS protocols and ciphers, so
don't redeclare them. Mosquitto runs as its own user, so the password file has to be root-owned
but group-readable by `mosquitto` (`root:mosquitto`, mode `0640`) — world-readable is what it
warns about. For the TLS certificate, add a certbot deploy hook so the broker never serves a
stale cert after renewal.

**Implementation:** I fixed the nginx config, committed the site config and a certbot renewal
hook, and added a script that provisions broker users with the correct ownership and permissions.

---

## 11. Migrating Password Hashing to Argon2id (8 December 2026)

**Purpose:** To replace bcrypt with Argon2id.

**Input:** im moving from bcrypt to argon2id, whats the recommended way to add it?

**Response:** Use `argon2-cffi` and its `PasswordHasher`, which defaults to the Argon2id variant.
Make verification return `False` on any unknown or invalid hash instead of raising, so a bad row
becomes a normal failed login rather than a 500. Update the dependency and the lockfile together.
Note that old bcrypt hashes can't be verified once you switch, so existing accounts need to
re-register unless you keep a fallback hasher.

**Implementation:** I replaced bcrypt with `argon2-cffi` in `auth.py`, updated the dependency and
`uv.lock`, and updated the README and landing page.

---

All code was written, reviewed and tested as part of the project; the AI output was used as
guidance and checked against the running system.
