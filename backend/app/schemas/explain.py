import uuid
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.code_intelligence.outline import SymbolKind
from app.services.explain_service import Explanation


class SymbolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str  # "function", "Class" or "Class.method"
    kind: SymbolKind
    signature: str
    docstring: str | None
    start_line: int
    end_line: int


class ExplainRequest(BaseModel):
    document_id: uuid.UUID
    symbol: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]


class UsedCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    file_name: str
    name: str
    start_line: int
    end_line: int


class StepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    explanation: str
    start_line: int | None  # None: the model did not quote a real line
    end_line: int | None


class ExplainResponse(BaseModel):
    # Facts, read from the file.
    file_name: str
    symbol: SymbolResponse
    start_line: int
    end_line: int
    code: str
    used: list[UsedCodeResponse]  # other uploaded code that the model read
    is_complete: bool  # False: too long, so the end is not explained
    # Written by the language model. It can be wrong.
    summary: str
    steps: list[StepResponse]
    result: str

    @classmethod
    def from_explanation(cls, item: Explanation) -> Self:
        return cls(
            file_name=item.code.file_name,
            symbol=SymbolResponse.model_validate(item.symbol),
            start_line=item.code.start_line,
            end_line=item.code.end_line,
            code=item.code.text,
            used=[UsedCodeResponse.model_validate(part) for part in item.used],
            is_complete=item.is_complete,
            summary=item.summary,
            steps=[StepResponse.model_validate(step) for step in item.steps],
            result=item.result,
        )
