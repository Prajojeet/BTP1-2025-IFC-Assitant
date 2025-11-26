# import json
# from typing import Any, Dict
# from langchain_openai import ChatOpenAI
# from .schemas import QuerySpec, ISCheckSpec
# from .config import settings


# class LLMClient:
#     """LLM-only client using LangChain's OpenAI wrapper.
#     No direct openai SDK usage, so no proxies kwarg issues.
#     """

#     def __init__(self):
#         if not settings.api_key:
#             raise RuntimeError("OPENAI_API_KEY is not set in your .env file.")
#         self.model = ChatOpenAI(
#             model=settings.openai_model,
#             temperature=settings.temperature,
#             openai_api_key=settings.api_key,
#         )

#     def _chat(self, system: str, user: str) -> str:
#         # Simple system+user concatenation; LC will handle the call
#         prompt = f"System: {system} User: {user}"
#         resp = self.model.invoke(prompt)
#         return resp.content.strip()

#     def json_call(self, system: str, user: str, schema: str) -> Dict[str, Any]:
#         # LLM-only with 2 repair attempts for JSON validity
#         err = None
#         for _ in range(3):
#             raw = self._chat(system, user)
#             try:
#                 data = json.loads(raw)
#                 if schema == "QUERY_SPEC":
#                     return QuerySpec(**data).model_dump()
#                 if schema == "IS_CHECK_SPEC":
#                     return ISCheckSpec(**data).model_dump()
#                 return data
#             except Exception as e:
#                 err = str(e)
#                 user = (
#                     f"Your previous output was invalid JSON or off-schema (error: {err})."
#                     f"Re-output strictly valid JSON for schema: {schema}. No commentary."
#                 )
#         raise ValueError(f"LLM could not produce valid {schema} JSON after retries: {err}")

#     def text_call(self, system: str, user: str) -> str:
#         return self._chat(system, user)
import json
from typing import Any, Dict
from langchain_openai import ChatOpenAI
from .schemas import QuerySpec, ISCheckSpec
from .config import settings


class LLMClient:
    """Simple, stateless LangChain-based LLM client.
    Each call is independent — no retries, no re-prompts.
    """

    def __init__(self):
        if not settings.api_key:
            raise RuntimeError("OPENAI_API_KEY is not set in .env")
        self.model = ChatOpenAI(
            model=settings.openai_model,
            temperature=settings.temperature,  # you control exploration
            openai_api_key=settings.api_key,
        )

    def _chat(self, system: str, user: str) -> str:
        prompt = f"System:\n{system}\n\nUser:\n{user}"
        resp = self.model.invoke(prompt)
        return resp.content.strip()

    def json_call(self, system: str, user: str, schema: str) -> Dict[str, Any]:
        """One-shot LLM call expecting JSON output."""
        raw = self._chat(system, user)

        # minimal sanitization (optional)
        if raw.startswith("```"):
            raw = raw.strip("` \n")
            if raw.lower().startswith("json"):
                raw = raw[4:].strip()

        try:
            data = json.loads(raw)
            if schema == "QUERY_SPEC":
                return QuerySpec(**data).model_dump()
            elif schema == "IS_CHECK_SPEC":
                return ISCheckSpec(**data).model_dump()
            return data
        except Exception as e:
            # Show the raw output so you can debug easily
            raise ValueError(f"Invalid JSON from model: {e}\n\nRaw output:\n{raw}")

    def text_call(self, system: str, user: str) -> str:
        """One-shot text generation call (for code or analysis)."""
        return self._chat(system, user)
