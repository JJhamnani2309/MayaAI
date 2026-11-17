"""Endpoints for inspecting and removing Maya's persistent memories."""

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.schemas.schemas import MemoryItemOut

router = APIRouter(prefix="/api/memories", tags=["memory"])


@router.get("", response_model=list[MemoryItemOut])
async def list_memories(request: Request) -> list[MemoryItemOut]:
    """List stored memories with their source conversation."""
    memories = await request.app.state.memory_service.list_memories()
    return [MemoryItemOut(**memory) for memory in memories]


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(memory_id: str, request: Request) -> Response:
    """Remove one memory without deleting its source conversation."""
    deleted = await request.app.state.memory_service.delete_memory(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def clear_memories(request: Request) -> Response:
    """Remove displayed extracted memories while retaining session search metadata."""
    await request.app.state.memory_service.clear_memories()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
