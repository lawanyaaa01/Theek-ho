"""What one number means. Published ranges with their source, unless a doctor set a limit."""

from app.models import CheckKind, PatientProfile, Reading, SugarMoment
from app.schemas import ReadingAdvice, SourceOut

HEART_ASSOCIATION = SourceOut(
    name="American Heart Association",
    url="https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings",
)
CDC_SUGAR = SourceOut(
    name="CDC, manage blood sugar", url="https://www.cdc.gov/diabetes/treatment/index.html"
)
DIABETES_ASSOCIATION = SourceOut(
    name="American Diabetes Association",
    url="https://diabetes.org/sites/dpro/files/2025-06/psoc-your-rights-and-care-standards-v3-online-6-18-25.pdf",
)
WOUND_SOURCE = SourceOut(
    name="MedlinePlus, surgical wound infection",
    url="https://medlineplus.gov/ency/article/007645.htm",
)
# From the source above, plus "the wound opens" from Guy's and St Thomas' Hospital.
WOUND_SIGNS = {
    "pus": "Pus or cloudy liquid",
    "smell": "Bad smell",
    "fever": "Fever or chills",
    "hot": "Hot to touch",
    "redness": "Redness getting bigger",
    "more_pain": "More pain than before",
    "opened": "The wound has opened",
}


def advise(reading: Reading, profile: PatientProfile) -> ReadingAdvice:
    if reading.kind is CheckKind.BLOOD_PRESSURE:
        return advise_blood_pressure(reading.systolic, reading.diastolic, profile)
    return advise_sugar(reading.sugar_mg_dl, reading.sugar_moment, profile)


def advise_blood_pressure(systolic: int, diastolic: int, profile: PatientProfile) -> ReadingAdvice:
    if systolic > 180 or diastolic > 120:
        return ReadingAdvice(
            level="urgent",
            title="Very high",
            action=(
                "Sit down, wait 1 minute and measure again. Still this high with chest or back "
                "pain, trouble breathing, numbness, weakness, or trouble seeing or speaking? "
                "Call 112 now. Without those signs, call your doctor today."
            ),
            source=HEART_ASSOCIATION,
        )
    has_limit = profile.systolic_limit is not None and profile.diastolic_limit is not None
    if has_limit:
        limit = f"{profile.systolic_limit}/{profile.diastolic_limit}"
        if systolic > profile.systolic_limit or diastolic > profile.diastolic_limit:
            return ReadingAdvice(
                level="high",
                title="Above your doctor's limit",
                action=f"Your limit is {limit}. Rest, measure again, and call if it stays high.",
            )
        return ReadingAdvice(
            level="ok",
            title="Within your doctor's limit",
            action=f"Your limit is {limit}. Keep going.",
        )
    if systolic >= 140 or diastolic >= 90:
        return ReadingAdvice(
            level="high",
            title="High",
            action="One high number can happen. Rest and measure again. Tell your doctor if it "
            "stays high.",
            source=HEART_ASSOCIATION,
        )
    if systolic >= 120 or diastolic >= 80:
        return ReadingAdvice(
            level="watch",
            title="A little above normal",
            action="Keep measuring at the same time each day, and show your doctor.",
            source=HEART_ASSOCIATION,
        )
    return ReadingAdvice(
        level="ok",
        title="In the normal range",
        action="Keep going. If you feel faint or unwell, call your doctor.",
        source=HEART_ASSOCIATION,
    )


def advise_sugar(sugar: int, moment: SugarMoment | None, profile: PatientProfile) -> ReadingAdvice:
    if sugar < max(70, profile.sugar_low_limit or 0):
        return ReadingAdvice(
            level="low",
            title="Low sugar",
            action=(
                "Take half a cup of juice or 1 tablespoon of sugar or honey now. Measure again "
                "after 15 minutes. If the person cannot swallow or will not wake up, give no "
                "food and call 112."
            ),
            source=DIABETES_ASSOCIATION,
        )
    if profile.sugar_high_limit is not None:
        if sugar > profile.sugar_high_limit:
            return ReadingAdvice(
                level="high",
                title="Above your doctor's limit",
                action=f"Your limit is {profile.sugar_high_limit}. Tell your doctor today.",
            )
        return ReadingAdvice(
            level="ok",
            title="Within your doctor's limit",
            action=f"Your limit is {profile.sugar_high_limit}. Keep going.",
        )
    typical_top = 130 if moment is SugarMoment.BEFORE_FOOD else 179
    when = {
        SugarMoment.BEFORE_FOOD: "before food is 80 to 130",
        SugarMoment.AFTER_FOOD: "2 hours after food is under 180",
    }.get(moment, "is under 180 at most times of day")
    if sugar > typical_top:
        return ReadingAdvice(
            level="high",
            title="Above the usual target",
            action=f"The usual target {when}. Tell your doctor if it keeps happening.",
            source=CDC_SUGAR,
        )
    return ReadingAdvice(
        level="ok",
        title="On target",
        action=f"The usual target {when}. Your doctor may choose another for you.",
        source=CDC_SUGAR,
    )


def advise_wound(signs: list[str]) -> ReadingAdvice | None:
    if not signs:
        return None
    return ReadingAdvice(
        level="urgent",
        title="Call your clinic today",
        action=(
            "These can be signs of infection: "
            f"{', '.join(WOUND_SIGNS[sign].lower() for sign in signs)}. "
            "We have told your doctor and family on the app, but please call as well."
        ),
        source=WOUND_SOURCE,
    )
