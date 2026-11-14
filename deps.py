from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

import models
from auth import get_current_user
from database import get_db

SessionDep = Annotated[AsyncSession, Depends(get_db)]
CurrentUserDep = Annotated[models.User, Depends(get_current_user)]
