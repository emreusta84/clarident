from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer


def _to_iso_seconds(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# Second precision keeps the payload parseable by Foundation's stock ISO8601 decoder.
UtcDateTime = Annotated[datetime, PlainSerializer(_to_iso_seconds, return_type=str)]


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
