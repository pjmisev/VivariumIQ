# vivariumiq Backend API README

> A centralized, community-driven local weather monitoring system backend. This repository contains the Python FastAPI server, responsible for authenticating contributors, validating incoming IoT telemetry, managing database relationships via SQLAlchemy, and serving live and historical weather data to the Android client.

---

## About the Backend API

The vivariumiq API acts as the central communication bridge between the outdoor Raspberry Pi weather stations (Contributors) and the Android application (Viewers and Contributors). It provides robust RESTful endpoints designed for high reliability, precise data validation, and strict separation of data sources.

---

## Key Features and Responsibilities

### For Raspberry Pi Nodes (Contributors)

* **Automated Telemetry Ingestion:** Secure endpoints to receive real-time JSON payloads containing temperature, humidity, atmospheric pressure, light levels, GPS coordinates, and timestamps.
* **Node Health and Diagnostics:** Endpoints for reporting node uptime, Wi-Fi status, and individual sensor operational flags (DHT22, BMP280, BH1750, GPS).
* **Node Management:** Registration, configuration, and ownership verification of hardware nodes.

### For the Android Client (Viewers and Contributors)

* **Live Weather Data Delivery:** Endpoints to serve current local weather conditions grouped by node or geographic coordinates.
* **Historical Queries:** Retrieval of historical time-series data for 24-hour and 7-day environmental trends.
* **Map and Location Services:** Endpoints exposing active node locations, status, and community metadata.
* **User and Alert Management:** Contributor authentication and customizable weather threshold alert configurations.

---

## Security and Validation

* **Data Validation:** Incoming payloads and user inputs are strictly validated using Pydantic models to reject malformed or invalid readings before touching the database.
* **Authentication and Authorization:** Password hashing via secure algorithms and token-based authentication ensuring only authorized contributors can manage their registered nodes.
* **Database Isolation:** Direct database access is strictly restricted to authorized backend modules using SQLAlchemy ORM.

---

## Technology Stack

* **Language:** Python 3.10+
* **Framework:** FastAPI
* **Data Validation:** Pydantic
* **ORM:** SQLAlchemy
* **Database:** MySQL / MariaDB
* **Testing:** Pytest and HTTPX
* **Version Control:** Git and GitHub

---

## Database Schema Overview

The backend interfaces with a relational MySQL database consisting of six primary tables:

* **`User`**: Stores account details, hashed passwords, and roles (Viewer or Contributor).
* **`Node`**: Tracks registered Raspberry Pi weather stations, ownership, location coordinates, and status.
* **`Weather_Reading`**: Time-series environmental data linked to a specific node.
* **`Node_Diagnostic`**: Hardware health metrics including uptime, Wi-Fi connectivity, and individual sensor statuses.
* **`Favourite`**: Junction table allowing users to save and pin preferred weather nodes.
* **`Alert`**: Stores user-defined threshold conditions for specific environmental measurements.

---

## Database Backups

The MySQL database is backed up automatically each day using a Bash script and cron on the Ubuntu AWS server.
- Backup method: mysqldump, compressed using gzip.
- Schedule: Daily at 00:00 UTC.
- Storage: /home/ubuntu/db_backup/.
- Retention: Backups older than six days are removed using find -mtime +6.
- Security: Backup files have restricted permissions.
Backup script: Database/backup_vivariumiq.sh

Cron configuration:
0 0 * * * /bin/bash /home/ubuntu/scripts/backup_vivariumiq.sh

The script must be copied to /home/ubuntu/scripts/backup_vivariumiq.sh before configuring cron. The backup directory must also exist. The cron entry is installed using sudo crontab -e.

Testing: The scheduled backup was verified on 1 November 2026 at 00:00 UTC. The compressed backup was successfully restored into a temporary MySQL database, with all six tables present.

## Getting Started and Installation

### Prerequisites

* Python 3.10 or higher installed on your system.
* A running MySQL or MariaDB database instance.

### Setup Instructions

1. Clone the repository:
```bash
git clone https://github.com/vivariumiq/vivariumiq-api.git
cd vivariumiq-api

```


2. Create and activate a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate

```


3. Install dependencies:
```bash
pip install -r requirements.txt

```


4. Configure your environment variables. Create a `.env` file in the root directory:


5. Initialize tables via SQLAlchemy or run database migrations.
6. Start the development server using Uvicorn:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

```



---

## API Documentation

Once the server is running, interactive documentation is automatically generated by FastAPI:

* **Swagger UI:** `http://localhost:8000/docs`
* **ReDoc:** `http://localhost:8000/redoc`

---

## Testing

Run the test suite using `pytest` to verify endpoint functionality, database interactions, and Pydantic validation rules:

```bash
pytest

```
