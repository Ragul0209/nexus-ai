import uuid
from typing import Annotated, Self

from pydantic import BaseModel, StringConstraints

from app.schemas.chat import CitationResponse
from app.services.debug_service import Diagnosis


class DebugRequest(BaseModel):
    workspace_id: uuid.UUID
    # A traceback, an error message, code, or a description in your own words.
    problem: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)
    ]


class LocationResponse(BaseModel):
    file_name: str
    line: int
    code: str
    function: str | None
    symbol: str | None  # function, class or method; as in search results


class PossibleCauseResponse(BaseModel):
    cause: str
    supported: bool  # False: a guess, without a quote from your files
    citations: list[CitationResponse]


class DebugResponse(BaseModel):
    # Facts, read from the error and checked against the uploaded files.
    error_type: str | None
    error_message: str | None
    locations: list[LocationResponse]  # the first one is closest to the error
    # Ideas of the language model. None of them is proven.
    diagnosed: bool  # False: the workspace has nothing about this error
    explanation: str
    possible_causes: list[PossibleCauseResponse]  # supported ones first
    steps: list[str]
    missing_information: list[str]

    @classmethod
    def from_diagnosis(cls, diagnosis: Diagnosis) -> Self:
        return cls(
            error_type=diagnosis.error.error_type,
            error_message=diagnosis.error.message,
            locations=[
                LocationResponse(
                    file_name=item.source.file_name,
                    line=item.line,
                    code=item.code,
                    function=item.function,
                    symbol=item.source.chunk.symbol,
                )
                for item in diagnosis.locations
            ],
            diagnosed=diagnosis.diagnosed,
            explanation=diagnosis.explanation,
            possible_causes=[
                PossibleCauseResponse(
                    cause=item.cause,
                    supported=bool(item.citations),
                    citations=[
                        CitationResponse.from_citation(number, citation)
                        for number, citation in enumerate(item.citations, start=1)
                    ],
                )
                for item in diagnosis.possible_causes
            ],
            steps=list(diagnosis.steps),
            missing_information=list(diagnosis.missing_information),
        )
