import os

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

import models
from deps import CurrentUserDep, SessionDep
from schemas import (
    NodeCreate,
    NodeMqttCredentials,
    NodeResponse,
    NodeTargetsInput,
    NodeTargetsResponse,
    NodeUpdate,
)
from species_presets import PRESETS_BY_KEY

router = APIRouter()

TARGET_RANGE_FIELDS = (
    "temperature_min", "temperature_max",
    "humidity_min", "humidity_max",
    "pressure_min", "pressure_max",
)


def _resolve_target_values(payload: NodeTargetsInput, existing: models.NodeTarget | None = None) -> dict:
    preset = PRESETS_BY_KEY.get(payload.preset_key) if payload.preset_key else None
    values: dict = {}
    for field in TARGET_RANGE_FIELDS:
        value = getattr(payload, field)
        if value is None:
            if preset is not None:
                value = preset[field]
            elif existing is not None:
                value = getattr(existing, field)
        values[field] = value
    values["preset_key"] = payload.preset_key
    return values


@router.get("/api/nodes", response_model=list[NodeResponse])
async def get_nodes(current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.user_id == current_user.user_id)
        .options(selectinload(models.Node.targets))
    )
    return result.scalars().all()


@router.post("/api/node", response_model=NodeResponse, status_code=status.HTTP_201_CREATED)
async def create_node(node: NodeCreate, current_user: CurrentUserDep, db: SessionDep):
    new_node = models.Node(
        user_id=current_user.user_id,
        node_name=node.node_name,
        latitude=node.latitude,
        longitude=node.longitude,
        location_name=node.location_name,
    )
    db.add(new_node)
    await db.flush()
    if node.targets is not None:
        db.add(models.NodeTarget(
            node_id=new_node.node_id,
            **_resolve_target_values(node.targets),
        ))
    await db.commit()
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == new_node.node_id)
        .options(selectinload(models.Node.targets))
    )
    return result.scalars().first()


@router.get("/api/node/{node_id}", response_model=NodeResponse)
async def get_node(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == node_id)
        .options(selectinload(models.Node.targets))
    )
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to view this node")
    return node


@router.patch("/api/node/{node_id}", response_model=NodeResponse)
async def update_node(node_id: int,node: NodeUpdate,current_user: CurrentUserDep,db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == node_id)
        .options(selectinload(models.Node.targets))
    )
    existing_node = result.scalars().first()
    if not existing_node:
        raise HTTPException(status_code=404,detail="Node not found")
    if existing_node.user_id != current_user.user_id:
        raise HTTPException(status_code=403,detail="Not allowed to modify this node")
    update_data = node.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(existing_node, field, value)
    await db.commit()
    await db.refresh(existing_node)
    return existing_node


@router.delete("/api/node/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == node_id)
        .options(selectinload(models.Node.targets))
    )
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not allowed to modify this node")
    if node.targets is not None:
        await db.delete(node.targets)
        await db.flush()
    await db.delete(node)
    await db.commit()


@router.get("/api/node/{node_id}/targets", response_model=NodeTargetsResponse)
async def get_node_targets(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == node_id)
        .options(selectinload(models.Node.targets))
    )
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to view this node")
    if node.targets is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node targets not found")
    return node.targets


@router.get("/api/node/{node_id}/mqtt", response_model=NodeMqttCredentials)
async def get_node_mqtt_credentials(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    """Return the broker credentials for a node.

    Enclosures share one publish-only broker account; the API hands it back
    over an authenticated request so node setup needs no manual step on the
    server. The JWT inside each published payload is still checked against the
    node owner, so a device cannot inject data for another enclosure.
    """
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to view this node")

    username = os.getenv("MQTT_DEVICE_USERNAME")
    password = os.getenv("MQTT_DEVICE_PASSWORD")
    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Broker credentials are not configured on the server",
        )
    return NodeMqttCredentials(username=username, password=password)


@router.put("/api/node/{node_id}/targets", response_model=NodeTargetsResponse)
async def set_node_targets(node_id: int, targets: NodeTargetsInput, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == node_id)
        .options(selectinload(models.Node.targets))
    )
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to modify this node")
    values = _resolve_target_values(targets, existing=node.targets)
    if node.targets is None:
        node.targets = models.NodeTarget(node_id=node_id, **values)
    else:
        for field, value in values.items():
            setattr(node.targets, field, value)
    await db.commit()
    await db.refresh(node.targets)
    return node.targets


@router.delete("/api/node/{node_id}/targets", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node_targets(node_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Node)
        .where(models.Node.node_id == node_id)
        .options(selectinload(models.Node.targets))
    )
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to modify this node")
    if node.targets is not None:
        await db.delete(node.targets)
        await db.commit()
