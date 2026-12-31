"""The only file that talks to Gemini. Every answer is checked against a Pydantic model."""

import asyncio
import logging
import random
from functools import lru_cache

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.errors import TooManyRequests
from app.services.cache import check_rate_limit

RETRY_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
ONE_DAY = 24 * 60 * 60
logger = logging.getLogger(__name__)


class GeminiUnavailable(Exception):
    """No key, no quota, no network or no usable answer. Callers must have a fallback."""


@lru_cache
def get_client() -> genai.Client:
    settings = get_settings()
    if settings.gemini_api_key is None:
        raise GeminiUnavailable("GEMINI_API_KEY is not set")
    return genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
        http_options=types.HttpOptions(timeout=settings.gemini_timeout_seconds * 1000),
    )


async def stay_within_daily_limit() -> None:
    """One limit for everyone, so a public demo cannot use up the quota or run up a bill."""
    limit = get_settings().gemini_calls_per_day
    try:
        await check_rate_limit("gemini-total", "everyone", limit=limit, seconds=ONE_DAY)
    except TooManyRequests as error:
        raise GeminiUnavailable("daily limit reached") from error


def backoff_seconds(attempt: int) -> float:
    """About 1, 2, 4 seconds, with some randomness so clients do not retry together."""
    return 2**attempt + random.uniform(0, 0.5)  # noqa: S311


async def ask_gemini[T: BaseModel](
    prompt: str, answer_model: type[T], file: tuple[bytes, str] | None = None
) -> T:
    contents: list[types.Part] = [types.Part.from_text(text=prompt)]
    if file:
        content, content_type = file
        contents.append(types.Part.from_bytes(data=content, mime_type=content_type))
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=answer_model.model_json_schema(),
        temperature=0.1,
    )

    last_problem = "no answer"
    for attempt in range(MAX_ATTEMPTS):
        await stay_within_daily_limit()
        try:
            response = await get_client().aio.models.generate_content(
                model=get_settings().gemini_model, contents=contents, config=config
            )
            return answer_model.model_validate_json(response.text or "")
        except ValidationError:
            last_problem = "answer did not match the expected shape"
        except errors.APIError as error:
            last_problem = f"status {error.code}"
            if error.code not in RETRY_STATUS_CODES:
                break
        except (httpx.HTTPError, TimeoutError, OSError) as error:
            last_problem = type(error).__name__
        logger.warning(
            "gemini attempt failed",
            extra={"details": {"attempt": attempt + 1, "problem": last_problem}},
        )
        if attempt < MAX_ATTEMPTS - 1:
            await asyncio.sleep(backoff_seconds(attempt))
    raise GeminiUnavailable(last_problem)
