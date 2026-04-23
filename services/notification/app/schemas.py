from pydantic import BaseModel
from typing import Any


class NotificationOut(BaseModel):
    id: str
    user_id: str
    event_type: str
    data: dict[str, Any]
    is_read: bool
    created_at: str
