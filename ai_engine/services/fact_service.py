"""User fact management — CRUD, extraction, and session-scoped resolution."""
import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from ai_engine.db.models import UserFact, SessionFactExclusion, ConversationSummaryModel
from backend.db.engine import SessionLocal
from ai_engine.services.summarization_service import update_summary
from ai_engine.services.llm_factory import get_extractor_llm
from ai_engine.services.cost_tracker import record_usage

_summary_cache: dict[tuple[str, str], str] = {}
_SENTINEL = object()


def _invalidate_fact_summary(user_id: str) -> None:
    _summary_cache.clear()


def _invalidate_session_summary(session_id: str) -> None:
    keys = [k for k in _summary_cache if k[1] == session_id]
    for k in keys:
        del _summary_cache[k]

_FACT_EXTRACTION_PROMPT = """You are a fact extractor. Given the existing user facts and a new conversation exchange, produce an updated JSON array of facts.

Each fact has: {{"category": "<profile|language|exchange>", "label": "<short key>", "content": "<value>"}}

Rules:
- Only extract explicitly stated facts — no inference or speculation.
- Labels should be short snake_case keys: "nationality", "residence_city", "residence_years", "residence_permit", "language_level", "marital_status", "children", "employment_status", etc.
- If a new value contradicts an existing fact, REPLACE it with the new value.
- If the user explicitly retracts a fact, set content to "".
- Keep all facts that are unchanged.
- Do NOT add facts from earlier exchanges if they are not mentioned or implied in this one.
- The "language" category should record the user's conversation language (e.g. "English", "Arabic", "Turkish").
- The "exchange" category can record topics discussed (label like "topic_2026-06-02", content short description).

Existing facts (JSON array):
{existing_facts_json}

Conversation:
User: {user_prompt}
Assistant: {ai_response}

Output ONLY the updated JSON array — no labels, no wrappers, no markdown:"""

_SUMMARY_BUILDER_PROMPT = """You are a summary builder. Given a list of facts about a user, produce a concise three-section summary text.

Sections:
1) Language: the user's conversation language(s)
2) User Profile: all known personal facts
3) Exchange Log: brief history of topics discussed

Output ONLY the summary text — no labels, no introductions, no JSON:"""


def _load_facts(user_id: str) -> list[dict[str, str]]:
    """Load all facts for a user as a list of dicts."""
    db = SessionLocal()
    try:
        rows = db.query(UserFact).filter(UserFact.user_id == user_id).order_by(UserFact.category, UserFact.label).all()
        return [
            {"id": r.id, "category": r.category, "label": r.label, "content": r.content}
            for r in rows
        ]
    finally:
        db.close()


def get_facts(user_id: str) -> list[dict[str, str]]:
    """Get all facts for a user."""
    return _load_facts(user_id)


def upsert_fact(user_id: str, category: str, label: str, content: str) -> dict[str, str]:
    """Create or update a fact. Returns the fact dict."""
    db = SessionLocal()
    try:
        existing = db.query(UserFact).filter(
            UserFact.user_id == user_id,
            UserFact.label == label,
        ).first()
        if existing:
            existing.category = category
            existing.content = content
            fact = existing
        else:
            fact = UserFact(user_id=user_id, category=category, label=label, content=content)
            db.add(fact)
        db.commit()
        db.refresh(fact)
        _invalidate_fact_summary(user_id)
        return {"id": fact.id, "category": fact.category, "label": fact.label, "content": fact.content}
    finally:
        db.close()


def delete_fact(fact_id: str, user_id: str) -> bool:
    """Delete a fact. Also removes all session exclusions for it."""
    db = SessionLocal()
    try:
        fact = db.query(UserFact).filter(UserFact.id == fact_id, UserFact.user_id == user_id).first()
        if not fact:
            return False
        db.query(SessionFactExclusion).filter(SessionFactExclusion.fact_id == fact_id).delete()
        db.delete(fact)
        db.commit()
        _invalidate_fact_summary(user_id)
        return True
    finally:
        db.close()


def update_fact(fact_id: str, user_id: str, category: str | None = None, content: str | None = None) -> dict[str, str] | None:
    """Update a fact's category and/or content."""
    db = SessionLocal()
    try:
        fact = db.query(UserFact).filter(UserFact.id == fact_id, UserFact.user_id == user_id).first()
        if not fact:
            return None
        if category is not None:
            fact.category = category
        if content is not None:
            fact.content = content
        db.commit()
        db.refresh(fact)
        _invalidate_fact_summary(user_id)
        return {"id": fact.id, "category": fact.category, "label": fact.label, "content": fact.content}
    finally:
        db.close()


def get_session_exclusions(session_id: str, user_id: str) -> list[str]:
    """Get list of fact_ids excluded from this session."""
    db = SessionLocal()
    try:
        rows = db.query(SessionFactExclusion).filter(
            SessionFactExclusion.session_id == session_id,
            SessionFactExclusion.user_id == user_id,
        ).all()
        return [r.fact_id for r in rows]
    finally:
        db.close()


def add_session_exclusion(session_id: str, user_id: str, fact_id: str) -> bool:
    """Exclude a fact from a session's context."""
    db = SessionLocal()
    try:
        existing = db.query(SessionFactExclusion).filter(
            SessionFactExclusion.session_id == session_id,
            SessionFactExclusion.fact_id == fact_id,
        ).first()
        if existing:
            return True
        exclusion = SessionFactExclusion(session_id=session_id, user_id=user_id, fact_id=fact_id)
        db.add(exclusion)
        db.commit()
        _invalidate_session_summary(session_id)
        return True
    finally:
        db.close()


def remove_session_exclusion(session_id: str, fact_id: str) -> bool:
    """Remove a fact exclusion from a session."""
    db = SessionLocal()
    try:
        count = db.query(SessionFactExclusion).filter(
            SessionFactExclusion.session_id == session_id,
            SessionFactExclusion.fact_id == fact_id,
        ).delete()
        db.commit()
        _invalidate_session_summary(session_id)
        return count > 0
    finally:
        db.close()


def set_session_exclusions(session_id: str, user_id: str, fact_ids: list[str]) -> list[str]:
    """Replace all exclusions for a session with a new set. Returns active fact_ids."""
    db = SessionLocal()
    try:
        db.query(SessionFactExclusion).filter(
            SessionFactExclusion.session_id == session_id,
            SessionFactExclusion.user_id == user_id,
        ).delete()
        for fid in fact_ids:
            exclusion = SessionFactExclusion(session_id=session_id, user_id=user_id, fact_id=fid)
            db.add(exclusion)
        db.commit()
        _invalidate_session_summary(session_id)
        return fact_ids
    finally:
        db.close()


def extract_facts_from_exchange(
    user_id: str,
    user_prompt: str,
    ai_response: str,
    session_id: str | None = None,
) -> None:
    """Extract structured facts from an exchange and upsert into the facts table.
    Each new fact is tagged with session_id (set once on creation, never overwritten).
    Runs silently — never raises. Intended for BackgroundTasks."""
    try:
        existing = _load_facts(user_id)
        existing_json = json.dumps(existing, ensure_ascii=False) if existing else "[]"

        extractor_llm = get_extractor_llm()
        result = extractor_llm.invoke([
            HumanMessage(content=_FACT_EXTRACTION_PROMPT.format(
                existing_facts_json=existing_json,
                user_prompt=user_prompt,
                ai_response=ai_response,
            ))
        ])
        record_usage(user_id, session_id or "", extractor_llm.model_name, result, "fact_extract")
        updated_facts = json.loads(result.content.strip())
    except Exception:
        return

    if not isinstance(updated_facts, list):
        return

    db = SessionLocal()
    try:
        for fact_data in updated_facts:
            if not isinstance(fact_data, dict):
                continue
            label = fact_data.get("label", "").strip()
            content = str(fact_data.get("content", "")).strip()
            category = fact_data.get("category", "profile").strip()
            if not label:
                continue

            existing = db.query(UserFact).filter(
                UserFact.user_id == user_id,
                UserFact.label == label,
            ).first()

            if content == "" and existing:
                db.delete(existing)
            elif content:
                if existing:
                    existing.category = category
                    existing.content = content
                else:
                    db.add(UserFact(user_id=user_id, session_id=session_id, category=category, label=label, content=content))
        db.commit()
        _invalidate_fact_summary(user_id)
    except Exception:
        db.rollback()
    finally:
        db.close()


def get_session_facts(session_id: str, user_id: str) -> list[dict[str, str]]:
    """Get facts tagged with a given session_id."""
    db = SessionLocal()
    try:
        rows = db.query(UserFact).filter(
            UserFact.session_id == session_id,
            UserFact.user_id == user_id,
        ).order_by(UserFact.category, UserFact.label).all()
        return [
            {"id": r.id, "category": r.category, "label": r.label, "content": r.content}
            for r in rows
        ]
    finally:
        db.close()


def delete_session_facts(session_id: str, user_id: str) -> int:
    """Delete all facts tagged with a given session_id. Returns count deleted."""
    db = SessionLocal()
    try:
        count = db.query(UserFact).filter(
            UserFact.session_id == session_id,
            UserFact.user_id == user_id,
        ).delete(synchronize_session=False)
        db.commit()
        _invalidate_fact_summary(user_id)
        return count
    except Exception:
        db.rollback()
        return 0
    finally:
        db.close()


def build_summary_from_facts(facts: list[dict[str, str]], user_id: str = "") -> str:
    """Build a human-readable summary text from a filtered list of facts."""
    if not facts:
        return ""

    try:
        facts_json = json.dumps([
            {"category": f["category"], "label": f["label"], "content": f["content"]}
            for f in facts
        ], ensure_ascii=False)

        extractor_llm = get_extractor_llm()
        result = extractor_llm.invoke([
            SystemMessage(content=_SUMMARY_BUILDER_PROMPT),
            HumanMessage(content=f"Facts:\n{facts_json}"),
        ])
        record_usage(user_id, "", extractor_llm.model_name, result, "fact_summary")
        return result.content.strip()
    except Exception:
        lines = []
        categories: dict[str, list[str]] = {}
        for f in facts:
            cat = f.get("category", "profile")
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(f"- {f.get('label', '?')}: {f.get('content', '')}")
        for cat, items in categories.items():
            lines.append(f"{cat.capitalize()}:")
            lines.extend(items)
        return "\n".join(lines)


def resolve_session_summary(user_id: str, session_id: str) -> str:
    """Build the effective summary for a session, respecting fact exclusions.
    Returns the summary text (may be empty). Results are cached until facts or exclusions change."""
    cache_key = (user_id, session_id)
    cached = _summary_cache.get(cache_key, _SENTINEL)
    if cached is not _SENTINEL:
        return cached

    facts = _load_facts(user_id)
    if not facts:
        _summary_cache[cache_key] = ""
        return ""

    excluded_ids = set(get_session_exclusions(session_id, user_id))
    filtered = [f for f in facts if f["id"] not in excluded_ids]

    summary = build_summary_from_facts(filtered, user_id=user_id)
    _summary_cache[cache_key] = summary
    return summary


def backfill_facts_from_text_summary(summary_text: str, user_id: str) -> int:
    """Extract facts from an existing text summary (one-time backfill).
    Returns the number of facts extracted."""
    try:
        extractor_llm = get_extractor_llm()
        result = extractor_llm.invoke([
            HumanMessage(content=_FACT_EXTRACTION_PROMPT.format(
                existing_facts_json="[]",
                user_prompt=f"Extract facts from this existing summary:\n{summary_text}",
                ai_response="",
            ))
        ])
        record_usage(user_id, "", extractor_llm.model_name, result, "fact_backfill")
        facts = json.loads(result.content.strip())
    except Exception:
        return 0

    if not isinstance(facts, list):
        return 0

    count = 0
    seen_labels: set[str] = set()
    db = SessionLocal()
    try:
        for fact_data in facts:
            if not isinstance(fact_data, dict):
                continue
            label = fact_data.get("label", "").strip()
            content = str(fact_data.get("content", "")).strip()
            category = fact_data.get("category", "profile").strip()
            if not label or not content:
                continue
            if label in seen_labels:
                continue
            seen_labels.add(label)
            existing = db.query(UserFact).filter(
                UserFact.user_id == user_id,
                UserFact.label == label,
            ).first()
            if not existing:
                db.add(UserFact(user_id=user_id, category=category, label=label, content=content))
                count += 1
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()
    return count


def backfill_all_users() -> dict[str, int]:
    """Backfill facts from text summaries for all users with existing summaries.
    Returns dict of user_id -> facts extracted."""
    db = SessionLocal()
    try:
        summaries = db.query(ConversationSummaryModel).filter(
            ConversationSummaryModel.summary != "",
        ).all()
    finally:
        db.close()

    results = {}
    for sm in summaries:
        n = backfill_facts_from_text_summary(sm.summary, sm.user_id)
        if n > 0:
            results[sm.user_id] = n
    return results
