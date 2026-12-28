import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

WorkspaceName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[^\x00-\x1f]+$",  # no control characters
    ),
]
# Line breaks are fine here; PostgreSQL only refuses the null character.
Description = Annotated[
    str, StringConstraints(max_length=2000, pattern=r"^[^\x00]*$")
]


class WorkspaceCreate(BaseModel):
    """There is no owner_id here: the owner always comes from the token."""

    name: WorkspaceName
    description: Description | None = None


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime
