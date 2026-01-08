from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any, AsyncGenerator
import time
import uuid
import json
import logging

from config import HOST, PORT, AVAILABLE_MODELS, DEFAULT_MODEL
from converter import messages_to_prompt, cursor_response_to_openai
from agent import call_cursor_agent, check_cursor_agent_available, fetch_available_models

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Cursor Agent Gateway", version="1.0.0")


async def generate_stream(
    model: str,
    prompt: str,
    request_id: str
) -> AsyncGenerator[str, None]:
    """Generate SSE stream for OpenAI-compatible streaming response."""
    
    # Call cursor agent (non-streaming, we'll chunk the response)
    cursor_result = await call_cursor_agent(model, prompt)
    
    if cursor_result.get("is_error"):
        error_chunk = {
            "id": f"chatcmpl-{request_id}",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [{
                "index": 0,
                "delta": {"content": f"Error: {cursor_result.get('result', 'Unknown error')}"},
                "finish_reason": None
            }]
        }
        yield f"data: {json.dumps(error_chunk)}\n\n"
        
        done_chunk = {
            "id": f"chatcmpl-{request_id}",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]
        }
        yield f"data: {json.dumps(done_chunk)}\n\n"
        yield "data: [DONE]\n\n"
        return
    
    # Get the full response content
    content = cursor_result.get("result", "")
    
    # Send role delta first
    role_chunk = {
        "id": f"chatcmpl-{request_id}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "delta": {"role": "assistant"},
            "finish_reason": None
        }]
    }
    yield f"data: {json.dumps(role_chunk)}\n\n"
    
    # Stream content in reasonable chunks (word-by-word for more natural streaming)
    if content:
        # Split into words while preserving whitespace
        import re
        tokens = re.findall(r'\S+\s*', content)
        
        for token in tokens:
            chunk = {
                "id": f"chatcmpl-{request_id}",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [{
                    "index": 0,
                    "delta": {"content": token},
                    "finish_reason": None
                }]
            }
            yield f"data: {json.dumps(chunk)}\n\n"
    
    # Send finish chunk
    done_chunk = {
        "id": f"chatcmpl-{request_id}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]
    }
    yield f"data: {json.dumps(done_chunk)}\n\n"
    yield "data: [DONE]\n\n"


class Message(BaseModel):
    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    model: str = DEFAULT_MODEL
    messages: List[Message]
    stream: Optional[bool] = False
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None


@app.get("/health")
async def health():
    is_available = await check_cursor_agent_available()
    return {
        "status": "healthy" if is_available else "degraded",
        "cursor_agent": "available" if is_available else "unavailable",
        "timestamp": time.time()
    }


@app.get("/v1/models")
async def list_models():
    models = await fetch_available_models()
    if not models:
        models = AVAILABLE_MODELS
    return {
        "object": "list",
        "data": [
            {
                "id": model,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "cursor"
            }
            for model in models
        ]
    }


@app.post("/v1/chat/completions")
async def chat_completions(request: ChatCompletionRequest):
    model = request.model
    
    available = await fetch_available_models()
    if not available:
        available = AVAILABLE_MODELS
    
    if model not in available:
        raise HTTPException(
            status_code=400,
            detail=f"Model '{model}' not available. Available models: {', '.join(available)}"
        )
    
    messages_dict = [{"role": m.role, "content": m.content} for m in request.messages]
    prompt = messages_to_prompt(messages_dict)
    
    if not prompt:
        raise HTTPException(status_code=400, detail="Empty prompt")
    
    request_id = str(uuid.uuid4())
    logger.info(f"[{request_id}] Processing request: model={model}, messages={len(request.messages)}, stream={request.stream}")
    
    # Handle streaming requests
    if request.stream:
        return StreamingResponse(
            generate_stream(model, prompt, request_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    
    cursor_result = await call_cursor_agent(model, prompt)
    
    if cursor_result.get("is_error"):
        logger.error(f"[{request_id}] Cursor agent error: {cursor_result.get('result')}")
        raise HTTPException(status_code=500, detail=cursor_result.get("result", "Unknown error"))
    
    response = cursor_response_to_openai(cursor_result, model, request_id)
    logger.info(f"[{request_id}] Request completed successfully")
    
    return JSONResponse(content=response)


if __name__ == "__main__":
    import uvicorn
    logger.info(f"Starting Cursor Agent Gateway on {HOST}:{PORT}")
    uvicorn.run(app, host=HOST, port=PORT)
