"""Service catalogue endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.cache import Cache
from app.core.clock import Clock, get_clock
from app.core.config import Settings
from app.core.dependencies import get_app_settings, get_cache
from app.core.pagination import Page, PageParams, page_params
from app.core.schemas import ERROR_RESPONSES
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.services import service
from app.modules.services.schemas import (
    AvailabilityOut,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
)
from app.modules.users.models import User, UserRole

router = APIRouter(prefix="/services", tags=["Services"], responses=ERROR_RESPONSES)


def _cache_header(response: Response, cache_status: str) -> None:
    response.headers["X-Cache"] = cache_status


@router.get(
    "",
    response_model=Page[ServiceOut],
    summary="Browse services",
    description=(
        "Active services for customers. Admins may include inactive services and "
        "filter by is_active. Results are cached for 60 seconds per role scope."
    ),
)
def list_services(
    response: Response,
    q: str | None = Query(default=None, max_length=200, description="Name/description search"),
    category: str | None = Query(default=None, max_length=80),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    is_active: bool | None = Query(default=None, description="Admin-only filter"),
    sort_by: Literal["name", "price", "duration_minutes", "created_at"] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
    page: PageParams = Depends(page_params),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    cache: Cache = Depends(get_cache),
) -> Page[ServiceOut]:
    result, cache_status = service.list_services(
        db,
        user,
        q=q,
        category=category,
        min_price=min_price,
        max_price=max_price,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        cache=cache,
    )
    _cache_header(response, cache_status)
    return result


@router.get(
    "/categories",
    response_model=list[str],
    summary="List service categories",
)
def list_categories(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    cache: Cache = Depends(get_cache),
) -> list[str]:
    result, cache_status = service.list_categories(db, user, cache)
    _cache_header(response, cache_status)
    return result


@router.get(
    "/{service_id}",
    response_model=ServiceOut,
    summary="Get service details",
    description="Customers receive 404 for inactive services.",
)
def get_service(
    service_id: uuid.UUID,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    cache: Cache = Depends(get_cache),
) -> ServiceOut:
    result, cache_status = service.get_service(db, user, service_id, cache)
    _cache_header(response, cache_status)
    return result


@router.get(
    "/{service_id}/availability",
    response_model=AvailabilityOut,
    summary="Get slot availability for a date",
    description=(
        "Slots are generated on the service grid in the business timezone. "
        "Unavailable slots carry a reason: PAST, LEAD_TIME, FULL or CLOSED_DAY. "
        "Never cached."
    ),
)
def get_availability(
    service_id: uuid.UUID,
    day: date = Query(alias="date"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> AvailabilityOut:
    return service.availability(db, service_id, day, clock, settings)


@router.post(
    "",
    response_model=ServiceOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a service (admin)",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
def create_service(
    payload: ServiceCreate,
    response: Response,
    db: Session = Depends(get_db),
    cache: Cache = Depends(get_cache),
) -> ServiceOut:
    created = service.create_service(db, payload, cache)
    response.headers["Location"] = f"/api/v1/services/{created.id}"
    return created


@router.patch(
    "/{service_id}",
    response_model=ServiceOut,
    summary="Update a service (admin)",
    description="Name and price changes never rewrite existing booking snapshots.",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
def update_service(
    service_id: uuid.UUID,
    payload: ServiceUpdate,
    db: Session = Depends(get_db),
    cache: Cache = Depends(get_cache),
) -> ServiceOut:
    return service.update_service(db, service_id, payload, cache)


@router.delete(
    "/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a service (admin)",
    description="Only services that have never been booked can be deleted. Else 409.",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
def delete_service(
    service_id: uuid.UUID,
    db: Session = Depends(get_db),
    cache: Cache = Depends(get_cache),
) -> Response:
    service.delete_service(db, service_id, cache)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
