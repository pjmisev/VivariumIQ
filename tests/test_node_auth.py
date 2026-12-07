from httpx import AsyncClient


async def register_and_login(client: AsyncClient) -> str:
    response = await client.post(
        "/api/user",
        json={"username": "pijus", "email": "pijus@example.com", "password": "S3curePass!"},
    )
    assert response.status_code == 201
    response = await client.post(
        "/api/auth/login",
        json={"email": "pijus@example.com", "password": "S3curePass!"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


async def create_other_user_token(client: AsyncClient) -> str:
    await client.post(
        "/api/user",
        json={"username": "raivis", "email": "raivis@example.com", "password": "S3curePass!"},
    )
    response = await client.post(
        "/api/auth/login",
        json={"email": "raivis@example.com", "password": "S3curePass!"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


async def test_create_node_requires_token(client):
    response = await client.post("/api/node", json={"node_name": "Pi 5"})
    assert response.status_code == 401


async def test_create_node_with_token(client):
    token = await register_and_login(client)
    response = await client.post(
        "/api/node",
        json={"node_name": "Pi 5", "latitude": 53.35, "longitude": -6.26},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["node_name"] == "Pi 5"
    assert body["user_id"] == 1
    assert body["status"] == "inactive"


async def test_ingest_reading_requires_token(client):
    token = await register_and_login(client)
    response = await client.post(
        "/api/node",
        json={"node_name": "Pi 5"},
        headers={"Authorization": f"Bearer {token}"},
    )
    node_id = response.json()["node_id"]
    response = await client.post(
        f"/api/node/{node_id}/reading",
        json={"temperature": 21.5, "humidity": 48.0},
    )
    assert response.status_code == 401


async def test_ingest_reading_with_token(client):
    token = await register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = await client.post("/api/node", json={"node_name": "Pi 5"}, headers=headers)
    node_id = response.json()["node_id"]
    response = await client.post(
        f"/api/node/{node_id}/reading",
        json={"temperature": 21.5, "humidity": 48.0, "pressure": 1013.2, "motion_detected": True},
        headers=headers,
    )
    assert response.status_code == 201
    assert response.json()["node_id"] == node_id
    node = (await client.get(f"/api/node/{node_id}", headers=headers)).json()
    assert node["status"] == "active"


async def test_ingest_reading_for_other_users_node(client):
    token = await register_and_login(client)
    response = await client.post(
        "/api/node",
        json={"node_name": "Pi 5"},
        headers={"Authorization": f"Bearer {token}"},
    )
    node_id = response.json()["node_id"]
    other_token = await create_other_user_token(client)
    response = await client.post(
        f"/api/node/{node_id}/reading",
        json={"temperature": 21.5},
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert response.status_code == 403


async def test_heartbeat_updates_last_seen(client):
    token = await register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = await client.post("/api/node", json={"node_name": "Pi 5"}, headers=headers)
    node_id = response.json()["node_id"]
    response = await client.post(f"/api/node/{node_id}/heartbeat", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "active"
    assert body["last_seen"] is not None


async def test_readings_support_scoping_and_limit(client):
    token = await register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    node_one = (
        await client.post("/api/node", json={"node_name": "Pi 5"}, headers=headers)
    ).json()["node_id"]
    node_two = (
        await client.post("/api/node", json={"node_name": "Pi Zero"}, headers=headers)
    ).json()["node_id"]

    for temperature in (20.0, 21.0, 22.0):
        await client.post(
            f"/api/node/{node_one}/reading",
            json={"temperature": temperature, "humidity": 48.0},
            headers=headers,
        )
    for temperature in (23.0, 24.0):
        await client.post(
            f"/api/node/{node_two}/reading",
            json={"temperature": temperature, "humidity": 50.0},
            headers=headers,
        )

    response = await client.get(f"/api/readings?node_id={node_one}&limit=2", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 2
    assert all(reading["node_id"] == node_one for reading in response.json())

    response = await client.get("/api/readings?limit=10", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 5

    assert (await client.get("/api/readings?limit=0", headers=headers)).status_code == 422


async def test_telemetry_endpoints_require_token(client):
    # the read paths are no longer public
    assert (await client.get("/api/nodes")).status_code == 401
    assert (await client.get("/api/readings")).status_code == 401
    assert (await client.get("/api/diagnostics")).status_code == 401
    assert (await client.get("/api/node/1")).status_code == 401


async def test_node_reads_are_scoped_to_the_owner(client):
    token = await register_and_login(client)
    node_id = (
        await client.post(
            "/api/node",
            json={"node_name": "Pi 5"},
            headers={"Authorization": f"Bearer {token}"},
        )
    ).json()["node_id"]

    other_token = await create_other_user_token(client)
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # the other account cannot see or read this node
    assert (await client.get(f"/api/node/{node_id}", headers=other_headers)).status_code == 403
    assert (await client.get(f"/api/node/{node_id}/targets", headers=other_headers)).status_code == 403
    listed = (await client.get("/api/nodes", headers=other_headers)).json()
    assert all(item["node_id"] != node_id for item in listed)
    # readings are filtered to the caller's nodes, so nothing leaks
    assert (await client.get("/api/readings", headers=other_headers)).json() == []


async def test_legacy_telemetry_write_endpoints_are_removed(client):
    # the unused bulk write endpoints were deleted to close the unauthenticated
    # write path; only the node-scoped ingestion endpoints remain
    assert (await client.post("/api/reading", json={})).status_code in (404, 405)
    assert (await client.post("/api/diagnostics", json={})).status_code in (404, 405)


async def test_demo_mode_activation(client, monkeypatch):
    monkeypatch.delenv("DEMO_MODE_KEY", raising=False)
    assert (await client.get("/demo?key=anything", follow_redirects=False)).status_code == 404

    monkeypatch.setenv("DEMO_MODE_KEY", "demo-secret")
    assert (await client.get("/demo?key=wrong", follow_redirects=False)).status_code == 404

    response = await client.get("/demo?key=demo-secret", follow_redirects=False)
    assert response.status_code == 303
    assert "viq_demo" in response.cookies

    response = await client.get("/app")
    assert 'data-demo="true"' in response.text

    response = await client.get("/demo/exit", follow_redirects=False)
    assert response.status_code == 303

    response = await client.get("/app")
    assert 'data-demo="false"' in response.text


async def test_diagnostics_support_scoping_and_limit(client):
    token = await register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    node_one = (
        await client.post("/api/node", json={"node_name": "Pi 5"}, headers=headers)
    ).json()["node_id"]
    node_two = (
        await client.post("/api/node", json={"node_name": "Pi Zero"}, headers=headers)
    ).json()["node_id"]

    for uptime in (100, 200):
        await client.post(
            f"/api/node/{node_one}/diagnostic",
            json={"uptime": uptime, "wifi_connected": True},
            headers=headers,
        )
    await client.post(
        f"/api/node/{node_two}/diagnostic",
        json={"uptime": 300, "wifi_connected": False},
        headers=headers,
    )

    response = await client.get(f"/api/diagnostics?node_id={node_one}&limit=1", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["node_id"] == node_one

    response = await client.get("/api/diagnostics?limit=10", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 3

    assert (await client.get("/api/diagnostics?limit=0", headers=headers)).status_code == 422


async def test_node_targets_from_preset_and_crud(client):
    token = await register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.post(
        "/api/node",
        json={"node_name": "Beardie", "targets": {"preset_key": "bearded_dragon"}},
        headers=headers,
    )
    assert response.status_code == 201
    body = response.json()
    node_id = body["node_id"]
    targets = body["targets"]
    assert targets is not None
    assert targets["preset_key"] == "bearded_dragon"
    assert targets["preset_name"] == "Bearded Dragon"
    assert float(targets["temperature_min"]) == 28
    assert float(targets["temperature_max"]) == 38
    assert float(targets["humidity_min"]) == 30
    assert float(targets["humidity_max"]) == 50
    assert float(targets["pressure_min"]) == 990
    assert float(targets["pressure_max"]) == 1030

    listed = (await client.get("/api/nodes", headers=headers)).json()
    listed_node = next(item for item in listed if item["node_id"] == node_id)
    assert listed_node["targets"]["preset_name"] == "Bearded Dragon"

    response = await client.put(
        f"/api/node/{node_id}/targets",
        json={
            "temperature_min": 26,
            "temperature_max": 30,
            "humidity_min": 40,
            "humidity_max": 55,
            "pressure_min": 995,
            "pressure_max": 1025,
        },
        headers=headers,
    )
    assert response.status_code == 200
    updated = response.json()
    assert float(updated["temperature_min"]) == 26
    assert float(updated["temperature_max"]) == 30
    assert float(updated["pressure_max"]) == 1025

    persisted = (await client.get(f"/api/node/{node_id}/targets", headers=headers)).json()
    assert float(persisted["temperature_min"]) == 26

    response = await client.delete(f"/api/node/{node_id}/targets", headers=headers)
    assert response.status_code == 204
    assert (await client.get(f"/api/node/{node_id}/targets", headers=headers)).status_code == 404
    assert (await client.get(f"/api/node/{node_id}", headers=headers)).json()["targets"] is None


async def test_species_presets_endpoint_is_public(client):
    response = await client.get("/api/species-presets")
    assert response.status_code == 200
    presets = response.json()
    assert len(presets) >= 45
    keys = {preset["key"] for preset in presets}
    assert {"crested_gecko", "bearded_dragon", "pacman_frog"} <= keys

    bearded = next(preset for preset in presets if preset["key"] == "bearded_dragon")
    assert bearded["name"] == "Bearded Dragon"
    assert bearded["group"] == "Desert reptiles"
    assert bearded["temperature_min"] == 28
    assert bearded["temperature_max"] == 38
    assert bearded["pressure_min"] == 990
    assert bearded["pressure_max"] == 1030


async def test_user_directory_is_not_public(client):
    # GET /api/users was removed and the single-user read is owner-only
    assert (await client.get("/api/users")).status_code in (404, 405)
    assert (await client.get("/api/user/1")).status_code == 401


async def test_user_read_requires_self(client):
    token = await register_and_login(client)
    other_token = await create_other_user_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    assert (await client.get("/api/user/1", headers=headers)).status_code == 200
    assert (await client.get("/api/user/1", headers=other_headers)).status_code == 403
    assert (await client.get("/api/user/2", headers=headers)).status_code == 403


async def test_alerts_are_scoped_to_the_owner(client):
    token = await register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    node_id = (
        await client.post("/api/node", json={"node_name": "Pi 5"}, headers=headers)
    ).json()["node_id"]
    created = await client.post(
        "/api/alert",
        json={
            "node_id": node_id,
            "measurement_type": "temperature",
            "comparison_operator": ">",
            "threshold_value": 30,
        },
        headers=headers,
    )
    assert created.status_code == 201
    assert len((await client.get("/api/alerts", headers=headers)).json()) == 1

    other_token = await create_other_user_token(client)
    other_headers = {"Authorization": f"Bearer {other_token}"}
    assert (await client.get("/api/alerts", headers=other_headers)).json() == []
