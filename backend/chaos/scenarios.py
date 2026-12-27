"""The 5 Milestone 3 Stripe webhook chaos scenarios and rule-based fix templates."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from backend.chaos.stripe_events import (
    build_charge_refunded,
    build_payment_intent_succeeded,
    new_id,
    serialize_event,
    sign_stripe_payload,
)


@dataclass(frozen=True)
class ScenarioDef:
    key: str
    title: str
    pass_rule: str
    description: str
    suggested_fix_code: str


@dataclass(frozen=True)
class DeliveryLog:
    attempt_index: int
    label: str
    event_id: str | None
    event_type: str
    request_url: str
    request_headers: dict[str, str]
    request_body: str
    response_status: int | None
    response_body: str
    latency_ms: int | None
    error: str | None


@dataclass(frozen=True)
class CheckResult:
    orders: int | None
    status: str | None
    raw: dict[str, Any] | None
    error: str | None = None


@dataclass(frozen=True)
class ScenarioResultData:
    scenario_key: str
    title: str
    pass_rule: str
    passed: bool
    reason: str
    evidence: dict[str, Any]
    suggested_fix_code: str
    orders_observed: int | None
    status_observed: str | None
    duration_ms: int
    deliveries: list[DeliveryLog]


SendFn = Callable[[int, str, bytes, dict[str, str], str, str | None], Awaitable[DeliveryLog]]
CheckFn = Callable[[str], Awaitable[CheckResult]]


SCENARIOS: list[ScenarioDef] = [
    ScenarioDef(
        key="duplicate_5",
        title="Same event 5 times",
        pass_rule="Exactly 1 order created",
        description="Replays the identical payment_intent.succeeded event ID five times.",
        suggested_fix_code="""# Persist event.id with a UNIQUE constraint in the transaction:
INSERT INTO processed_events (event_id) VALUES (:event_id)
ON CONFLICT (event_id) DO NOTHING RETURNING event_id;
# If no row is returned, return HTTP 200 immediately without creating another order.""",
    ),
    ScenarioDef(
        key="out_of_order_refund",
        title="Refund arrives before success",
        pass_rule="Final order status is refunded",
        description="Delivers charge.refunded before payment_intent.succeeded for one payment.",
        suggested_fix_code="""# Keep refund terminal and guard status updates:
if existing.status == "refunded":
    return {"received": True, "ignored": "already_refunded"}
# Or upsert the payment_intent row on refund before success arrives.""",
    ),
    ScenarioDef(
        key="parallel_10",
        title="10 parallel deliveries",
        pass_rule="Exactly 1 order created",
        description="Fires 10 concurrent identical payment_intent.succeeded requests at once.",
        suggested_fix_code="""# Never use check-then-insert. Rely on the database UNIQUE constraint:
try:
    db.add(ProcessedEvent(event_id=event["id"]))
    await db.flush()
except IntegrityError:
    await db.rollback()
    return {"received": True, "duplicate": True}""",
    ),
    ScenarioDef(
        key="delayed_retry",
        title="First delivery delayed, then retried",
        pass_rule="Exactly 1 order created",
        description="Delays the first delivery, then retries the same event ID.",
        suggested_fix_code="""# Return 200 quickly after claiming event.id atomically.
# Offload slow fulfillment work so Stripe retries do not create duplicate orders.""",
    ),
    ScenarioDef(
        key="bad_signature_old_ts",
        title="Wrong signature and old timestamp",
        pass_rule="4xx response and 0 orders",
        description="Sends a forged v1 HMAC signature and a stale timestamp (>300s old).",
        suggested_fix_code="""# Verify raw HTTP bytes with constant-time HMAC and 300s tolerance:
event = stripe.Webhook.construct_event(
    payload=await request.body(),
    sig_header=request.headers.get("stripe-signature"),
    secret=STRIPE_WEBHOOK_SECRET,
    tolerance=300,
)
# Reject SignatureVerificationError with HTTP 400 before touching orders.""",
    ),
]

SCENARIO_MAP: dict[str, ScenarioDef] = {s.key: s for s in SCENARIOS}


def _signed_headers(
    raw_body: bytes, secret: str, *, timestamp: int | None = None
) -> dict[str, str]:
    sig_header, _ = sign_stripe_payload(raw_body, secret, timestamp=timestamp)
    return {
        "Content-Type": "application/json",
        "Stripe-Signature": sig_header,
        "User-Agent": "PayParakh/0.1",
    }


def _is_2xx(code: int | None) -> bool:
    return code is not None and 200 <= code < 300


def _is_4xx(code: int | None) -> bool:
    return code is not None and 400 <= code < 500


async def run_scenario(
    key: str,
    *,
    secret: str,
    send: SendFn,
    check: CheckFn,
    delayed_retry_sleep_seconds: float = 0.08,
) -> ScenarioResultData:
    defn = SCENARIO_MAP[key]
    t0 = time.perf_counter()
    deliveries: list[DeliveryLog] = []
    pi_id = new_id("pi")

    if key == "duplicate_5":
        event = build_payment_intent_succeeded(payment_intent_id=pi_id)
        raw = serialize_event(event)
        headers = _signed_headers(raw, secret)
        for idx in range(5):
            label = "Initial delivery" if idx == 0 else f"Duplicate replay #{idx}"
            deliveries.append(await send(idx, label, raw, headers, event["type"], event["id"]))
        state = await check(pi_id)
        non_2xx = [d.response_status for d in deliveries if not _is_2xx(d.response_status)]
        passed = not non_2xx and state.orders == 1
        reason = (
            "All 5 deliveries returned 2xx and exactly 1 order exists."
            if passed
            else (
                f"Expected 1 order and 2xx responses; got orders={state.orders}, "
                f"non_2xx={non_2xx}."
                + (f" Check error: {state.error}" if state.error else "")
            )
        )
        return ScenarioResultData(
            scenario_key=key,
            title=defn.title,
            pass_rule=defn.pass_rule,
            passed=passed,
            reason=reason,
            evidence={
                "payment_intent_id": pi_id,
                "statuses": [d.response_status for d in deliveries],
                "check": state.raw,
            },
            suggested_fix_code=defn.suggested_fix_code,
            orders_observed=state.orders,
            status_observed=state.status,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            deliveries=deliveries,
        )

    if key == "out_of_order_refund":
        now_ts = int(time.time())
        refund_evt = build_charge_refunded(payment_intent_id=pi_id, created=now_ts)
        success_evt = build_payment_intent_succeeded(payment_intent_id=pi_id, created=now_ts - 60)
        raw_refund = serialize_event(refund_evt)
        raw_success = serialize_event(success_evt)

        deliveries.append(
            await send(
                0,
                "charge.refunded (arrives first, newer)",
                raw_refund,
                _signed_headers(raw_refund, secret, timestamp=now_ts),
                refund_evt["type"],
                refund_evt["id"],
            )
        )
        deliveries.append(
            await send(
                1,
                "payment_intent.succeeded (arrives late, older)",
                raw_success,
                _signed_headers(raw_success, secret, timestamp=now_ts),
                success_evt["type"],
                success_evt["id"],
            )
        )
        state = await check(pi_id)
        passed = state.status == "refunded" and (state.orders is None or state.orders == 1)
        reason = (
            "Final status remained refunded with 1 order despite out-of-order delivery."
            if passed
            else (
                f"Expected final status 'refunded' and 1 order; got status={state.status!r}, "
                f"orders={state.orders}."
                + (f" Check error: {state.error}" if state.error else "")
            )
        )
        return ScenarioResultData(
            scenario_key=key,
            title=defn.title,
            pass_rule=defn.pass_rule,
            passed=passed,
            reason=reason,
            evidence={
                "payment_intent_id": pi_id,
                "statuses": [d.response_status for d in deliveries],
                "check": state.raw,
            },
            suggested_fix_code=defn.suggested_fix_code,
            orders_observed=state.orders,
            status_observed=state.status,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            deliveries=deliveries,
        )

    if key == "parallel_10":
        event = build_payment_intent_succeeded(payment_intent_id=pi_id)
        raw = serialize_event(event)
        headers = _signed_headers(raw, secret)
        results = await asyncio.gather(
            *[
                send(
                    idx,
                    f"Parallel delivery #{idx + 1}/10",
                    raw,
                    headers,
                    event["type"],
                    event["id"],
                )
                for idx in range(10)
            ]
        )
        deliveries.extend(sorted(results, key=lambda d: d.attempt_index))
        state = await check(pi_id)
        non_2xx = [d.response_status for d in deliveries if not _is_2xx(d.response_status)]
        passed = not non_2xx and state.orders == 1
        reason = (
            "Handled 10 parallel deliveries with 2xx and created exactly 1 order."
            if passed
            else (
                f"Race condition: expected 1 order and all 2xx; got orders={state.orders}, "
                f"non_2xx={non_2xx}."
                + (f" Check error: {state.error}" if state.error else "")
            )
        )
        return ScenarioResultData(
            scenario_key=key,
            title=defn.title,
            pass_rule=defn.pass_rule,
            passed=passed,
            reason=reason,
            evidence={
                "payment_intent_id": pi_id,
                "statuses": [d.response_status for d in deliveries],
                "check": state.raw,
            },
            suggested_fix_code=defn.suggested_fix_code,
            orders_observed=state.orders,
            status_observed=state.status,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            deliveries=deliveries,
        )

    if key == "delayed_retry":
        event = build_payment_intent_succeeded(payment_intent_id=pi_id)
        raw = serialize_event(event)
        headers = _signed_headers(raw, secret)
        await asyncio.sleep(delayed_retry_sleep_seconds)
        deliveries.append(
            await send(
                0,
                "Delayed initial delivery",
                raw,
                headers,
                event["type"],
                event["id"],
            )
        )
        deliveries.append(
            await send(
                1,
                "Retry of same event ID",
                raw,
                headers,
                event["type"],
                event["id"],
            )
        )
        state = await check(pi_id)
        non_2xx = [d.response_status for d in deliveries if not _is_2xx(d.response_status)]
        passed = not non_2xx and state.orders == 1
        reason = (
            "Delayed delivery plus retry created exactly 1 order."
            if passed
            else (
                f"Expected 1 order after delayed retry; got orders={state.orders}, "
                f"non_2xx={non_2xx}."
                + (f" Check error: {state.error}" if state.error else "")
            )
        )
        return ScenarioResultData(
            scenario_key=key,
            title=defn.title,
            pass_rule=defn.pass_rule,
            passed=passed,
            reason=reason,
            evidence={
                "payment_intent_id": pi_id,
                "statuses": [d.response_status for d in deliveries],
                "check": state.raw,
            },
            suggested_fix_code=defn.suggested_fix_code,
            orders_observed=state.orders,
            status_observed=state.status,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            deliveries=deliveries,
        )

    if key == "bad_signature_old_ts":
        now_ts = int(time.time())
        stale_ts = now_ts - 900
        bad_sig_evt = build_payment_intent_succeeded(payment_intent_id=pi_id, created=now_ts)
        raw_bad = serialize_event(bad_sig_evt)
        bad_headers = {
            "Content-Type": "application/json",
            "Stripe-Signature": f"t={now_ts},v1={'0' * 64}",
            "User-Agent": "PayParakh/0.1",
        }
        deliveries.append(
            await send(
                0,
                "Wrong v1 signature",
                raw_bad,
                bad_headers,
                bad_sig_evt["type"],
                bad_sig_evt["id"],
            )
        )

        old_evt = build_payment_intent_succeeded(payment_intent_id=pi_id, created=stale_ts)
        raw_old = serialize_event(old_evt)
        old_headers = _signed_headers(raw_old, secret, timestamp=stale_ts)
        deliveries.append(
            await send(
                1,
                "Old timestamp (900s stale)",
                raw_old,
                old_headers,
                old_evt["type"],
                old_evt["id"],
            )
        )

        state = await check(pi_id)
        both_4xx = all(_is_4xx(d.response_status) for d in deliveries)
        zero_orders = state.orders == 0
        passed = both_4xx and zero_orders
        reason = (
            "Rejected both wrong signature and stale timestamp with 4xx and 0 orders created."
            if passed
            else (
                f"Expected 4xx on both and 0 orders; got statuses="
                f"{[d.response_status for d in deliveries]}, orders={state.orders}."
                + (f" Check error: {state.error}" if state.error else "")
            )
        )
        return ScenarioResultData(
            scenario_key=key,
            title=defn.title,
            pass_rule=defn.pass_rule,
            passed=passed,
            reason=reason,
            evidence={
                "payment_intent_id": pi_id,
                "statuses": [d.response_status for d in deliveries],
                "check": state.raw,
            },
            suggested_fix_code=defn.suggested_fix_code,
            orders_observed=state.orders,
            status_observed=state.status,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            deliveries=deliveries,
        )

    raise ValueError(f"Unknown scenario key: {key!r}")
