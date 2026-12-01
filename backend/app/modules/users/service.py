"""User administration (admin-only read model)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.pagination import Page, PageParams, build_page
from app.modules.users import repository
from app.modules.users.models import User
from app.modules.users.schemas import UserOut

_SORT_COLUMNS = {
    "email": User.email,
    "full_name": User.full_name,
    "role": User.role,
    "created_at": User.created_at,
    "last_login_at": User.last_login_at,
}


def list_users(
    db: Session,
    *,
    q: str | None,
    role: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
    page: PageParams,
) -> Page[UserOut]:
    column = _SORT_COLUMNS[sort_by]
    rows, total = repository.list_users(
        db,
        q=q,
        role=role,
        is_active=is_active,
        sort_column=column,
        descending=sort_order == "desc",
        offset=page.offset,
        limit=page.page_size,
    )
    return build_page([UserOut.model_validate(row) for row in rows], total, page)
