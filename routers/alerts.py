from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

import models
from deps import CurrentUserDep, SessionDep
from schemas import AlertCreate, AlertResponse, AlertUpdate

router = APIRouter()


@router.get("/api/alerts", response_model=list[AlertResponse])
async def get_alerts(current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(
        select(models.Alert).where(models.Alert.user_id == current_user.user_id)
    )
    return result.scalars().all()


@router.get("/api/alert/{alert_id}", response_model=AlertResponse)
async def get_alert(alert_id: int,current_user: CurrentUserDep,db: SessionDep):
    result = await db.execute(select(models.Alert).where(models.Alert.alert_id == alert_id))
    alert = result.scalars().first()
    if not alert:
        raise HTTPException(status_code=404,detail="Alert not found")
    if alert.user_id != current_user.user_id:
        raise HTTPException(status_code=403,detail="Not allowed to view this alert")
    return alert


@router.post(
    "/api/alert",response_model=AlertResponse,status_code=status.HTTP_201_CREATED)
async def create_alert(alert: AlertCreate,current_user: CurrentUserDep,db: SessionDep):
    result = await db.execute(select(models.Node).where(models.Node.node_id == alert.node_id))
    if not result.scalars().first():
        raise HTTPException(status_code=404,detail="Node not found")
    new_alert = models.Alert(
        user_id=current_user.user_id,
        node_id=alert.node_id,
        measurement_type=alert.measurement_type,
        comparison_operator=alert.comparison_operator,
        threshold_value=alert.threshold_value,
        enabled=alert.enabled
    )
    db.add(new_alert)
    await db.commit()
    await db.refresh(new_alert)
    return new_alert


@router.patch("/api/alert/{alert_id}", response_model=AlertResponse)
async def update_alert(alert_id: int,alert: AlertUpdate,current_user: CurrentUserDep,db: SessionDep):
    result = await db.execute(select(models.Alert).where(models.Alert.alert_id == alert_id))
    existing_alert = result.scalars().first()
    if not existing_alert:
        raise HTTPException(status_code=404,detail="Alert not found")
    if existing_alert.user_id != current_user.user_id:
        raise HTTPException(status_code=403,detail="Not allowed to modify this alert")
    update_data = alert.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(existing_alert, field, value)
    await db.commit()
    await db.refresh(existing_alert)
    return existing_alert


@router.delete("/api/alert/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(alert_id: int, current_user: CurrentUserDep, db: SessionDep):
    result = await db.execute(select(models.Alert).where(models.Alert.alert_id == alert_id))
    alert = result.scalars().first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    if alert.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not allowed to modify this alert")
    await db.delete(alert)
    await db.commit()
