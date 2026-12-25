from functools import cache

from app.config import settings
from app.reader.base import Reader


@cache
def get_reader() -> Reader:
    if settings.gemini_api_key:
        from app.reader.gemini import GeminiReader

        return GeminiReader.from_key(settings.gemini_api_key, settings.gemini_model)
    from app.reader.saved import SavedReader

    return SavedReader.from_samples()
