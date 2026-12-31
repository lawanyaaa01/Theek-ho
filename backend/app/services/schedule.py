"""Pure functions that turn a medicine and a day into doses. Easy to test, no database."""

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import Literal, NamedTuple

from app.config import get_settings
from app.models import DoseLog, DoseStatus, FoodTiming, Medicine, Slot


class MealTimes(NamedTuple):
    """When this person eats. Doses follow their day, not the other way round."""

    breakfast: time
    lunch: time
    dinner: time

    def for_slot(self, slot: Slot) -> time:
        return {Slot.MORNING: self.breakfast, Slot.NOON: self.lunch, Slot.NIGHT: self.dinner}[slot]


# How far from the meal a dose is due.
FOOD_GAP = {
    FoodTiming.BEFORE_FOOD: timedelta(minutes=-30),
    FoodTiming.WITH_FOOD: timedelta(0),
    FoodTiming.AFTER_FOOD: timedelta(minutes=30),
    FoodTiming.ANY_TIME: timedelta(0),
}
# After this long without an answer, a past dose counts as "no answer".
ANSWER_WINDOW = timedelta(hours=2)
CellStatus = Literal["none", "upcoming", "due", "taken", "skipped", "no_answer"]
WORST_FIRST: list[CellStatus] = ["skipped", "no_answer", "due", "upcoming", "taken"]


def local_now() -> datetime:
    return datetime.now(get_settings().timezone)


def due_at(day: date, slot: Slot, medicine: Medicine, meals: MealTimes) -> datetime:
    meal_time = datetime.combine(day, meals.for_slot(slot), tzinfo=get_settings().timezone)
    return meal_time + FOOD_GAP[medicine.food_timing]


def tablets_for(medicine: Medicine, slot: Slot) -> int:
    return getattr(medicine, slot.value)


def is_due_on(medicine: Medicine, day: date) -> bool:
    return medicine.starts_on <= day and (medicine.ends_on is None or day <= medicine.ends_on)


def is_running(medicine: Medicine, day: date) -> bool:
    return medicine.stopped_at is None and (medicine.ends_on is None or day <= medicine.ends_on)


def slots_on(medicine: Medicine, day: date) -> list[Slot]:
    if not is_due_on(medicine, day):
        return []
    return [slot for slot in Slot if tablets_for(medicine, slot) > 0]


def dose_status(
    log: DoseLog | None,
    medicine: Medicine,
    day: date,
    slot: Slot,
    now: datetime,
    meals: MealTimes,
) -> CellStatus:
    if log and log.status is not DoseStatus.WAITING:
        return log.status.value
    due_time = due_at(day, slot, medicine, meals)
    if log is None and due_time + ANSWER_WINDOW < medicine.created_at:
        return "none"  # The app did not know about this medicine yet.
    if medicine.stopped_at and medicine.stopped_at < due_time + ANSWER_WINDOW:
        return "none"  # Stopped before this dose could be missed.
    if now < due_time:
        return "upcoming"
    return "due" if now < due_time + ANSWER_WINDOW else "no_answer"


def worst_status(statuses: Iterable[CellStatus]) -> CellStatus:
    found = set(statuses)
    return next((status for status in WORST_FIRST if status in found), "none")


def tablets_a_day(medicine: Medicine) -> int:
    return medicine.morning + medicine.noon + medicine.night


def days_of_stock_left(medicine: Medicine) -> int | None:
    per_day = tablets_a_day(medicine)
    if medicine.stock is None or per_day == 0:
        return None
    return medicine.stock // per_day


def written_as(medicine: Medicine) -> str:
    """The way Indian prescriptions write it: morning-noon-night."""
    if not any((medicine.morning, medicine.noon, medicine.night)):
        return "Only when needed"
    return f"{medicine.morning}-{medicine.noon}-{medicine.night}"
