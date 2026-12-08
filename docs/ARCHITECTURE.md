# VivariumIQ — System Architecture

VivariumIQ is a cloud-hosted IoT system that monitors exotic pet enclosures. A Raspberry Pi
node reads the enclosure environment and streams telemetry over a secure publish/subscribe
broker to a FastAPI web server running on AWS, which stores the data in MariaDB, derives
hourly/dayly summaries, and serves a web dashboard and REST API behind a login.

This document is the architecture diagram and security explanation required by the brief.

## Architecture diagram

```mermaid
flowchart LR
    subgraph NODE["Raspberry Pi 400 — enclosure node"]
        SEN["Sensors<br/>QMP6988 (pressure) · DHT22 (temp/humidity) · PIR (motion)"]
        TEL["Telemetry loop<br/>node/telemetry.py"]
        PROV["Provisioning client<br/>node/auth_client.py"]
        PUB["MQTT publisher<br/>node/mqtt_client.py"]
        SEN -->|"I2C · 1-Wire · GPIO"| TEL
        TEL --> PUB
    end

    subgraph AWS["AWS EC2 (Ubuntu) — cloud web server"]
        NGINX["nginx<br/>TLS :443 (reverse proxy)"]
        API["FastAPI app<br/>127.0.0.1:8000<br/>REST API + dashboard<br/>+ MQTT listener + node watchdog + summary scheduler"]
        BROKER["Mosquitto broker<br/>:8883 MQTTS (nodes)<br/>:1883 loopback (API)"]
        DB[("MariaDB<br/>vivariumiq_db<br/>127.0.0.1:3306")]
        NGINX -->|"HTTP proxy → 127.0.0.1:8000"| API
        BROKER -->|"subscribe vivariumiq/#"| API
        API -->|"SQLAlchemy async (asyncmy)"| DB
    end

    BROWSER["User browser"]
    LE["Let's Encrypt certs<br/>(certbot + renewal hook)"]

    PROV -->|"1  HTTPS :443 — register / login / fetch broker creds<br/>(JWT bearer)"| NGINX
    PUB  -->|"2  MQTTS :8883 — publish vivariumiq/{node_id}/{reading,diagnostic,heartbeat}<br/>(TLS + broker user/password)"| BROKER
    BROWSER -->|"7  HTTPS :443 — dashboard + REST API<br/>(JWT in Authorization header)"| NGINX
    LE -.->|"TLS certificates"| NGINX
    LE -.->|"TLS certificate"| BROKER
```

## Data flow (numbered)

1. **Provisioning** — the node logs in / registers over **HTTPS**, receives a JWT, registers
   the enclosure, and fetches its broker credentials from `GET /api/node/{id}/mqtt`.
2. **Publish** — the sensor loop publishes each sample over **MQTTS (TLS 8883)** to
   `vivariumiq/{node_id}/reading`, with the owner's JWT inside the payload.
3. **Subscribe** — the API's MQTT listener is subscribed to `vivariumiq/#` on the broker.
4. **Verify + store** — the listener decodes the JWT, checks it matches the node owner, and
   writes the row to MariaDB (updating `node.status`/`last_seen`).
5. **Reconcile** — the node watchdog marks enclosures `offline` when their newest reading is
   stale; a scheduler aggregates the previous hour into `hourly_summary`.
6. **Serve** — the dashboard and REST API read from the database and render trends, health and
   alerts.
7. **Consume** — the user's browser loads the dashboard over **HTTPS**, authenticated with a
   JWT; all reads and writes are owner-scoped.

## Security map

| Boundary / asset | Control |
|---|---|
| **IoT device** | 3.3V sensor wiring; credentials and the JWT only in `.env` (owner-only, not committed); the node never exposes a service to the network. |
| **Device → broker (communication channel)** | **MQTTS** on 8883: TLS with the Let's Encrypt certificate verified against the system CA store; broker requires a **username/password** (no anonymous), and the ACL restricts the device account to **publish only**. |
| **Broker access control** | `allow_anonymous false`; `password_file` + `acl_file` (API account = read `vivariumiq/#`, device account = write `vivariumiq/#`); TLS listener enforces TLSv1.2+. |
| **Payload integrity** | Every payload carries the owner's **JWT (HS256)**; the listener drops anything with a missing, expired, or mismatched token, so a device cannot publish for an enclosure it does not own. |
| **Web server access** | **HTTPS** terminated by nginx (HSTS + security headers) in front of the API on loopback; interactive endpoints require a **Bearer JWT** (24h) and are owner-scoped; account creation/login are the only public routes. |
| **Application** | Passwords hashed with **Argon2id**; no default secrets (the API refuses to start without `SECRET_KEY`/`DATABASE_URL`); login errors are non-enumerating. |
| **Database access** | MariaDB bound to **127.0.0.1**, reached only by the backend over loopback with a **dedicated least-privilege user**; the API never exposes the database. |
| **Data in transit** | HTTPS (dashboard/REST) and MQTTS (telemetry) on every hop that leaves a host; the API↔broker and API↔database hops stay on loopback. |
| **Data at rest** | Secrets only in environment variables; `.env` and the broker password/ACL files are owner-only (root/`mosquitto`); the MariaDB data directory and nightly `mysqldump` backups live on an **encrypted EBS volume**; Argon2id password hashes are salted. |
| **Certificates** | Let's Encrypt for the custom domain, renewed by certbot; a deploy hook re-copies the certificate for Mosquitto and restarts the broker so it never serves a stale cert. |

## Components

| Layer | Technology |
|---|---|
| IoT node | Raspberry Pi 400, QMP6988 / DHT22 / PIR, Python, paho-mqtt, Blinka |
| Publish/subscribe | Eclipse Mosquitto (TLS, password file, ACL) |
| Web server | FastAPI + Uvicorn (REST + Jinja2 dashboard), behind nginx |
| Database | MariaDB (MySQL-compatible), async SQLAlchemy |
| Cloud | AWS EC2, custom HTTPS domain, Let's Encrypt |
