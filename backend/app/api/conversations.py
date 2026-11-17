"""Maya AI Assistant - Conversation CRUD endpoints."""

import logging
from fastapi import APIRouter, Request, HTTPException

from app.schemas.schemas import (
    ConversationCreate,
    ConversationSummary,
    ConversationDetail,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["conversations"])


@router.post("/api/conversations", response_model=ConversationSummary, status_code=201)
async def create_conversation(request: Request, body: ConversationCreate | None = None):
    """Create a new conversation."""
    title = body.title if body else "New Conversation"
    conv_mgr = request.app.state.conversation_manager
    conv = await conv_mgr.create_conversation(title=title)
    return ConversationSummary(**conv, message_count=0)


@router.get("/api/conversations", response_model=list[ConversationSummary])
async def list_conversations(request: Request):
    """List all conversations, most recent first."""
    conv_mgr = request.app.state.conversation_manager
    conversations = await conv_mgr.list_conversations()
    return [ConversationSummary(**c) for c in conversations]


@router.get("/api/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(request: Request, conversation_id: str):
    """Get a conversation with its full message history."""
    conv_mgr = request.app.state.conversation_manager
    conv = await conv_mgr.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationDetail(**conv)


@router.delete("/api/conversations/{conversation_id}", status_code=204)
async def delete_conversation(request: Request, conversation_id: str):
    """Delete a conversation and all its messages."""
    conv_mgr = request.app.state.conversation_manager
    deleted = await conv_mgr.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
