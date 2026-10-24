import asyncio
import os
import re
import time

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from google import genai
from google.genai.errors import APIError
from pydantic import BaseModel

load_dotenv()

KEY_NAME = re.compile(r"^GOOGLE_API_KEY_(\d+)$")
UPSTREAM_TIMEOUT = httpx.Timeout(connect=10.0, read=25.0, write=15.0, pool=10.0)
GOOGLE_CHAT_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


def load_api_keys() -> list[tuple[int, str]]:
    numbered: list[tuple[int, str]] = []
    for name, value in os.environ.items():
        match = KEY_NAME.match(name)
        if match and value.strip():
            numbered.append((int(match.group(1)), value.strip()))
    numbered.sort()
    return numbered


API_KEYS = load_api_keys()
_next_key = 0
_rotate_lock = asyncio.Lock()

app = FastAPI()
DEFAULT_MODEL = "gemini-3.8-flash"
RETIRED_MODELS = {
    "gemini-1.5-flash",
    "gemini-1.5-pro",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-pro",
}


class GenerateRequest(BaseModel):
    model: str
    prompt: str


async def next_key_index() -> int:
    """Advance the global round-robin counter ONCE per incoming request.

    Returns the index of the key this request should START with.
    Fallback retries within the same request use (start + i) % len(API_KEYS)
    so the global counter is never touched again mid-request, and every new
    call always receives the next key in sequence regardless of failures.
    """
    global _next_key
    if not API_KEYS:
        raise HTTPException(
            status_code=500,
            detail="No GOOGLE_API_KEY_1, GOOGLE_API_KEY_2, ... entries found in .env",
        )
    async with _rotate_lock:
        index = _next_key % len(API_KEYS)
        _next_key += 1
        return index


def limit_error(status: int, body: str) -> bool:
    """True when another key might succeed."""
    if status in {400, 401, 403, 404, 408, 429, 500, 502, 503, 504}:
        return True
    text = body.lower()
    markers = ("quota", "rate limit", "rate_limit", "resource_exhausted", "too many requests", "exceeded", "valid api key", "not found")
    return status >= 400 and any(marker in text for marker in markers)

@app.post("/api/generate")
async def generate(req: GenerateRequest):
    model = req.model.strip()
    if not model or model.lower() in RETIRED_MODELS:
        model = DEFAULT_MODEL
    last_error = "Gemini returned no response"
    start = await next_key_index()
    for i in range(len(API_KEYS)):
        number, api_key = API_KEYS[(start + i) % len(API_KEYS)]
        print(f"Using GOOGLE_API_KEY_{number} ({len(API_KEYS)} keys in rotation)")
        client = genai.Client(api_key=api_key)
        try:
            response = await client.aio.models.generate_content(
                model=model,
                contents=req.prompt,
            )
        except APIError as exc:
            last_error = str(exc)
            status = getattr(exc, "code", 500) or 500
            if limit_error(status, last_error):
                print(f"GOOGLE_API_KEY_{number} failed, switching to the next key")
                continue
            raise HTTPException(status_code=status, detail=last_error) from exc
        text = response.text or ""
        if text:
            return {"response": text, "done": True}
        last_error = "Gemini returned an empty response"
        print(f"GOOGLE_API_KEY_{number} returned no text, switching to the next key")
        time.sleep(30)
    raise HTTPException(status_code=429, detail=last_error)


def _model_name(model: str | None) -> str:
    name = (model or "").removeprefix("openai/").strip()
    if not name or name.lower() in RETIRED_MODELS:
        return DEFAULT_MODEL
    return name


# Gemini's OpenAI-compatible endpoint rejects OpenAI-only fields such as prompt_cache_key.
GEMINI_CHAT_FIELDS = {
    "model",
    "messages",
    "temperature",
    "top_p",
    "n",
    "stream",
    "stop",
    "max_tokens",
    "max_completion_tokens",
    "presence_penalty",
    "frequency_penalty",
    "tools",
    "tool_choice",
    "response_format",
    "seed",
    "reasoning_effort",
    "logprobs",
    "top_logprobs",
}


def gemini_chat_body(body: dict) -> dict:
    cleaned = {key: value for key, value in body.items() if key in GEMINI_CHAT_FIELDS}
    cleaned["model"] = _model_name(cleaned.get("model"))
    return cleaned


@app.post("/models/{model_path}:generateContent")
@app.post("/v1/models/{model_path}:generateContent")
async def native_gemini_endpoint(model_path: str, request: Request) -> Response:
    """Handle native Gemini API format by redirecting to OpenAI-compatible endpoint."""
    # Extract model name from path (e.g., "gemini-3.8-flash" from "gemini-3.8-flash:generateContent")
    model_name = model_path.replace("%3A", ":")  # Handle URL encoding

    # Get the request body
    body = await request.json()

    # Convert native Gemini format to OpenAI format
    # Native Gemini has "contents" array, OpenAI has "messages" array
    if "contents" in body:
        messages = []
        for content in body["contents"]:
            role = content.get("role", "user")
            parts = content.get("parts", [])
            text_parts = [p.get("text", "") for p in parts if "text" in p]
            messages.append({"role": role, "content": " ".join(text_parts)})
        body["messages"] = messages
        del body["contents"]

    # Convert tools from native Gemini format to OpenAI format
    # Native: tools[0].function_declarations[]
    # OpenAI: tools[].function
    if "tools" in body:
        converted_tools = []
        for tool in body["tools"]:
            if "function_declarations" in tool:
                for func_decl in tool["function_declarations"]:
                    converted_tools.append({
                        "type": "function",
                        "function": {
                            "name": func_decl.get("name"),
                            "description": func_decl.get("description"),
                            "parameters": func_decl.get("parameters", {})
                        }
                    })
            else:
                # Already in OpenAI format or unknown format, keep as-is
                converted_tools.append(tool)
        body["tools"] = converted_tools

    # Set the model
    body["model"] = _model_name(model_name)

    # Create a new request-like object with the modified body
    # We'll just call the chat_completions logic directly
    # But first, we need to mock the request.json() to return our modified body

    # Simpler approach: just forward to the existing chat_completions logic
    class ModifiedRequest:
        def __init__(self, body_dict):
            self._body = body_dict

        async def json(self):
            return self._body

    return await chat_completions(ModifiedRequest(body))


@app.post("/v1/chat/completions")
@app.post("/chat/completions")
async def chat_completions(request: Request) -> Response:
    """OpenAI-compatible chat route. OpenHands posts here through the local server."""
    body = gemini_chat_body(await request.json())
    if not API_KEYS:
        raise HTTPException(
            status_code=500,
            detail="No GOOGLE_API_KEY_1, GOOGLE_API_KEY_2, ... entries found in .env",
        )
    last_response: httpx.Response | None = None
    start = await next_key_index()
    async with httpx.AsyncClient(timeout=UPSTREAM_TIMEOUT) as http:
        for i in range(len(API_KEYS)):
            number, api_key = API_KEYS[(start + i) % len(API_KEYS)]
            print(f"Using GOOGLE_API_KEY_{number} ({len(API_KEYS)} keys in rotation)")
            try:
                upstream = await http.post(
                    GOOGLE_CHAT_URL,
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=body,
                )
            except httpx.TimeoutException:
                print(f"GOOGLE_API_KEY_{number} timed out, switching to the next key")
                continue
            except httpx.RequestError as exc:
                print(f"GOOGLE_API_KEY_{number} request failed ({exc}), switching to the next key")
                continue
            last_response = upstream
            if upstream.status_code < 400:
                break
            detail = " ".join(upstream.text.split())[:240]
            print(f"GOOGLE_API_KEY_{number} failed ({upstream.status_code}): {detail}")
            if not limit_error(upstream.status_code, upstream.text):
                break
            print(f"Switching to the next key")
    if last_response is None:
        return Response(
            content=b'{"error":{"message":"Gemini timed out on every API key","code":504}}',
            status_code=504,
            media_type="application/json",
        )
    return Response(
        content=last_response.content,
        status_code=last_response.status_code,
        media_type="application/json",
    )
