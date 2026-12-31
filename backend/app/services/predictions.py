"""Which time of day is likely to be missed next?

Gemini sees only counts per time of day. It never sees a name, a medicine or an illness.
If it cannot answer, a simple rule does, and the screen says which one spoke.
"""

import hashlib
import json
from datetime import timedelta
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import TooManyRequests
from app.models import Slot
from app.schemas import PredictionAnswer, PredictionOut, SlotPrediction
from app.services import medicines, schedule
from app.services.cache import check_rate_limit, read_cache, write_cache
from app.services.gemini import GeminiUnavailable, ask_gemini

HISTORY_DAYS = 14
CACHE_SECONDS = 6 * 60 * 60
HIGH_RISK = 0.4
MEDIUM_RISK = 0.2
SlotCounts = dict[str, dict[str, int]]

PROMPT = """You predict habits, not health. Below are counts of reminders a person answered in the
last 14 days, by time of day: "missed" means skipped or not answered, "recent" is the last 7 days.

For each time of day listed, predict how likely the next reminder is to be missed.
- risk: low, medium or high
- noticed: the pattern you see, with the numbers
- why_it_matters: one plain sentence about routine. Do not mention illness, side effects or danger.
- suggestion: one small habit that could help, such as keeping the strip near something used then

Rules: simple English, at most 20 words per field, kind and never blaming. Never tell the person to
take, stop, change, move or double a dose, and never suggest a different time for one.

Counts:
"""


async def count_by_slot(db: AsyncSession, patient_id: UUID) -> SlotCounts:
    last_day = schedule.local_now().date()
    first_day = last_day - timedelta(days=HISTORY_DAYS - 1)
    recent_from = last_day - timedelta(days=6)
    # A replaced medicine still says how that time of day goes.
    patient_medicines = await medicines.list_medicines(db, patient_id, include_stopped=True)
    running = [
        medicine for medicine in patient_medicines if schedule.is_running(medicine, last_day)
    ]
    slots_in_use = [slot for slot in Slot if any(schedule.tablets_for(m, slot) for m in running)]
    logs = await medicines.load_logs(db, patient_id, first_day, last_day)
    meals = await medicines.get_meal_times(db, patient_id)

    counts: SlotCounts = {}
    for day in medicines.build_grid(patient_medicines, logs, first_day, last_day, meals):
        for slot in slots_in_use:
            status = getattr(day, slot.value)
            if status not in ("taken", "skipped", "no_answer"):
                continue
            slot_counts = counts.setdefault(
                slot.value, {"reminders": 0, "missed": 0, "recent_reminders": 0, "recent_missed": 0}
            )
            missed = int(status != "taken")
            slot_counts["reminders"] += 1
            slot_counts["missed"] += missed
            if day.day >= recent_from:
                slot_counts["recent_reminders"] += 1
                slot_counts["recent_missed"] += missed
    return counts


def predict_with_rule(counts: SlotCounts) -> PredictionOut:
    """Recent days count twice. One pretend hit and miss keeps small numbers from shouting."""
    predictions = []
    for slot, numbers in counts.items():
        missed = numbers["missed"] + numbers["recent_missed"]
        reminders = numbers["reminders"] + numbers["recent_reminders"]
        rate = (missed + 0.5) / (reminders + 2)
        risk = "high" if rate >= HIGH_RISK else "medium" if rate >= MEDIUM_RISK else "low"
        predictions.append(
            SlotPrediction(
                slot=Slot(slot),
                risk=risk,
                noticed=(
                    f"{numbers['missed']} of {numbers['reminders']} {slot} reminders were missed "
                    "in the last 14 days."
                ),
                why_it_matters=(
                    "A time that slips once tends to slip again."
                    if risk != "low"
                    else "This time already fits your day well."
                ),
                suggestion=(
                    "Keep the strip next to something you use at that time, like your water glass."
                    if risk != "low"
                    else "Keep doing what you are doing."
                ),
            )
        )
    return PredictionOut(made_by="simple_rule", predictions=predictions)


async def predict_next_doses(db: AsyncSession, patient_id: UUID) -> PredictionOut:
    counts = await count_by_slot(db, patient_id)
    if not counts:
        return PredictionOut(made_by="simple_rule", predictions=[])

    facts = json.dumps(counts, sort_keys=True)
    cache_key = f"prediction:{hashlib.sha256(facts.encode()).hexdigest()}"
    if cached := await read_cache(cache_key, PredictionOut):
        return cached

    try:
        await check_rate_limit("gemini", str(patient_id), limit=20, seconds=3600)
        answer = await ask_gemini(PROMPT + facts, PredictionAnswer)
        known = {p.slot.value: p for p in answer.predictions if p.slot.value in counts}
        if set(known) != set(counts):
            return predict_with_rule(counts)
        prediction = PredictionOut(
            made_by="gemini",
            predictions=[known[slot] for slot in Slot if slot in known],
        )
    except (GeminiUnavailable, TooManyRequests, ValidationError):
        return predict_with_rule(counts)
    await write_cache(cache_key, prediction, CACHE_SECONDS)
    return prediction
