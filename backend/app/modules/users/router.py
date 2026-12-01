"""Admin user listing."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.pagination import Page, PageParams, page_params
from app.core.schemas import ERROR_RESPONSES
from app.db.session import get_db
from app.modules.auth.dependencies import require_roles
from app.modules.users import service
from app.modules.users.models import UserRole
from app.modules.users.schemas import UserOut

router = APIRouter(prefix="/users", tags=["Users"], responses=ERROR_RESPONSES)


@router.get(
    "",
    response_model=Page[UserOut],
    summary="List users (admin)",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
def list_users(
    q: str | None = Query(default=None, max_length=200),
    role: UserRole | None = None,
    is_active: bool | None = None,
    sort_by: Literal["email", "full_name", "role", "created_at", "last_login_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    page: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
) -> Page[UserOut]:
    return service.list_users(
        db,
        q=q,
        role=role.value if role else None,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
    )
