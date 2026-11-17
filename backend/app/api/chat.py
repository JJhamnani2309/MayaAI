"""Maya AI Assistant - Chat endpoint with SSE streaming."""

import asyncio
import json
import logging
import re
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.schemas import ChatRequest
from app.services.conversation.manager import title_from_first_message
from app.services.llm.factory import create_llm_service

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])

_TEMPORAL_SESSION_QUERY = re.compile(
    r"\b(last|previous|earlier|recent)\b.*\b(conversation|chat|session|convo)\b"
    r"|\bwhat did we (talk|discuss)\b",
    re.IGNORECASE,
)


@router.post("/api/chat")
async def chat(request: Request, body: ChatRequest):
    """
    Send a message and receive a streamed LLM response via SSE.

    If conversation_id is None, a new conversation is created.
    The response is streamed as Server-Sent Events with these event types:
      - "token": a text chunk from the LLM
      - "complete": final message with full response and metrics
      - "error": an error occurred during generation
    """
    conversation_mgr = request.app.state.conversation_manager
    memory_service = request.app.state.memory_service

    # Select LLM service based on provider
    # If provider is specified (cloud API), create a new service instance
    # Otherwise, use the default Ollama service
    if body.provider and body.provider != "ollama":
        try:
            llm_service = create_llm_service(
                provider=body.provider,
                api_key=body.api_key,
                model=body.model,
            )
            logger.info("Using cloud provider: %s with model: %s", body.provider, body.model or "default")
        except ValueError as e:
            logger.error("Failed to create LLM service: %s", e)
            raise HTTPException(status_code=400, detail=str(e)) from e
    else:
        # Use default Ollama service
        llm_service = request.app.state.llm_service
        logger.info("Using local Ollama service with model: %s", body.model or "default")

    # Resolve or create conversation
    conversation_id = body.conversation_id
    is_new_conversation = not conversation_id
    if is_new_conversation:
        # Titles are fixed from the first user message so their identity remains
        # stable in the sidebar as the session grows.
        conv = await conversation_mgr.create_conversation(title=title_from_first_message(body.message))
        conversation_id = conv["id"]
        logger.info("Auto-created conversation %s", conversation_id)
    else:
        existing = await conversation_mgr.get_conversation(conversation_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Conversation not found")

    # Save user message
    await conversation_mgr.add_message(conversation_id, "user", body.message)

    # A new session gets a compact, one-time briefing. Every request also gets
    # a small hybrid-retrieved set of relevant past records.
    context_sections: list[str] = []
    if _TEMPORAL_SESSION_QUERY.search(body.message):
        last_session = await memory_service.most_recent_session_context(conversation_id)
        if last_session:
            context_sections.append(last_session)
    if is_new_conversation:
        recent_context = await memory_service.recent_session_context(conversation_id)
        if recent_context:
            context_sections.append(recent_context)
    retrieved_context = await memory_service.retrieve_context(body.message, conversation_id)
    if retrieved_context:
        context_sections.append(retrieved_context)

    logger.info(
        "Persistent context selected — sections=%d, chars=%d, temporal_request=%s",
        len(context_sections),
        sum(len(section) for section in context_sections),
        bool(_TEMPORAL_SESSION_QUERY.search(body.message)),
    )

    # Get current session history plus explicitly selected durable memory.
    context_messages = await conversation_mgr.get_context_messages(
        conversation_id,
        memory_context="\n\n".join(context_sections) or None,
    )

    # Log request details
    logger.info(
        "Chat request — message='%s...', model=%s, think=%s",
        body.message[:50],
        body.model or "default",
        body.think,
    )

    async def event_stream():
        full_response = ""
        final_metrics = None

        try:
            async for chunk in llm_service.generate_stream(
                context_messages,
                model=body.model,
                think=body.think,
            ):
                token = chunk["token"]
                full_response += token

                if chunk["done"]:
                    final_metrics = chunk.get("metrics", {})
                    # Send final token
                    yield f"event: token\ndata: {json.dumps({'token': token})}\n\n"
                    # Save assistant message with metrics
                    await conversation_mgr.add_message(
                        conversation_id,
                        "assistant",
                        full_response,
                        metrics=final_metrics,
                    )
                    # Index without delaying the streamed response. The index
                    # contains a summary, topics, extracted facts, and exact
                    # question/answer exchanges tied to source messages.
                    asyncio.create_task(
                        memory_service.index_conversation(
                            conversation_id,
                            llm_service,
                            body.model,
                        )
                    )

                    # Send complete event
                    complete_data = {
                        "conversation_id": conversation_id,
                        "full_response": full_response,
                        "metrics": final_metrics or {},
                    }
                    yield f"event: complete\ndata: {json.dumps(complete_data)}\n\n"
                else:
                    yield f"event: token\ndata: {json.dumps({'token': token})}\n\n"

            # If stream ended without done flag, handle gracefully
            if not final_metrics and full_response:
                await conversation_mgr.add_message(
                    conversation_id, "assistant", full_response,
                )
                asyncio.create_task(
                    memory_service.index_conversation(conversation_id, llm_service, body.model)
                )
                complete_data = {
                    "conversation_id": conversation_id,
                    "full_response": full_response,
                    "metrics": {},
                }
                yield f"event: complete\ndata: {json.dumps(complete_data)}\n\n"

        except Exception as e:
            logger.error("Chat stream error: %s", e)
            error_data = {"error": str(e)}
            yield f"event: error\ndata: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
