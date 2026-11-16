from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

import models
from deps import CurrentUserDep, SessionDep
from schemas import (
    DiagnosticCreate,
    DiagnosticResponse,
    DiagnosticUpdate,
    NodeDiagnosticCreate,
)

router = APIRouter()


@router.get("/api/diagnostics", response_model=list[DiagnosticResponse])
async def get_diagnostics(
    db: SessionDep,
    node_id: int | None = None,
    user_id: int | None = None,
    limit: int | None = Query(default=None, ge=1, le=5000),
):
    query = select(models.NodeDiagnostic)
    if node_id is not None:
        query = query.where(models.NodeDiagnostic.node_id == node_id)
    if user_id is not None:
        query = query.join(
            models.Node, models.NodeDiagnostic.node_id == models.Node.node_id
        ).where(models.Node.user_id == user_id)
    query = query.order_by(
        models.NodeDiagnostic.recorded_at.desc(),
        models.NodeDiagnostic.diagnostic_id.desc(),
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/api/diagnostics", response_model=DiagnosticResponse, status_code=status.HTTP_201_CREATED)
async def create_diagnostic(diagnostic: DiagnosticCreate, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == diagnostic.node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    new_diagnostic = models.NodeDiagnostic(
        node_id=diagnostic.node_id,
        uptime=diagnostic.uptime,
        wifi_connected=diagnostic.wifi_connected,
        dht22_status=diagnostic.dht22_status,
        pressure_sensor_status=diagnostic.pressure_sensor_status,
        pir_status=diagnostic.pir_status,
        gps_status=diagnostic.gps_status,
    )
    db.add(new_diagnostic)
    await db.commit()
    await db.refresh(new_diagnostic)
    return new_diagnostic


@router.get("/api/diagnostics/{diagnostic_id}", response_model=DiagnosticResponse)
async def get_diagnostic(diagnostic_id: int, db: SessionDep):
    result = await db.execute(select(models.NodeDiagnostic).where(models.NodeDiagnostic.diagnostic_id == diagnostic_id))
    diagnostic = result.scalars().first()
    if diagnostic:
        return diagnostic
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Diagnostic not found")


@router.patch("/api/diagnostics/{diagnostic_id}", response_model=DiagnosticResponse)
async def update_diagnostic(diagnostic_id: int,diagnostic: DiagnosticUpdate,db: SessionDep):
    result = await db.execute(select(models.NodeDiagnostic).where(models.NodeDiagnostic.diagnostic_id == diagnostic_id))
    existing_diagnostic = result.scalars().first()
    if not existing_diagnostic:raise HTTPException(status_code=404,detail="Diagnostic not found")
    update_data = diagnostic.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(existing_diagnostic, field, value)
    await db.commit()
    await db.refresh(existing_diagnostic)
    return existing_diagnostic


@router.delete("/api/diagnostics/{diagnostic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_diagnostic(diagnostic_id: int, db: SessionDep):
    result = await db.execute(select(models.NodeDiagnostic).where(models.NodeDiagnostic.diagnostic_id == diagnostic_id))
    diagnostic = result.scalars().first()
    if not diagnostic:
        raise HTTPException(status_code=404, detail="Diagnostic not found")
    await db.delete(diagnostic)
    await db.commit()


@router.post("/api/node/{node_id}/diagnostic", response_model=DiagnosticResponse, status_code=status.HTTP_201_CREATED)
async def ingest_node_diagnostic(node_id: int, diagnostic: NodeDiagnosticCreate, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == node_id))
    node = result.scalars().first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")
    if node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to report diagnostics for this node")
    node.last_seen = datetime.now(timezone.utc)
    node.status = "active"
    new_diagnostic = models.NodeDiagnostic(
        node_id=node_id,
        uptime=diagnostic.uptime,
        wifi_connected=diagnostic.wifi_connected,
        dht22_status=diagnostic.dht22_status,
        pressure_sensor_status=diagnostic.pressure_sensor_status,
        pir_status=diagnostic.pir_status,
        gps_status=diagnostic.gps_status,
    )
    db.add(new_diagnostic)
    await db.commit()
    await db.refresh(new_diagnostic)
    return new_diagnostic
