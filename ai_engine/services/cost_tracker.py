"""Token cost tracking using tokencost library with auto-refresh pricing."""
import os
import asyncio
from decimal import Decimal
from datetime import datetime, date
from typing import Any

from tokencost import calculate_cost_by_tokens, refresh_prices
from langchain_core.callbacks import BaseCallbackHandler

from backend.db.engine import SessionLocal

try:
    loop = asyncio.get_running_loop()
except RuntimeError:
    try:
        refresh_prices(write_file=False)
    except Exception:
        pass


def _lookup_cost(model: str, tokens: int, token_type: str) -> float:
    try:
        return float(calculate_cost_by_tokens(tokens, model, token_type))
    except Exception:
        pass
    try:
        return float(calculate_cost_by_tokens(tokens, f"groq/{model}", token_type))
    except Exception:
        return 0.0


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    prompt_cost = _lookup_cost(model, prompt_tokens, "input")
    completion_cost = _lookup_cost(model, completion_tokens, "output")
    return prompt_cost + completion_cost


def extract_usage(response: Any) -> dict:
    usage = getattr(response, "usage_metadata", None)
    if usage:
        return {
            "prompt_tokens": usage.get("input_tokens", 0),
            "completion_tokens": usage.get("output_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }
    return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def record_usage(user_id: str, session_id: str, model: str, response: Any, call_type: str) -> None:
    from ai_engine.db.models import TokenUsage

    usage = extract_usage(response)
    pt = usage["prompt_tokens"]
    ct = usage["completion_tokens"]
    if pt == 0 and ct == 0:
        return

    cost = calculate_cost(model, pt, ct)

    db = SessionLocal()
    try:
        record = TokenUsage(
            user_id=user_id,
            session_id=session_id,
            model=model,
            call_type=call_type,
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=pt + ct,
            cost=cost,
        )
        db.add(record)
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def record_usage_from_counts(user_id: str, session_id: str, model: str, prompt_tokens: int, completion_tokens: int, call_type: str) -> None:
    from ai_engine.db.models import TokenUsage

    if prompt_tokens == 0 and completion_tokens == 0:
        return

    cost = calculate_cost(model, prompt_tokens, completion_tokens)

    db = SessionLocal()
    try:
        record = TokenUsage(
            user_id=user_id,
            session_id=session_id,
            model=model,
            call_type=call_type,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            cost=cost,
        )
        db.add(record)
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


class TokenUsageCallback(BaseCallbackHandler):
    def __init__(self):
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def on_llm_end(self, response, **kwargs):
        try:
            llm_output = getattr(response, "llm_output", None)
            if llm_output:
                usage = llm_output.get("token_usage", {})
                self.prompt_tokens += usage.get("prompt_tokens", 0)
                self.completion_tokens += usage.get("completion_tokens", 0)
                return
            generations = getattr(response, "generations", [])
            for gen_list in generations or []:
                for gen in gen_list or []:
                    msg = getattr(gen, "message", None)
                    if msg:
                        um = getattr(msg, "usage_metadata", None)
                        if um:
                            self.prompt_tokens += um.get("input_tokens", 0)
                            self.completion_tokens += um.get("output_tokens", 0)
        except Exception:
            pass


def get_cost_summary(start_date: datetime | None = None, end_date: datetime | None = None) -> dict:
    from ai_engine.db.models import TokenUsage

    db = SessionLocal()
    try:
        query = db.query(TokenUsage)
        if start_date:
            query = query.filter(TokenUsage.created_at >= start_date)
        if end_date:
            query = query.filter(TokenUsage.created_at <= end_date)

        records = query.all()

        total_cost = sum(r.cost for r in records)
        total_tokens = sum(r.total_tokens for r in records)
        total_calls = len(records)

        by_model: dict[str, dict] = {}
        by_call_type: dict[str, dict] = {}

        for r in records:
            m = by_model.setdefault(r.model, {"cost": 0.0, "tokens": 0, "calls": 0})
            m["cost"] += r.cost
            m["tokens"] += r.total_tokens
            m["calls"] += 1

            ct = by_call_type.setdefault(r.call_type, {"cost": 0.0, "tokens": 0, "calls": 0})
            ct["cost"] += r.cost
            ct["tokens"] += r.total_tokens
            ct["calls"] += 1

        return {
            "total_cost": round(total_cost, 6),
            "total_tokens": total_tokens,
            "total_calls": total_calls,
            "by_model": [{"model": k, **v} for k, v in sorted(by_model.items(), key=lambda x: -x[1]["cost"])],
            "by_call_type": [{"call_type": k, **v} for k, v in sorted(by_call_type.items(), key=lambda x: -x[1]["cost"])],
        }
    finally:
        db.close()


def get_cost_summary_full(year: int | None = None, month: int | None = None) -> dict:
    """Combined cost summary + monthly cost in a single DB session."""
    from ai_engine.db.models import TokenUsage

    now = datetime.utcnow()
    y = year or now.year
    m = month or now.month

    month_start = datetime(y, m, 1)
    if m == 12:
        month_end = datetime(y + 1, 1, 1)
    else:
        month_end = datetime(y, m + 1, 1)

    db = SessionLocal()
    try:
        all_records = db.query(TokenUsage).all()

        total_cost = sum(r.cost for r in all_records)
        total_tokens = sum(r.total_tokens for r in all_records)
        total_calls = len(all_records)

        by_model: dict[str, dict] = {}
        by_call_type: dict[str, dict] = {}
        by_user: dict[str, dict] = {}
        days: dict[str, dict] = {}

        user_ids = {r.user_id for r in all_records}
        user_emails: dict[str, str] = {}
        if user_ids:
            from backend.db.api.models import UserModel
            users = db.query(UserModel).filter(UserModel.id.in_(user_ids)).all()
            user_emails = {u.id: u.email for u in users}

        for r in all_records:
            m_key = by_model.setdefault(r.model, {"cost": 0.0, "tokens": 0, "calls": 0})
            m_key["cost"] += r.cost
            m_key["tokens"] += r.total_tokens
            m_key["calls"] += 1

            ct = by_call_type.setdefault(r.call_type, {"cost": 0.0, "tokens": 0, "calls": 0})
            ct["cost"] += r.cost
            ct["tokens"] += r.total_tokens
            ct["calls"] += 1

            u = by_user.setdefault(r.user_id, {"email": user_emails.get(r.user_id, "unknown"), "cost": 0.0, "tokens": 0, "calls": 0})
            u["cost"] += r.cost
            u["tokens"] += r.total_tokens
            u["calls"] += 1

            if month_start <= r.created_at < month_end:
                day_key = r.created_at.strftime("%Y-%m-%d")
                d = days.setdefault(day_key, {"cost": 0.0, "tokens": 0})
                d["cost"] += r.cost
                d["tokens"] += r.total_tokens

        monthly_total_cost = sum(d["cost"] for d in days.values())
        monthly_total_tokens = sum(d["tokens"] for d in days.values())

        return {
            "total_cost": round(total_cost, 6),
            "total_tokens": total_tokens,
            "total_calls": total_calls,
            "by_model": [{"model": k, **v} for k, v in sorted(by_model.items(), key=lambda x: -x[1]["cost"])],
            "by_call_type": [{"call_type": k, **v} for k, v in sorted(by_call_type.items(), key=lambda x: -x[1]["cost"])],
            "by_user": [{"user_id": k, **v} for k, v in sorted(by_user.items(), key=lambda x: -x[1]["cost"])],
            "this_month": {
                "total_cost": round(monthly_total_cost, 6),
                "total_tokens": monthly_total_tokens,
                "days": [{"date": k, "cost": round(v["cost"], 6), "tokens": v["tokens"]} for k, v in sorted(days.items())],
            },
        }
    finally:
        db.close()


def get_monthly_cost(year: int, month: int) -> dict:
    from ai_engine.db.models import TokenUsage

    start = datetime(year, month, 1)
    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)

    db = SessionLocal()
    try:
        records = db.query(TokenUsage).filter(
            TokenUsage.created_at >= start,
            TokenUsage.created_at < end,
        ).all()

        days: dict[str, dict] = {}
        for r in records:
            day_key = r.created_at.strftime("%Y-%m-%d")
            d = days.setdefault(day_key, {"cost": 0.0, "tokens": 0})
            d["cost"] += r.cost
            d["tokens"] += r.total_tokens

        total_cost = sum(r.cost for r in records)
        total_tokens = sum(r.total_tokens for r in records)

        return {
            "total_cost": round(total_cost, 6),
            "total_tokens": total_tokens,
            "days": [{"date": k, "cost": round(v["cost"], 6), "tokens": v["tokens"]} for k, v in sorted(days.items())],
        }
    finally:
        db.close()
