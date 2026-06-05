"""Dynamic LLM factory with AppConfig-backed model selection.

All LLM instances are created lazily and cached per role.
Call reload_llm(role) after changing a model in AppConfig to pick up the change.
"""
import os

from langchain_groq import ChatGroq

_llm_cache: dict[str, ChatGroq] = {}
ROLES = ["chat", "extractor"]
_DEFAULT_MODELS = {
    "chat": "llama-3.3-70b-versatile",
    "extractor": "llama-3.1-8b-instant",
}


def _get_model_for_role(role: str) -> str:
    try:
        from ai_engine.db.models import AppConfig
        from backend.db.engine import SessionLocal

        db = SessionLocal()
        try:
            row = db.query(AppConfig).filter(AppConfig.key == f"{role}_model").first()
            if row and row.value:
                return row.value
        except Exception:
            pass
        finally:
            db.close()
    except Exception:
        pass
    return _DEFAULT_MODELS.get(role, "llama-3.3-70b-versatile")


def _create_llm(role: str) -> ChatGroq:
    model = _get_model_for_role(role)
    temp = 0.7 if role == "chat" else 0
    kwargs = {
        "model": model,
        "temperature": temp,
        "api_key": os.getenv("GROQ_API_KEY"),
    }
    if role == "extractor":
        kwargs["timeout"] = 30
    return ChatGroq(**kwargs)


def get_chat_llm() -> ChatGroq:
    if "chat" not in _llm_cache:
        _llm_cache["chat"] = _create_llm("chat")
    return _llm_cache["chat"]


def get_extractor_llm() -> ChatGroq:
    if "extractor" not in _llm_cache:
        _llm_cache["extractor"] = _create_llm("extractor")
    return _llm_cache["extractor"]


def reload_llm(role: str) -> None:
    _llm_cache.pop(role, None)


def get_active_models() -> dict[str, str]:
    from ai_engine.db.models import AppConfig
    from backend.db.engine import SessionLocal

    db = SessionLocal()
    try:
        rows = db.query(AppConfig).filter(
            AppConfig.key.in_(["chat_model", "extractor_model"])
        ).all()
        config = {r.key: r.value for r in rows}
    except Exception:
        config = {}
    finally:
        db.close()

    return {
        "chat_model": config.get("chat_model", _DEFAULT_MODELS["chat"]),
        "extractor_model": config.get("extractor_model", _DEFAULT_MODELS["extractor"]),
    }


def set_active_model(role: str, model: str) -> None:
    if role not in ROLES:
        raise ValueError(f"Invalid role: {role}. Must be one of {ROLES}")

    from ai_engine.db.models import AppConfig
    from backend.db.engine import SessionLocal

    db = SessionLocal()
    try:
        existing = db.query(AppConfig).filter(AppConfig.key == f"{role}_model").first()
        if existing:
            existing.value = model
        else:
            db.add(AppConfig(key=f"{role}_model", value=model))
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    reload_llm(role)
