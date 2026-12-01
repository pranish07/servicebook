"""Import every model so Alembic and tests see complete metadata."""

from app.modules.bookings.models import Booking, BookingStatusHistory
from app.modules.notifications.models import Notification
from app.modules.services.models import Service
from app.modules.users.models import RefreshToken, User

__all__ = [
    "Booking",
    "BookingStatusHistory",
    "Notification",
    "RefreshToken",
    "Service",
    "User",
]
