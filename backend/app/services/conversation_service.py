"""Saved conversations. Callers must check workspace ownership first."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Conversation, Message, MessageRole
from app.schemas.chat import CitationResponse
from app.services import chat_service
from app.services.chat_service import ChatAnswer, Turn

# What the model gets to understand a follow-up question. It reads slowly, and
# "it" nearly always means something recent.
HISTORY_TURNS = 3
HISTORY_ANSWER_CHARACTERS = 600
TITLE_CHARACTERS = 80


class ConversationDeletedError(Exception):
    pass


def ask(
    db: Session,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID | None,
    question: str,
) -> tuple[uuid.UUID, ChatAnswer]:
    """Answer a question and save both. None starts a new conversation.

    Nothing is saved if there is an error, so every question has an answer.
    """
    history = [] if conversation_id is None else _load_history(db, conversation_id)
    answer = chat_service.answer_question(db, workspace_id, question, history)

    if conversation_id is None:
        conversation = Conversation(
            workspace_id=workspace_id, user_id=user_id, title=_make_title(question)
        )
        db.add(conversation)
        try:
            db.flush()
        except IntegrityError as error:  # the workspace is gone
            db.rollback()
            raise ConversationDeletedError from error
    else:
        # The lock makes two answers at the same time wait for each other.
        conversation = db.scalar(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .with_for_update()
        )
        if conversation is None:
            raise ConversationDeletedError
        conversation.updated_at = func.now()
    _save_turn(db, conversation.id, question, answer)
    conversation_id = conversation.id
    db.commit()
    return conversation_id, answer


def _load_history(db: Session, conversation_id: uuid.UUID) -> list[Turn]:
    """The last few turns, the oldest first."""
    messages = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.position.desc())
        .limit(2 * HISTORY_TURNS)
    ).all()[::-1]
    return [
        # The rewritten question is better, because it does not say "it".
        Turn(
            answer.standalone_question or question.content,
            answer.content[:HISTORY_ANSWER_CHARACTERS],
        )
        for question, answer in zip(messages[::2], messages[1::2], strict=True)
    ]


def _save_turn(
    db: Session, conversation_id: uuid.UUID, question: str, answer: ChatAnswer
) -> None:
    position = db.scalar(
        select(func.count()).where(Message.conversation_id == conversation_id)
    )
    db.add_all(
        [
            Message(
                conversation_id=conversation_id,
                position=position,
                role=MessageRole.USER,
                content=question,
            ),
            Message(
                conversation_id=conversation_id,
                position=position + 1,
                role=MessageRole.ASSISTANT,
                content=answer.answer,
                answered=answer.answered,
                standalone_question=answer.standalone_question,
                citations=[
                    CitationResponse.from_citation(number, citation).model_dump(
                        mode="json"
                    )
                    for number, citation in enumerate(answer.citations, start=1)
                ],
            ),
        ]
    )


def _make_title(question: str) -> str:
    title = " ".join(question.split())
    if len(title) <= TITLE_CHARACTERS:
        return title
    return title[: TITLE_CHARACTERS - 1].rstrip() + "…"


def list_conversations(
    db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID, limit: int, offset: int
) -> Sequence[Conversation]:
    """The most recently used first."""
    return db.scalars(
        select(Conversation)
        .where(
            Conversation.workspace_id == workspace_id, Conversation.user_id == user_id
        )
        .order_by(Conversation.updated_at.desc(), Conversation.id)
        .limit(limit)
        .offset(offset)
    ).all()


def get_owned_conversation(
    db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation | None:
    """None if it does not exist or belongs to someone else."""
    return db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id
        )
    )


def rename_conversation(db: Session, conversation: Conversation, title: str) -> None:
    conversation.title = title
    db.commit()


def delete_conversation(db: Session, conversation: Conversation) -> None:
    db.delete(conversation)  # PostgreSQL deletes its messages too (CASCADE)
    db.commit()
