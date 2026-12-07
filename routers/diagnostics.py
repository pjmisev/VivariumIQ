from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

import models
from deps import CurrentUserDep, SessionDep
from schemas import DiagnosticResponse, NodeDiagnosticCreate

router = APIRouter()


@router.get("/api/diagnostics", response_model=list[DiagnosticResponse])
async def get_diagnostics(
    current_user: CurrentUserDep,
    db: SessionDep,
    node_id: int | None = None,
    limit: int | None = Query(default=None, ge=1, le=5000),
):
    query = (
        select(models.NodeDiagnostic)
        .join(models.Node, models.NodeDiagnostic.node_id == models.Node.node_id)
        .where(models.Node.user_id == current_user.user_id)
    )
    if node_id is not None:
        query = query.where(models.NodeDiagnostic.node_id == node_id)
    query = query.order_by(
        models.NodeDiagnostic.recorded_at.desc(),
        models.NodeDiagnostic.diagnostic_id.desc(),
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/api/diagnostics/{diagnostic_id}", response_model=DiagnosticResponse)
async def get_diagnostic(diagnostic_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.NodeDiagnostic).where(models.NodeDiagnostic.diagnostic_id == diagnostic_id)
    )
    diagnostic = result.scalars().first()
    if not diagnostic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diagnostic not found")
    node = await db.get(models.Node, diagnostic.node_id)
    if not node or node.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to view this diagnostic")
    return diagnostic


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
