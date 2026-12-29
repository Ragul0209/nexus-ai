import uuid

from pydantic import BaseModel, ConfigDict


class ChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    chunk_index: int
    chunk_type: str
    page_number: int | None
    start_line: int | None
    end_line: int | None
    token_count: int
    content: str
