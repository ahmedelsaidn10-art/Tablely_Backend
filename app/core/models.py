from datetime import datetime, timezone
from uuid import uuid4


def new_id():
    """Return a UUID string suitable for API resource identifiers."""
    return str(uuid4())


def utc_now():
    """Return a naive UTC datetime for MySQL DATETIME columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
