from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

import models
from auth import create_access_token, hash_password, require_self, verify_password
from deps import CurrentUserDep, SessionDep
from schemas import TokenResponse, UserCreate, UserLogin, UserResponse, UserUpdate

router = APIRouter()


@router.post("/api/user", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(user: UserCreate, db: SessionDep):
    result = await db.execute(select(models.User).where(models.User.username == user.username))
    if result.scalars().first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists")
    result = await db.execute(select(models.User).where(models.User.email == user.email))
    if result.scalars().first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists")
    new_user = models.User(username=user.username, email=user.email, password_hash=hash_password(user.password))
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user


@router.get("/api/users", response_model=list[UserResponse])
async def get_users(db: SessionDep):
    result = await db.execute(select(models.User))
    return result.scalars().all()


@router.get("/api/user/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, db: SessionDep):
    result = await db.execute(select(models.User).where(models.User.user_id == user_id))
    user = result.scalars().first()
    if user:
        return user
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


@router.patch("/api/user/{user_id}", response_model=UserResponse)
async def update_user(user_id: int,user: UserUpdate,current_user: Annotated[models.User, Depends(require_self)],db: SessionDep):
    result = await db.execute(select(models.User).where(models.User.user_id == user_id))
    existing_user = result.scalars().first()
    if not existing_user:
        raise HTTPException(status_code=404,detail="User not found")
    if user.username is not None and user.username != existing_user.username:
        result = await db.execute(
            select(models.User).where(models.User.username == user.username)
        )
        if result.scalars().first():
            raise HTTPException(status_code=400, detail="Username already exists")
    if user.email is not None and user.email != existing_user.email:
        result = await db.execute(
            select(models.User).where(models.User.email == user.email)
        )
        if result.scalars().first():
            raise HTTPException(status_code=400, detail="Email already exists")
    update_data = user.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(existing_user, field, value)
    await db.commit()
    await db.refresh(existing_user)
    return existing_user


@router.delete("/api/user/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, current_user: Annotated[models.User, Depends(require_self)], db: SessionDep):
    result = await db.execute(select(models.User).where(models.User.user_id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.delete(user)
    await db.commit()


@router.post("/api/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin, db: SessionDep):
    result = await db.execute(select(models.User).where(models.User.email == credentials.email))
    user = result.scalars().first()
    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return TokenResponse(access_token=create_access_token(user.user_id))


@router.get("/api/auth/me", response_model=UserResponse)
async def get_me(current_user: CurrentUserDep):
    return current_user
