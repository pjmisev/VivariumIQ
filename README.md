<img src="static/icons/VivariumI_Banner.png" alt="VivariumIQ" width="100%">

# VivariumIQ

VivariumIQ is a full-stack IoT remote monitoring and behavioural tracking system for exotic pet enclosures. A Raspberry Pi 400 with a small sensor array continuously measures the enclosure microclimate, atmospheric pressure and animal activity; the telemetry streams over an MQTT publish/subscribe broker to a cloud-hosted FastAPI backend, which validates and stores it, builds hourly and daily summaries, and serves a web dashboard and REST API.

VivariumIQ watches the environment inside a vivarium, not the weather outside it. The same sensors that a weather station would use (temperature, humidity and pressure) are read here to keep an animal's habitat inside safe ranges, and a PIR sensor turns movement into activity and intrusion events. Everything is scoped to an enclosure that belongs to a user account.

This repository contains the backend API, the MQTT ingestion service and the web dashboard. The Raspberry Pi node that reads the hardware and publishes the telemetry lives in the companion [`VivariumIQ-Node`](https://github.com/pjmisev/VivariumIQ-Node) repository.

---

## Table of Contents

- [System Architecture and Hardware](#system-architecture-and-hardware)
- [Key Features](#key-features)
- [How It Works](#how-it-works)
- [Web Dashboard](#web-dashboard)
- [Security Implementation](#security-implementation)
- [Technology Stack](#technology-stack)
- [Repository Structure](#repository-structure)
- [Database Schema Overview](#database-schema-overview)
- [Database Backups](#database-backups)
- [Getting Started](#getting-started)
- [API Documentation](#api-documentation)
- [Authentication Guide](#authentication-guide)
- [Enclosure Nodes and MQTT](#enclosure-nodes-and-mqtt)
- [Hourly and Daily Summaries](#hourly-and-daily-summaries)
- [Testing](#testing)
- [Project Status and Known Issues](#project-status-and-known-issues)
- [Screencast and Demo](#screencast-and-demo)

---

## System Architecture and Hardware

**Controller:** Raspberry Pi 400 in a custom 3D-printed enclosure.

**Sensor array:**

- **DHT22** temperature and humidity sensor for the enclosure microclimate.
- **QMP6988** barometer for atmospheric pressure and slow trend analysis.
- **PIR** motion sensor for animal movement and enclosure-intrusion events.

<img src="docs/VivariumIQ_Fritzing.png" alt="VivariumIQ hardware wiring diagram (Fritzing)" width="100%">

**Communication protocols:** MQTTS between the Pi and the broker, HTTPS for the web dashboard and REST API, and MQTT publish/subscribe for telemetry ingestion.

**Backend and frontend:** FastAPI, Jinja2 templates, Tailwind CSS 4 and daisyUI 5 with a custom VivariumIQ light/dark theme.

**Database:** MySQL / MariaDB (MariaDB 12 in Docker Compose).

**Cloud infrastructure:** AWS, with Mosquitto, a MySQL database and the API running on the server.

The node talks to the backend over two transports: REST over HTTPS to log in, register the account and the enclosure, and verify the saved JWT; and MQTT over TLS to publish every reading, diagnostic and heartbeat. The backend subscribes to the broker, checks the JWT inside each payload against the enclosure owner, and stores the data.

---

## Key Features

- **Health status banner:** a front-and-centre, colour-coded dashboard indicator reflecting overall enclosure and environmental health (Optimal, Environmental Drift, Critical Alert).
- **Husbandry targets:** each enclosure can use one of 55 species presets or custom temperature, humidity and pressure ranges that drive the health banner and the "in target" status.
- **Motion and intrusion detection:** PIR events are ingested with every sample and rolled up into hourly and daily motion counts for behavioural and security insight.
- **Telemetry ingestion:** raw sensor samples, sensor-health diagnostics and heartbeats are received over MQTT and stored per enclosure.
- **Historical trends:** hourly aggregates and daily rollups of temperature, humidity, pressure and motion, exposed through dedicated REST endpoints.
- **Multi-enclosure management:** several enclosures can be registered and monitored from one account and switched between in the dashboard.
- **User accounts and alerts:** JWT-based authentication and user-defined threshold alerts per measurement.
- **Offline detection:** a watchdog keeps each enclosure's status in sync with how recently it reported, so stale enclosures flip to `offline` on their own.

---

## How It Works

```
Raspberry Pi 400 (enclosure node)          Mosquitto broker          VivariumIQ API
┌──────────────────────────┐            ┌──────────────┐         ┌────────────────────┐
│ DHT22 / QMP6988 / PIR     │            │              │         │  mqtt_listener.py  │
│ sensor loop publishes     │ ─────────▶ │  vivariumiq/ │ ──────▶ │  verifies the JWT, │
│ JSON every interval       │  publish   │ <node_id>/…  │         │  stores readings,  │
│                           │            │              │         │  diagnostics and   │
└──────────────────────────┘            └──────────────┘         │  heartbeats        │
        │                                                          └────────────────────┘
        │ 1. register the enclosure with the owner's JWT
        └────────── POST /api/node (HTTPS REST) ────────────────────▶ create_node endpoint
```

1. **Register** - the enclosure registers itself once with `POST /api/node`, sending the owner's JWT. The API takes the user id from the token, never from the request body, so an enclosure is always linked to the logged-in user.
2. **Publish** - the sensor loop reads the hardware and publishes each sample to `vivariumiq/<node_id>/reading`, including the owner's JWT in the payload.
3. **Verify and store** - `mqtt_listener.py` decodes the token, checks that it belongs to the user that registered the enclosure, stores the reading and marks the enclosure `active` with a fresh `last_seen`. Messages with a missing, expired or foreign token are ignored.
4. **Watch** - a watchdog reconciles each enclosure's status against the freshness of its newest reading, so an enclosure that stops reporting is marked `offline`.
5. **Summarise** - a scheduled job aggregates raw readings into hourly summaries, and the API rolls those up into daily figures on request.
6. **Serve** - the REST API and web dashboard expose live status, historical trends, diagnostics and alerts.

> Several database and MQTT identifiers still use the original `weather_*` and `vivariumiq` names for compatibility with enclosures already deployed. The product is VivariumIQ and the system monitors enclosures.

---

## Web Dashboard

The web interface is server-rendered with Jinja2 and progressively enhanced with a small vanilla JavaScript layer. Tailwind CSS 4, daisyUI 5 and Chart.js are vendored under `static/vendor/`, so there is no frontend build step or runtime CDN dependency.

| Route | Purpose |
|---|---|
| `/` | Public landing page with product overview and calls to action |
| `/login`, `/register` | Account access screens with inline validation and password-strength feedback |
| `/app` | Authenticated overview: health banner, stats, 24-hour chart, enclosure cards, alerts and activity |
| `/app/nodes` | Searchable enclosure list, status filters, target health and enclosure registration |
| `/app/nodes/{id}` | Per-enclosure telemetry, hourly/daily history, diagnostics, edit/delete and enclosure alerts |
| `/app/alerts` | Create, edit, pause and delete threshold alerts |
| `/app/profile` | Account settings, sign out and account deletion |

The dashboard talks to the existing REST API with the JWT stored in `localStorage`, so every write is still authorised by the backend. If a token expires, the client clears the session and redirects to `/login` with a return path. The light/dark theme is remembered per browser.

Each enclosure can use one of 55 species presets or custom temperature, humidity and pressure ranges. Those ranges drive the main health banner, the "in target" stat and the target status shown on every enclosure card, so the dashboard leads with husbandry health rather than raw charts.

### Demo mode

Set `DEMO_MODE_KEY` to a private value to let the host show the dashboard without a real account. Visiting `/demo?key=<value>` issues a signed 8-hour HttpOnly `viq_demo` cookie and redirects to `/app`, where readings, enclosures and alerts are generated locally by `static/js/demo-data.js` and no changes touch the database. A banner in the app and an **Exit demo** button (which clears the cookie via `/demo/exit`) make the mode obvious. Leaving `DEMO_MODE_KEY` unset keeps `/demo` returning 404.

---

## Security Implementation

- **Authentication and authorisation:** users register with an email and password, and receive a 24-hour JWT (HS256) on login. Passwords are hashed with bcrypt. Protected routes resolve the current user through the `get_current_user` dependency, and ownership is enforced either by comparing the user id inside the token with the record owner or through the `require_self` dependency.
- **Data in transit:** the Raspberry Pi publishes to Mosquitto over TLS on port 8883 using a Let's Encrypt certificate, and web traffic is served over HTTPS with a custom domain. The broker verifies the certificate hostname against the system CA store on both the node and the backend.
- **Data at rest:** database credentials, the JWT signing key, broker credentials and node tokens are read exclusively from environment variables, and the MariaDB data directory and nightly backups live on an encrypted volume on the server. `.env` and the broker password/ACL files are owner-only, and no secrets are committed to the repository (`.env` is gitignored and history is clean).
- **Input validation:** incoming payloads and user input are validated with Pydantic models before they reach the database. Invalid requests return `422`; API errors return JSON, while page routes render an HTML error page.
- **Database isolation:** direct database access is limited to the backend modules through the SQLAlchemy ORM.
- **Server hardening:** the production server runs with non-default settings, the broker certificate is verified against the system CA store, and the API binds to loopback behind a TLS-terminating reverse proxy.

See [Project Status and Known Issues](#project-status-and-known-issues) for the remaining hardening work.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.13+ (project pins 3.14 in `pyproject.toml`) |
| Framework | FastAPI |
| Data validation | Pydantic v2 |
| ORM | SQLAlchemy 2 (async engine and `AsyncSession`) |
| Database | MariaDB 12 / MySQL, asyncmy driver |
| Telemetry | MQTT / MQTTS, Eclipse Mosquitto, paho-mqtt |
| Templating | Jinja2 |
| Styling | Tailwind CSS 4, daisyUI 5, custom CSS, Inter and Plus Jakarta Sans |
| Auth | bcrypt, PyJWT |
| Packaging | uv |
| Containerisation | Docker, Docker Compose |
| Testing | pytest, FastAPI TestClient |
| Version control | Git and GitHub |

---

## Repository Structure

```
.
├── main.py                 # FastAPI app assembly: lifespan, middleware, exception handlers, router wiring
├── routers/                # APIRouter modules grouped by resource
│   ├── pages.py            # Landing, auth, app shell, demo and health routes
│   ├── nodes.py            # Enclosure CRUD and environment targets
│   ├── readings.py         # Reading CRUD, node ingestion and heartbeat
│   ├── diagnostics.py      # Diagnostic CRUD and node diagnostic ingestion
│   ├── users.py            # Accounts, login and current user
│   ├── alerts.py           # Threshold alert CRUD
│   ├── summaries.py        # Hourly and daily rollups
│   └── species.py          # Species preset listing
├── deps.py                 # Shared Annotated session and current-user dependencies
├── templating.py           # Shared Jinja2Templates instance
├── auth.py                 # Password hashing, JWT creation and dependencies
├── models.py               # SQLAlchemy models
├── schemas.py              # Pydantic request/response schemas
├── database.py             # Async engine, session factory and Base
├── mqtt_listener.py        # Mosquitto subscriber and telemetry ingestion
├── node_watchdog.py        # Reconciliation of enclosure status from reading freshness
├── hourly_summary.py       # Hourly aggregation job
├── mosquitto.conf          # Local broker configuration
├── mosquitto-tls.conf      # TLS listener configuration for the server
├── docker-compose.yml      # Local development: database, API and broker services
├── docker-compose.prod.yml # Production: API only, self-hosted database and broker
├── Dockerfile              # API image
├── deploy/                 # server deploy: nginx reverse proxy and the certbot renewal hook
├── scripts/                # server ops: broker user provisioning
├── AI_Chat_Log.md          # AI usage log for the assessment
├── database/
│   ├── schema.sql          # Database schema
│   └── backup_vivariumiq.sh    # Daily backup script
├── templates/              # Jinja2 landing, auth, dashboard, node, alert and profile pages
├── static/                 # Tailwind/daisyUI CSS, vendored frontend dependencies, JavaScript, icons and manifest
└── tests/                  # pytest suite
```

---

## Database Schema Overview

The backend uses a relational schema with six tables:

| Table | Purpose |
|---|---|
| `user` | Account details, bcrypt password hash, role and creation timestamp. |
| `node` | Registered enclosures, ownership, coordinates, location name, status and `last_seen`. |
| `weather_reading` | Raw time-series samples (temperature, humidity, pressure, motion detection) linked to an enclosure. |
| `hourly_summary` | Per-enclosure hourly averages, motion count, temperature min/max and reading count, unique per enclosure and hour. |
| `node_diagnostic` | Hardware health: uptime and flags for the DHT22, pressure and PIR sensors. |
| `alert` | User-defined thresholds (`>`, `<`, `>=`, `<=`, `==`) on a measurement for an enclosure. |

The full DDL is in `database/schema.sql`. Tables are also created automatically by SQLAlchemy on startup (`Base.metadata.create_all`). Because `create_all` does not alter existing tables, databases created before the PIR switch need a manual migration:

```sql
-- older databases created before the summary table was renamed
RENAME TABLE hourly_weather_summary TO hourly_summary;

ALTER TABLE weather_reading
    DROP COLUMN light_level,
    ADD COLUMN motion_detected BOOLEAN;

ALTER TABLE hourly_summary
    DROP COLUMN avg_light_level,
    ADD COLUMN motion_count INT NOT NULL DEFAULT 0;

ALTER TABLE node_diagnostic
    CHANGE COLUMN light_sensor_status pir_status BOOLEAN;
```

---

## Database Backups

The MySQL database is backed up automatically on the Ubuntu AWS server with a Bash script and cron.

- **Method:** `mysqldump --single-transaction`, compressed with gzip.
- **Schedule:** daily at 00:00 UTC.
- **Storage:** `/home/ubuntu/db_backup/`.
- **Retention:** backups older than six days are removed with `find -mtime +6`.
- **Permissions:** `umask 077`, so only the owner can read the dump.
- **Script:** `database/backup_vivariumiq.sh`.

Cron entry:

```cron
0 0 * * * /bin/bash /home/ubuntu/scripts/backup_vivariumiq.sh
```

Copy the script to `/home/ubuntu/scripts/backup_vivariumiq.sh` and make sure the backup directory exists before installing the entry with `sudo crontab -e`.

Restore check:

```bash
gunzip -c /home/ubuntu/db_backup/vivariumiq_<date>.sql.gz > /tmp/restore.sql
mysql -u root -p -e "CREATE DATABASE vivariumiq_restore_test"
mysql -u root -p vivariumiq_restore_test < /tmp/restore.sql
mysql -u root -p vivariumiq_restore_test -e "SHOW TABLES"
```

All six tables should be present, then drop the temporary database.

---

## Getting Started

### Prerequisites

- Python 3.14 or higher (only needed for local development)
- [uv](https://docs.astral.sh/uv/) for dependency management
- Docker with Compose (recommended), or MySQL/MariaDB and Mosquitto installed locally

### Option 1: Docker Compose (recommended)

One command starts MariaDB, the API and Mosquitto. The schema in `database/schema.sql` is applied automatically the first time the database volume is created. Create a `.env` file first (Compose reads it automatically) and set a signing key - the API refuses to start without one.

```bash
git clone https://github.com/pjmisev/VivariumIQ.git
cd VivariumIQ
cp .env.example .env
# edit .env and set SECRET_KEY to a long random string
docker compose up -d --build
```

- Dashboard: `http://localhost:8000/`
- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`
- MQTT broker: `localhost:1883` (for the enclosure nodes)

At minimum set:

```bash
SECRET_KEY=<long random string>
MARIADB_PASSWORD=<database password>
MARIADB_ROOT_PASSWORD=<root password>
```

`DATABASE_URL` and `MQTT_BROKER` are wired to the `db` and `mqtt` services inside Compose, so they do not need to be set for the container.

Useful commands:

```bash
docker compose ps                 # service status and health
docker compose logs -f api        # follow API and MQTT listener logs
docker compose down               # stop the stack, keep database data
docker compose down -v            # stop and delete the database volume
```

The API container runs the production server (`fastapi run`) from a prebuilt virtual environment, not a bind-mounted dev server.

### Production deployment (self-hosted database and broker)

The `db` and `mqtt` services in `docker-compose.yml` are for local development only. In production the MariaDB database and the Mosquitto broker are self-hosted on the server (the database is backed up by the cron job), so neither runs in Docker. `docker-compose.prod.yml` runs only the API container, using host networking so `localhost` inside the container is the host and it can reach the self-hosted database and broker directly.

**Prerequisites (on the server):**

* Docker Engine and the Docker Compose plugin installed.
* The self-hosted database running with `database/schema.sql` applied. With host networking the API connects over its loopback, so the default `bind-address = 127.0.0.1` is fine and the database user must be reachable as `'<user>'@'localhost'`.
* The self-hosted Mosquitto broker running (plain `1883`, or the TLS `8883` listener - see [MQTT over TLS](#mqtt-over-tls)).
* A reverse proxy (nginx) in front, terminating TLS on `443` and forwarding to `127.0.0.1:8000` for the dashboard. A ready config is in `deploy/nginx/vivariumiq.conf`; the API binds to `127.0.0.1` only, so the proxy is what exposes it publicly.

**1. Get the code:**

```bash
git clone https://github.com/pjmisev/VivariumIQ.git
cd VivariumIQ
git pull            # on later deploys
```

**2. Create `.env`** (Compose reads it automatically):

```bash
cp .env.example .env
```

Set at least:

```bash
DATABASE_URL=mysql+asyncmy://vivariumiq:<db-password>@localhost:3306/vivariumiq_db
SECRET_KEY=<long random string>
MQTT_BROKER=localhost              # or the hostname on the certificate when using TLS
MQTT_PORT=1883                     # 8883 with MQTT_TLS=true for TLS
MQTT_TLS=false
MQTT_CA_FILE=/etc/ssl/certs/ca-certificates.crt
```

`DATABASE_URL` and `SECRET_KEY` are required by the prod file, so Compose fails fast if either is missing.

**3. Build the image** (this builds only the api; MariaDB and Mosquitto are not involved in the build):

```bash
docker compose -f docker-compose.prod.yml build
```

**4. Start the container:**

```bash
docker compose -f docker-compose.prod.yml up -d
```

**5. Check it is up:**

```bash
docker compose -f docker-compose.prod.yml ps          # api should be healthy
curl -s http://localhost:8000/health                  # {"status":"ok"}
docker compose -f docker-compose.prod.yml logs -f api # follow the logs, Ctrl-C to stop
```

The api log should show `connected to mqtt broker ...` once the listener attaches to the host broker.

**6. Rebuild after a code update:**

```bash
git pull
docker compose -f docker-compose.prod.yml up -d --build
```

Useful commands:

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f api
docker compose -f docker-compose.prod.yml down          # stop the container
```

Because the container uses host networking, `localhost` in `DATABASE_URL` and `MQTT_BROKER` points at the server itself, and the plain `1883` listener is fine since that traffic stays on the machine. To use the TLS listener instead, set `MQTT_TLS=true`, `MQTT_PORT=8883` and `MQTT_BROKER` to the hostname on the certificate, since the certificate is verified against that hostname.

### Option 2: Local development

```bash
git clone https://github.com/pjmisev/VivariumIQ.git
cd VivariumIQ
cp .env.example .env
uv sync
uv run fastapi dev main.py --host 0.0.0.0 --port 8000
```

To run the broker from the Compose file only:

```bash
docker compose up mqtt
```

### Environment variables

Create `.env` in the project root:

| Variable | Description |
|---|---|
| `DATABASE_URL` | SQLAlchemy URL, for example `mysql+asyncmy://vivariumiq:vivariumiq@localhost:3306/vivariumiq_db`. |
| `SECRET_KEY` | Required. Long random string used to sign JWTs; the API refuses to start without it. |
| `MQTT_BROKER` | Broker hostname. Must be the real hostname when TLS is enabled. |
| `MQTT_PORT` | Broker port, `1883` by default, `8883` for TLS. |
| `MQTT_TLS` | Set to `true` to connect to the broker over TLS. |
| `MQTT_CA_FILE` | CA bundle used to verify the broker certificate. |
| `MQTT_USERNAME`, `MQTT_PASSWORD` | Broker credentials for the listener. Set these once the broker requires authentication. |
| `NODE_OFFLINE_TIMEOUT_SECONDS` | How long an enclosure may go without a reading before the watchdog marks it `offline` (default `300`). |
| `NODE_OFFLINE_CHECK_INTERVAL_SECONDS` | How often the watchdog reconciles enclosure status (default `30`). |
| `SUMMARY_INTERVAL_SECONDS` | How often the in-app scheduler aggregates the hourly summary (default `3600`). |
| `MARIADB_PASSWORD` | Docker Compose only: password for the `vivariumiq` database user. |
| `MARIADB_ROOT_PASSWORD` | Docker Compose only: MariaDB root password. |

> `DATABASE_URL` is required: the API refuses to start without it, so there is no silent fallback to a default database.

---

## API Documentation

FastAPI generates interactive documentation automatically while the server runs:

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

The landing page at `http://localhost:8000/` links to the API docs.

---

## Authentication Guide

The API uses token-based authentication. A user registers with an email and password, logs in to receive a JWT, and sends that token in the `Authorization` header for protected requests.

### 1. Register

Passwords are hashed with bcrypt before storage, so the plain-text password never reaches the database.

```bash
curl -X POST http://localhost:8000/api/user \
  -H "Content-Type: application/json" \
  -d '{"username": "pijus", "email": "pijus@example.com", "password": "S3curePass!"}'
```

### 2. Log in

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "pijus@example.com", "password": "S3curePass!"}'
```

Response:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

### 3. Use the token

Send the token as a Bearer token on protected endpoints:

```bash
curl http://localhost:8000/api/auth/me \
  -H "Authorization: Bearer <access_token>"
```

You can also use Swagger UI: log in, copy `access_token`, click **Authorize** and paste the token.

### How it works

- **Registration (`POST /api/user`)** rejects duplicate usernames and emails, hashes the password with bcrypt and stores the account with the default `user` role.
- **Login (`POST /api/auth/login`)** looks the user up by email and checks the bcrypt hash. Wrong credentials always return `401 Invalid email or password`, whether the email exists or not.
- **Token** is a JWT signed with `SECRET_KEY` using HS256. It contains the user id in `sub` and an expiry in `exp`, 24 hours in the future. Missing, invalid or expired tokens return `401 Invalid or expired token`.
- **Protection** uses the `get_current_user` dependency from `auth.py`:

```python
from auth import get_current_user

@app.get("/api/auth/me", response_model=UserResponse)
def get_me(current_user: Annotated[models.User, Depends(get_current_user)]):
    return current_user
```

The dependency decodes the token, loads the matching user and passes it to the endpoint. Ownership checks compare `current_user.user_id` with the stored record owner, and `/api/user/{user_id}/...` routes use `require_self`, which compares the URL id with the token id.

### Which endpoints need a token

All telemetry endpoints require a Bearer token and only return data for the enclosures owned by the logged-in account. Account creation, login and the static species presets are the only public routes.

| Endpoints | Requirements |
|---|---|
| `POST /api/user`, `POST /api/auth/login` | Public |
| `GET /api/species-presets` | Public |
| `GET /api/nodes`, `GET /api/node/{node_id}` | Token; only the caller's enclosures |
| `GET /api/readings`, `GET /api/reading/{reading_id}` | Token; only the caller's enclosures |
| `GET /api/diagnostics`, `GET /api/diagnostics/{diagnostic_id}` | Token; only the caller's enclosures |
| `GET /api/nodes/{node_id}/summaries/hourly`, `/daily` | Token; enclosure owner only |
| `GET /api/auth/me` | Token |
| `POST /api/node` | Token; the enclosure is owned by the logged-in user |
| `PATCH /api/node/{node_id}`, `DELETE /api/node/{node_id}` | Token; enclosure owner only |
| `POST /api/node/{node_id}/reading` | Token; enclosure owner only |
| `POST /api/node/{node_id}/diagnostic` | Token; enclosure owner only |
| `POST /api/node/{node_id}/heartbeat` | Token; enclosure owner only |
| `GET /api/alerts` | Token; only the caller's alerts |
| `GET /api/user/{user_id}` | Token; the account owner only |
| `POST /api/alert` | Token; the alert is owned by the logged-in user |
| `GET /api/alert/{alert_id}`, `PATCH`, `DELETE` | Token; alert owner only |

Two error codes are used:

- **401** - no token, or the token is invalid or expired.
- **403** - the token is valid but belongs to another user.

Note for the frontend and node clients: `POST /api/node` and `POST /api/alert` take the user from the token, not from the request body.

---

## Enclosure Nodes and MQTT

The Raspberry Pi enclosures do not post telemetry through the REST API. They publish JSON messages to Mosquitto, and the backend listens on the broker and stores everything. Enclosure registration is the only REST step, and it requires a JWT.

### Topics

| Topic | Payload | Stored as |
|---|---|---|
| `vivariumiq/<node_id>/reading` | `temperature`, `humidity`, `pressure`, `motion_detected`, `token` | Row in `weather_reading` |
| `vivariumiq/<node_id>/diagnostic` | `uptime`, sensor status flags, `token` | Row in `node_diagnostic` |
| `vivariumiq/<node_id>/heartbeat` | `token` | Updates enclosure `status` and `last_seen` |

Every payload must contain the `token` field with the enclosure owner's JWT. The listener checks that the token belongs to the user that registered the enclosure; otherwise the message is ignored.

Example reading payload:

```json
{
  "temperature": 27.5,
  "humidity": 72.0,
  "pressure": 1013.2,
  "motion_detected": true,
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

Any field except `token` may be `null` if that sensor failed its read. Partial readings are accepted.

Example diagnostic payload:

```json
{
  "uptime": 86400,
  "dht22_status": true,
  "pressure_sensor_status": true,
  "pir_status": false,
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

### Setting up an enclosure

1. **Start the backend stack** (database, API and broker):

```bash
docker compose up -d --build
```

2. **Create a user and log in** to get the JWT the enclosure will use:

```bash
curl -X POST http://<api-host>:8000/api/user \
  -H "Content-Type: application/json" \
  -d '{"username": "pijus", "email": "pijus@example.com", "password": "S3curePass!"}'

curl -X POST http://<api-host>:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "pijus@example.com", "password": "S3curePass!"}'
```

Copy the `access_token` from the response.

3. **On the Raspberry Pi 400**, clone the node client repository and install its sensor libraries. Set the API URL and broker address; the setup script fetches the JWT and broker credentials for you (see the node README).

4. **Register the enclosure** with `POST /api/node`, so a valid JWT is required. The script prints the new enclosure id; put it into the node configuration.

5. **Run the sensor loop.** Samples are published to the broker, the API stores them, and the enclosure becomes `active` at `GET /api/node/{node_id}`.

The broker runs in Docker Compose (`docker compose up mqtt`), or on a separate machine with `mosquitto -c mosquitto.conf`.

### MQTT over TLS

By default the broker listens on port 1883 in plain text, so the JWT in every payload travels unencrypted. The production deployment adds a second TLS listener on port 8883 using the Let's Encrypt certificate already on the server, so enclosures can verify it with the normal system CA store and no custom certificates are needed.

**On the server** (one-time setup):

```bash
# Let's Encrypt files are root only; copy them somewhere Mosquitto can read
sudo mkdir -p /etc/mosquitto/certs
sudo cp /etc/letsencrypt/live/<your-domain>/fullchain.pem /etc/mosquitto/certs/
sudo cp /etc/letsencrypt/live/<your-domain>/privkey.pem /etc/mosquitto/certs/
sudo chown -R mosquitto:mosquitto /etc/mosquitto/certs

# Install the TLS listener config from this repo
sudo cp mosquitto-tls.conf /etc/mosquitto/conf.d/vivariumiq-tls.conf
sudo systemctl restart mosquitto
sudo ss -tlnp | grep 8883   # should show mosquitto listening on 0.0.0.0:8883
```

The certificate is renewed roughly every 90 days. Install the deploy hook in `deploy/letsencrypt/renewal-hook-vivariumiq.sh` as `/etc/letsencrypt/renewal-hooks/deploy/vivariumiq-mosquitto.sh` so certbot re-copies the files and restarts Mosquitto after each renewal; otherwise the broker serves the stale certificate and the nodes stop connecting.

Open port **8883** in the AWS security group, as was done for 80, 443 and 1883.

**On the backend**, set `MQTT_TLS=true` in `.env`. The listener then verifies the broker certificate against the system CA store. `MQTT_BROKER` must be the real hostname, not `localhost`, because the certificate is issued for the hostname and a localhost connection fails verification. A successful connection logs `connected to mqtt broker ... over tls`.

**On the node**, configure paho's `tls_set()`, use port 8883 and point the broker address at the same hostname.

### Broker authentication

TLS protects the bytes on the wire but still lets anyone who can reach the broker publish. The broker is therefore configured to require a username and password, and an ACL restricts what each principal may do:

- the **API** connects with `MQTT_USERNAME`/`MQTT_PASSWORD` and may only *read* the `vivariumiq/#` tree so it can subscribe to node messages;
- the **enclosures** share one publish-only account (`MQTT_DEVICE_USERNAME`) and may only *write* to `vivariumiq/#`. The JWT inside each payload is still checked against the node owner, so a device cannot inject data for an enclosure it does not own.

This is enforced at the broker by `allow_anonymous false`, a `password_file` and an `acl_file` (see `mosquitto-tls.conf` and the checked-in `mosquitto/acl` example).

Provision the two accounts on the server once (or use `scripts/provision_broker_user.sh`, which does the same and restarts the broker):

```bash
sudo mosquitto_passwd -c /etc/mosquitto/passwd vivariumiq-api                      # API listener user
sudo mosquitto_passwd -b /etc/mosquitto/passwd vivariumiq-node <device-password>   # enclosure publish user
sudo systemctl restart mosquitto
```

Set `MQTT_USERNAME=vivariumiq-api`/`MQTT_PASSWORD=<api-password>` and `MQTT_DEVICE_USERNAME=vivariumiq-node`/`MQTT_DEVICE_PASSWORD=<device-password>` in the backend `.env`.

Node setup is automatic: after registering, the node calls `GET /api/node/{id}/mqtt` with its JWT and the API returns the shared publish credentials, which `setup_node.py` writes to `.env`. No manual step is needed per enclosure.

To confirm TLS is enforced, a plain connection to 8883 must fail while one with the CA file succeeds:

```bash
# Should fail the handshake - no CA given
mosquitto_pub -h <broker-host> -p 8883 -t "vivariumiq/test/heartbeat" -m '{}'

# Should succeed
mosquitto_pub -h <broker-host> -p 8883 \
  --cafile /etc/ssl/certs/ca-certificates.crt \
  -u vivariumiq-node -P <device-password> \
  -t "vivariumiq/test/heartbeat" -m '{}'
```

Port 1883 stays available as a fallback for the backend listener on the same machine, where traffic never leaves the server.

### Troubleshooting

- **Token expired** - tokens last 24 hours. If an enclosure stops storing readings, the backend log says `token is missing or wrong for node <id>`. Log in again and update the node token.
- **Enclosure not registered** - messages for unknown enclosure ids are ignored (`node <id> does not exist`). Register the enclosure first.
- **Wrong enclosure id** - the node id must match the id returned at registration.
- **Broker unreachable** - the node client reports no connection to the broker and keeps its sensor loop running; data resumes when the broker returns.
- **Authentication failed** - a node shows `(TLS connection to broker failed)` with `Not authorized` when its broker username/password is missing or wrong; add it to the node `.env` and the broker `password_file`.
- **TLS certificate errors** - usually the broker is serving a stale certificate after renewal, or the client connects to `localhost`/an IP instead of the hostname on the certificate.

### Verifying it works

```bash
# Watch the raw messages on the broker
mosquitto_sub -h <broker-host> -p 8883 --cafile /etc/ssl/certs/ca-certificates.crt \
  -u vivariumiq-api -P <api-password> -t "vivariumiq/#"

# Check the enclosure went active
curl http://<api-host>:8000/api/node/1

# Check the readings arrived
curl http://<api-host>:8000/api/readings
```

---

## Hourly and Daily Summaries

`hourly_summary.py` aggregates the previous hour of raw readings per enclosure into `hourly_summary`: average temperature, humidity and pressure, total motion detections, plus minimum and maximum temperature and the reading count. Re-running the job for the same hour updates the existing row, so it is safe to repeat.

The API runs this job itself: a scheduler started alongside the app aggregates every `SUMMARY_INTERVAL_SECONDS` (default 3600), so summaries no longer depend on an external crontab. The job can still be run by hand:

```bash
uv run python hourly_summary.py
```

The API exposes the results:

- `GET /api/nodes/{node_id}/summaries/hourly` - stored hourly aggregates, newest first.
- `GET /api/nodes/{node_id}/summaries/daily` - daily rollups computed from the hourly table.

---

## Testing

The test suite covers authentication, enclosure ownership, reading ingestion, heartbeats, the watchdog and the `401`/`403` paths. It runs against an in-memory SQLite database through the async engine, so no database or broker is needed.

```bash
uv run pytest
```

The tests live in `tests/`, with the shared async client fixture in `tests/conftest.py`.

---

## Project Status and Known Issues

Implemented in this repository:

- User registration, login, JWT authentication and ownership checks
- Enclosure registration and management, with species presets and environment targets
- MQTT ingestion for readings, diagnostics and heartbeats, with TLS and broker authentication
- Enclosure status reconciliation: a watchdog marks stale enclosures `offline`
- Hourly aggregation and daily summary endpoints
- Threshold alert CRUD
- Web landing page, login/register screens and responsive app shell
- Dashboard with health banner, microclimate chart, enclosure cards, alerts and recent activity
- Enclosure list and per-enclosure views for telemetry, hourly/daily history, diagnostics and alert management
- Profile settings and account deletion
- Light and dark themes plus HTML error pages
- Daily database backups

Not yet complete in this repository:

- The biological clock / liveliness index is part of the product concept; the backend stores the raw signals it will use but does not compute the index yet.
- Multi-enclosure profiles and actuator controls are still being built.
- Actuator commands (LED and buzzer) are not exposed by the API yet.

---

## Screencast and Demo

A complete video walkthrough covering the system architecture, security implementation, live end-to-end demo and known issues:

- [Link to Screencast/Demo]
