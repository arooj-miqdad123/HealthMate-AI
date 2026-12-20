"""Agent 2: Urgency Assessment Agent.

Performs transparent, explainable, rule-based urgency classification so
patient safety always takes priority over LLM-generated guidance.

Includes:
- Expanded emergency & consultation SafetyRule sets
- Clause-scoped negation and past-history handling
- Context-aware fever temperature detection (avoids BP/pulse false positives)
- Word-number and hours/minutes duration parsing
- Conservative fuzzy typo matching via rapidfuzz (exact regex always runs first)
- Infant (age 0 / newborn) and elderly (age >= 65) cautions
- Conservative gibberish/unclear symptom detection
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from agents.patient_agent import PatientRecord
from utils.config import EMERGENCY_LIMITATION_NOTE

try:
    from rapidfuzz import fuzz as _rapidfuzz
except ImportError:  # pragma: no cover - optional fallback if rapidfuzz missing
    _rapidfuzz = None  # type: ignore[assignment]

EMERGENCY = "EMERGENCY"
NEEDS_MEDICAL_CONSULTATION = "NEEDS MEDICAL CONSULTATION"
GENERAL_GUIDANCE = "GENERAL GUIDANCE"


@dataclass(frozen=True)
class SafetyRule:
    """A single transparent rule evaluated by the Urgency Assessment Agent."""

    rule_id: str
    category: str
    label: str
    patterns: tuple[str, ...]
    explanation: str


# Explicit high-priority warning signs. Any single match triggers EMERGENCY.
EMERGENCY_RULES: tuple[SafetyRule, ...] = (
    SafetyRule(
        rule_id="EMG_BREATHING",
        category=EMERGENCY,
        label="Severe difficulty breathing",
        patterns=(
            r"\bsevere(?:ly)?\s+(?:difficulty|trouble)\s+breathing\b",
            r"\b(?:difficulty|trouble|struggling)\s+breathing\b",
            r"\bcan(?:'t|not)\s+breathe?\b",
            r"\bgasping\s+for\s+air\b",
            r"\bsevere\s+shortness\s+of\s+breath\b",
            r"\bshortness\s+of\s+breath\s+at\s+rest\b",
            r"\bchoking\b",
            r"\bturning\s+blue\b",
            r"\bblue\s+lips\b",
            r"\bbreathless(?:ness)?\b",
        ),
        explanation=(
            "Reported breathing difficulty can indicate a serious airway, lung, "
            "or heart emergency requiring immediate medical evaluation."
        ),
    ),
    SafetyRule(
        rule_id="EMG_CHEST_PAIN",
        category=EMERGENCY,
        label="Chest pain or heart attack warning signs",
        patterns=(
            r"\bchest\s+pain\b",
            r"\bchest\s+pressure\b",
            r"\bchest\s+tightness\b",
            r"\bcrushing\s+chest\b",
            r"\bpain\s+in\s+(?:my\s+|the\s+)?chest\b",
            r"\bpressure\s+in\s+(?:my\s+|the\s+)?chest\b",
            r"\bheart\s+attack\b",
            r"\bchest\s+(?:pain|pressure|tightness).{0,40}\b(?:arm|jaw|back|shoulder|neck|cold\s+sweat)\b",
            r"\bradiat(?:ing|es)\s+to\s+(?:my\s+|the\s+)?(?:left\s+|right\s+)?(?:arm|jaw)\b",
        ),
        explanation=(
            "Chest pain, pressure, tightness, or pain radiating to the arm or jaw "
            "can be a warning sign of a serious cardiac or respiratory emergency."
        ),
    ),
    SafetyRule(
        rule_id="EMG_SELF_HARM",
        category=EMERGENCY,
        label="Thoughts of self-harm or suicide",
        patterns=(
            r"\bsuicid(?:e|al)\b",
            r"\bkill\s+myself\b",
            r"\bend\s+my\s+life\b",
            r"\bwant\s+to\s+die\b",
            r"\bself[\s\-]?harm\b",
            r"\bhurt(?:ing)?\s+myself\b",
            r"\bharm(?:ing)?\s+myself\b",
            r"\bno\s+reason\s+to\s+live\b",
        ),
        explanation=(
            "Thoughts of self-harm or suicide require immediate human support "
            "and urgent emergency care. You do not have to face this alone."
        ),
    ),
    SafetyRule(
        rule_id="EMG_OVERDOSE",
        category=EMERGENCY,
        label="Possible overdose or poisoning",
        patterns=(
            r"\boverdos(?:e|ed|ing)\b",
            r"\btook\s+too\s+many\s+(?:pills|tablets|capsules|medicines?|meds|drugs?)\b",
            r"\bswallowed\s+(?:a\s+)?(?:poison|chemical|kerosene|bleach|acid|pesticide|detergent|cleaning\s+liquid|pills)\b",
            r"\bdrank\s+(?:a\s+)?(?:poison|chemical|kerosene|bleach|acid|pesticide|detergent)\b",
            r"\bpoison(?:ing|ed)\b",
            r"\baccidental\s+ingestion\b",
        ),
        explanation=(
            "Suspected overdose or poisoning can become life-threatening rapidly "
            "and requires immediate emergency medical attention."
        ),
    ),
    SafetyRule(
        rule_id="EMG_SEIZURE",
        category=EMERGENCY,
        label="Seizure, convulsions, or fits",
        patterns=(
            r"\bseizures?\b",
            r"\bconvulsions?\b",
            r"\bfits\b",
            r"\bshaking\s+uncontrollably\b",
            r"\buncontrollable\s+shaking\b",
            r"\bepileptic\s+fit\b",
        ),
        explanation=(
            "Active seizures, convulsions, or uncontrollable shaking can indicate "
            "a serious neurological or medical emergency."
        ),
    ),
    SafetyRule(
        rule_id="EMG_UNCONSCIOUS",
        category=EMERGENCY,
        label="Unconsciousness or inability to wake",
        patterns=(
            r"\bunconscious(?:ness)?\b",
            r"\bunresponsive\b",
            r"\b(?:inability|unable|cannot|can't)\s+to\s+wake\b",
            r"\bwon(?:'t|not)\s+wake\b",
            r"\bnot\s+waking\s+up\b",
            r"\bpassed\s+out\b",
            r"\bloss\s+of\s+consciousness\b",
        ),
        explanation=(
            "Unconsciousness, unresponsiveness, or difficulty waking up is a "
            "critical warning sign that requires emergency services immediately."
        ),
    ),
    SafetyRule(
        rule_id="EMG_BLEEDING",
        category=EMERGENCY,
        label="Severe uncontrolled bleeding",
        patterns=(
            r"\bsevere\s+(?:uncontrolled\s+)?bleeding\b",
            r"\buncontrolled\s+bleeding\b",
            r"\bheavy\s+bleeding\b",
            r"\bbleeding\s+(?:won't|will\s+not|doesn't)\s+stop\b",
        ),
        explanation=(
            "Severe or uncontrolled bleeding can become life-threatening quickly "
            "and requires immediate emergency care."
        ),
    ),
    SafetyRule(
        rule_id="EMG_GI_BLEED",
        category=EMERGENCY,
        label="Blood in vomit or black tarry stools",
        patterns=(
            r"\bvomit(?:ing)?\s+blood\b",
            r"\bblood\s+in\s+vomit\b",
            r"\bbloody\s+vomit\b",
            r"\bcoughing\s+up\s+blood\b",
            r"\bblack\s+tarry\s+stools?\b",
            r"\btarry\s+stools?\b",
            r"\bmelena\b",
        ),
        explanation=(
            "Vomiting or coughing up blood, or passing black tarry stools, can "
            "signal serious internal bleeding requiring immediate emergency care."
        ),
    ),
    SafetyRule(
        rule_id="EMG_STROKE",
        category=EMERGENCY,
        label="Possible sudden signs of stroke",
        patterns=(
            r"\bfac(?:e|ial)\s+droop(?:ing)?\b",
            r"\barm\s+weakness\b",
            r"\bspeech\s+difficulty\b",
            r"\bslurred\s+speech\b",
            r"\btrouble\s+speaking\b",
            r"\bcannot\s+speak\b",
            r"\bcan't\s+speak\b",
            r"\bsudden\s+numbness\b",
            r"\bsudden\s+weakness\b",
            r"\bsigns\s+of\s+(?:a\s+)?stroke\b",
            r"\bstroke\b",
        ),
        explanation=(
            "Sudden facial drooping, arm weakness, speech difficulty, or sudden "
            "numbness are potential stroke warning signs requiring urgent emergency care."
        ),
    ),
    SafetyRule(
        rule_id="EMG_ALLERGY",
        category=EMERGENCY,
        label="Severe allergic reaction or throat swelling",
        patterns=(
            r"\bsevere\s+allergic\s+reaction\b",
            r"\banaphylaxis\b",
            r"\banaphylactic\b",
            r"\bswelling\s+of\s+(?:the\s+)?throat\b",
            r"\bthroat\s+swelling\b",
            r"\bswollen\s+throat\b",
            r"\bswelling\s+of\s+(?:the\s+)?tongue\b",
            r"\btongue\s+swelling\b",
            r"\bswollen\s+tongue\b",
            r"\bthroat\s+closing\b",
        ),
        explanation=(
            "A severe allergic reaction or swelling of the throat or tongue can "
            "block breathing and requires immediate emergency medical attention."
        ),
    ),
    SafetyRule(
        rule_id="EMG_BURN",
        category=EMERGENCY,
        label="Severe or chemical/electrical burn",
        patterns=(
            r"\bsevere\s+burns?\b",
            r"\bmajor\s+burns?\b",
            r"\blarge\s+burns?\b",
            r"\bthird[\s\-]?degree\s+burns?\b",
            r"\bchemical\s+burns?\b",
            r"\belectrical\s+burns?\b",
            r"\bburned\s+badly\b",
        ),
        explanation=(
            "Severe, large, chemical, or electrical burns require immediate "
            "emergency assessment and care."
        ),
    ),
    SafetyRule(
        rule_id="EMG_BITE",
        category=EMERGENCY,
        label="Snake bite or serious venomous bite",
        patterns=(
            r"\bsnake\s*bites?\b",
            r"\bbitten\s+by\s+(?:a\s+)?snake\b",
            r"\bscorpion\s+(?:sting|bite)\b",
        ),
        explanation=(
            "A snake bite or serious venomous bite can cause rapid life-threatening "
            "effects and requires immediate emergency care."
        ),
    ),
    SafetyRule(
        rule_id="EMG_SUDDEN_HEADACHE",
        category=EMERGENCY,
        label="Sudden severe or thunderclap headache",
        patterns=(
            r"\bworst\s+headache(?:\s+of\s+my\s+life)?\b",
            r"\bthunderclap\s+headache\b",
            r"\bsudden\s+severe\s+headache\b",
            r"\bsudden\s+explosive\s+headache\b",
        ),
        explanation=(
            "A sudden, extreme headache described as the worst headache of your life "
            "needs immediate emergency medical evaluation."
        ),
    ),
    SafetyRule(
        rule_id="EMG_VISION",
        category=EMERGENCY,
        label="Sudden loss of vision",
        patterns=(
            r"\bsudden\s+vision\s+loss\b",
            r"\bsudden\s+loss\s+of\s+vision\b",
            r"\blost\s+(?:my\s+)?vision\s+suddenly\b",
            r"\bsudden\s+blindness\b",
            r"\bsuddenly\s+blind\b",
            r"\bcan(?:'t|not)\s+see\s+suddenly\b",
        ),
        explanation=(
            "Sudden loss of vision can signal a serious eye, vascular, or "
            "neurological emergency requiring immediate urgent care."
        ),
    ),
)

# Canonical emergency phrases for conservative rapidfuzz typo matching.
# Exact regex matching always runs BEFORE fuzzy matching.
_FUZZY_EMERGENCY_TARGETS: tuple[tuple[str, str, str], ...] = (
    ("chest pain", "EMG_CHEST_PAIN", "Chest pain or heart attack warning signs"),
    ("chest pressure", "EMG_CHEST_PAIN", "Chest pain or heart attack warning signs"),
    ("heart attack", "EMG_CHEST_PAIN", "Chest pain or heart attack warning signs"),
    ("cant breathe", "EMG_BREATHING", "Severe difficulty breathing"),
    ("cannot breathe", "EMG_BREATHING", "Severe difficulty breathing"),
    ("difficulty breathing", "EMG_BREATHING", "Severe difficulty breathing"),
    ("shortness of breath", "EMG_BREATHING", "Severe difficulty breathing"),
    ("unconscious", "EMG_UNCONSCIOUS", "Unconsciousness or inability to wake"),
    ("unresponsive", "EMG_UNCONSCIOUS", "Unconsciousness or inability to wake"),
    ("seizure", "EMG_SEIZURE", "Seizure, convulsions, or fits"),
    ("convulsions", "EMG_SEIZURE", "Seizure, convulsions, or fits"),
    ("overdose", "EMG_OVERDOSE", "Possible overdose or poisoning"),
    ("suicide", "EMG_SELF_HARM", "Thoughts of self-harm or suicide"),
    ("kill myself", "EMG_SELF_HARM", "Thoughts of self-harm or suicide"),
    ("anaphylaxis", "EMG_ALLERGY", "Severe allergic reaction or throat swelling"),
    ("throat swelling", "EMG_ALLERGY", "Severe allergic reaction or throat swelling"),
    ("facial drooping", "EMG_STROKE", "Possible sudden signs of stroke"),
    ("slurred speech", "EMG_STROKE", "Possible sudden signs of stroke"),
)

# Rules indicating a person should consult a qualified healthcare professional.
CONSULTATION_RULES: tuple[SafetyRule, ...] = (
    SafetyRule(
        rule_id="CON_PERSISTENT_FEVER",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Persistent or high fever",
        patterns=(
            r"\bpersistent\s+fever\b",
            r"\bhigh\s+fever\b",
            r"\bprolonged\s+fever\b",
            r"\bongoing\s+fever\b",
            r"\bvery\s+high\s+temperature\b",
            # Temperature numbers ONLY when attached to a temperature/fever context:
            r"\b(?:temp(?:erature)?|fever)\s*(?:is|of|:|=)?\s*(?:10[3-9]|11\d)(?:\.\d)?\s*(?:°?\s*f|degrees?)?\b",
            r"\b(?:10[3-9]|11\d)(?:\.\d)?\s*(?:°\s*f|°f|\bf\b|fahrenheit|degrees?\s*(?:f|fahrenheit)?)\b",
            r"\b(?:temp(?:erature)?|fever)\s*(?:is|of|:|=)?\s*(?:39|40|41|42)(?:\.\d)?\s*(?:°?\s*c|degrees?)?\b",
            r"\b(?:39|40|41|42)(?:\.\d)?\s*(?:°\s*c|°c|\bc\b|celsius|degrees?\s*(?:c|celsius)?)\b",
        ),
        explanation=(
            "A persistent or high fever should be evaluated by a healthcare "
            "professional to identify the underlying cause."
        ),
    ),
    SafetyRule(
        rule_id="CON_SEVERE_ABDOMINAL",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Severe abdominal pain",
        patterns=(
            r"\bsevere\s+(?:abdominal|stomach|belly)\s+pain\b",
            r"\bintense\s+(?:abdominal|stomach|belly)\s+pain\b",
            r"\bsharp\s+(?:abdominal|stomach)\s+pain\b",
        ),
        explanation=(
            "Severe abdominal or stomach pain requires prompt evaluation by a "
            "qualified healthcare professional."
        ),
    ),
    SafetyRule(
        rule_id="CON_SEVERE_PAIN",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Severe or worsening pain",
        patterns=(
            r"\bsevere\s+(?:pain|headache|back\s+pain)\b",
            r"\bworsening\s+(?:pain|symptoms|fever|cough)\b",
            r"\bgetting\s+worse\b",
            r"\bintense\s+pain\b",
            r"\bstiff\s+neck\b",
        ),
        explanation=(
            "Severe, intense, or worsening symptoms warrant prompt evaluation "
            "by a qualified healthcare professional."
        ),
    ),
    SafetyRule(
        rule_id="CON_PERSISTENT_SYMPTOMS",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Persistent or recurring symptoms",
        patterns=(
            r"\bpersistent\s+(?:cough|vomiting|diarrhea|nausea|headache|pain|dizziness|rash)\b",
            r"\bprolonged\s+(?:diarrhea|vomiting)\b",
            r"\brepeated\s+vomiting\b",
            r"\bunable\s+to\s+keep\s+fluids\b",
            r"\bsigns\s+of\s+dehydration\b",
            r"\bdehydration\b",
            r"\bconfusion\b",
            r"\bfainting\b",
            r"\bpersistent\s+dizziness\b",
        ),
        explanation=(
            "Persistent or concerning symptoms should be assessed by a "
            "qualified healthcare professional."
        ),
    ),
    SafetyRule(
        rule_id="CON_INFECTION_SIGNS",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Possible infection or systemic signs",
        patterns=(
            r"\bfever\s+with\s+rash\b",
            r"\bpainful\s+urination\b",
            r"\bburning\s+urination\b",
            r"\bear\s+pain\b",
            r"\bblood\s+in\s+(?:urine|stool|phlegm|sputum)\b",
            r"\bswelling\s+and\s+redness\b",
            r"\binfected\s+wound\b",
            r"\bpus\b",
        ),
        explanation=(
            "These symptoms may require professional medical assessment and "
            "targeted evaluation."
        ),
    ),
    SafetyRule(
        rule_id="CON_MILD_FEVER",
        category=NEEDS_MEDICAL_CONSULTATION,
        label="Fever reported (monitor closely / consult if persistent)",
        patterns=(r"\bfever\b",),
        explanation=(
            "A reported fever should be monitored carefully; consult a "
            "healthcare professional if it lasts more than a couple of days, "
            "becomes high, or is accompanied by other concerning symptoms."
        ),
    ),
)

# Clause splitters so negation only applies inside the same clause.
_CLAUSE_SPLIT_RE = re.compile(
    r"[.;\n]+|\b(?:but|however|though|although|except)\b",
    flags=re.IGNORECASE,
)

# Negation markers that negate symptoms appearing later in the same clause.
_NEGATION_MARKER_RE = re.compile(
    r"\b(?:no\s+history\s+of|no\s+signs\s+of|not\s+experiencing|not\s+having|"
    r"negative\s+for|ruled\s+out|free\s+of|denies|denied|never(?:\s+had)?|"
    r"without|no|not)\b",
    flags=re.IGNORECASE,
)

# Past-history markers (non-acute historical events).
_HISTORY_MARKER_RE = re.compile(
    r"\b(?:history\s+of|past\s+history\s+of|family\s+history\s+of|"
    r"previous(?:ly)?|prior|formerly\s+had|used\s+to\s+have|"
    r"\d+\s*(?:years?|months?)\s+ago)\b",
    flags=re.IGNORECASE,
)

_ACUTE_ONSET_RE = re.compile(
    r"\b(?:started|began|onset|since\s+today|just\s+now|right\s+now|currently|"
    r"today|this\s+morning|tonight|\d+\s*(?:minutes?|mins?|hours?|hrs?)\s+ago)\b",
    flags=re.IGNORECASE,
)

_WORD_NUMBERS: dict[str, int] = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "couple": 2,
    "three": 3,
    "few": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

# Common English / healthcare vocabulary used conservatively to detect gibberish.
_RECOGNIZABLE_WORDS: set[str] = {
    "a", "an", "and", "the", "of", "in", "on", "at", "to", "for", "with", "no", "not",
    "my", "i", "am", "is", "are", "was", "have", "has", "had", "feel", "feeling", "felt",
    "very", "mild", "severe", "bad", "low", "high", "since", "last", "days", "day",
    "pain", "ache", "aching", "sore", "hurt", "hurts", "hurting", "burning", "cramp",
    "cramps", "cramping", "sharp", "dull", "pressure", "tightness", "swelling", "swollen",
    "head", "headache", "migraine", "throat", "neck", "ear", "ears", "eye", "eyes",
    "nose", "runny", "stuffy", "blocked", "sinus", "mouth", "tooth", "teeth", "jaw",
    "gum", "tongue", "chest", "heart", "lung", "lungs", "back", "arm", "arms", "leg",
    "legs", "knee", "knees", "ankle", "foot", "feet", "hand", "hands", "finger",
    "shoulder", "hip", "joint", "joints", "muscle", "muscles", "body", "stomach",
    "belly", "abdomen", "abdominal", "skin", "face", "lip", "lips", "scalp",
    "fever", "chills", "cold", "flu", "cough", "coughing", "sneeze", "sneezing",
    "breath", "breathe", "breathing", "breathless", "shortness", "wheezing", "asthma",
    "nausea", "nauseous", "vomit", "vomiting", "diarrhea", "loose", "stool", "stools",
    "constipation", "bloating", "gas", "acid", "reflux", "heartburn", "indigestion",
    "tired", "tiredness", "fatigue", "weak", "weakness", "drowsy", "drowsiness",
    "sleepy", "insomnia", "dizzy", "dizziness", "vertigo", "faint", "fainting",
    "confusion", "confused", "shaking", "shaky", "sweat", "sweating", "sweaty",
    "rash", "itch", "itchy", "itching", "hives", "eczema", "blister", "blisters",
    "bruise", "cut", "wound", "burn", "burns", "bite", "sting", "bleeding", "blood",
    "urine", "urination", "pee", "peeing", "period", "pregnant", "pregnancy",
    "vision", "blurry", "blind", "ringing", "tinnitus", "numb", "numbness", "tingling",
    "seizure", "convulsion", "convulsions", "fit", "fits", "overdose", "poison",
    "pills", "medicine", "suicide", "suicidal", "kill", "myself", "die", "self",
    "harm", "anxiety", "stress", "panic", "depressed", "sad", "allergy", "allergic",
    "dehydration", "thirsty", "dry", "appetite", "weight", "hiccups", "spasm",
    "earache", "toothache", "backache", "stomachache", "sciatica", "infection",
    "ulcer", "lump", "bump", "discharge", "cracked", "red", "redness", "pale", "blue",
    "yellow", "jaundice", "diabetes", "diabetic", "sugar", "injury", "fall", "sprain",
    "strain", "fracture", "broken", "stroke", "drooping", "slurred", "speech",
    "unconscious", "unresponsive", "choking", "cant", "cannot", "pian", "breath",
    "shortnes", "unconcious", "headach", "fevr", "stomac", "vomitng",
    "uncontrollably", "shaking", "sweating", "months", "month", "weeks", "week",
    "years", "year", "hours", "hour", "minutes", "minute", "took", "too", "many",
    "left", "right", "after", "before", "started", "today", "yesterday", "night",
    "morning", "evening", "water", "fluid", "fluids", "eat", "eating", "sleep",
    "walking", "sitting", "standing", "rest", "help", "urgent", "emergency",
    "hard", "trouble", "difficulty", "cannot", "unable", "lost", "sudden", "suddenly",
    "light", "sensitivity", "stiff", "black", "tarry", "snake", "dog", "animal",
    "want", "end", "life", "hurt", "worst", "thunderclap", "dengue", "malaria",
    "typhoid", "persistent", "frequent", "often", "always", "never", "sometimes",
}


@dataclass
class UrgencyResult:
    """Structured output produced by the Urgency Assessment Agent."""

    category: str
    explanation: str
    recommended_action: str
    triggered_rules: list[dict[str, str]] = field(default_factory=list)
    warning_signs: list[str] = field(default_factory=list)
    disclaimer_note: str = EMERGENCY_LIMITATION_NOTE

    @property
    def is_emergency(self) -> bool:
        """Return True if the case triggered an emergency warning rule."""
        return self.category == EMERGENCY

    def to_dict(self) -> dict[str, Any]:
        """Return a dictionary representation of the urgency assessment."""
        return {
            "category": self.category,
            "is_emergency": self.is_emergency,
            "explanation": self.explanation,
            "recommended_action": self.recommended_action,
            "warning_signs": list(self.warning_signs),
            "triggered_rules": list(self.triggered_rules),
            "disclaimer_note": self.disclaimer_note,
        }


class UrgencyAssessmentAgent:
    """Evaluates structured patient information using transparent safety rules."""

    name: str = "Urgency Assessment Agent"
    role: str = "Classifies urgency with explainable rule-based safety checks."

    def __init__(
        self,
        emergency_rules: tuple[SafetyRule, ...] = EMERGENCY_RULES,
        consultation_rules: tuple[SafetyRule, ...] = CONSULTATION_RULES,
    ) -> None:
        self.emergency_rules = emergency_rules
        self.consultation_rules = consultation_rules

    @staticmethod
    def is_meaningless_symptoms(symptoms: list[str]) -> bool:
        """Conservatively detect clearly meaningless/gibberish symptom input."""
        raw = " ".join(symptoms).strip().lower()
        if not raw:
            return True
        tokens = re.findall(r"[a-z]+", raw)
        if not tokens:
            return True

        # Recognize exact known words or close fuzzy match to known health words.
        for tok in tokens:
            if tok in _RECOGNIZABLE_WORDS:
                return False
            if len(tok) >= 4 and _rapidfuzz is not None:
                for ref in _RECOGNIZABLE_WORDS:
                    if len(ref) >= 4 and abs(len(tok) - len(ref)) <= 2:
                        if _rapidfuzz.ratio(tok, ref) >= 85:
                            return False

        # Conservative vowel/structure guard: if there's any normal-looking word
        # with vowels that isn't a classic keyboard mash, don't block it.
        keyboard_mash = re.compile(
            r"(?:asdf|qwer|zxcv|hjkl|yuio|bnm|fghj|dfgh|jkl|xxxx|zzzz|aaaa|bbbb|cccc|dddd)"
        )
        all_mash_or_short = True
        for tok in tokens:
            vowels = sum(1 for c in tok if c in "aeiouy")
            if len(tok) >= 4 and vowels >= 1 and not keyboard_mash.search(tok):
                # Reject repeated-character junk like "ababa" or "xxxaa"
                if len(set(tok)) >= 3:
                    all_mash_or_short = False
                    break
        return all_mash_or_short

    def assess(self, patient: PatientRecord) -> UrgencyResult:
        """Classify patient urgency as EMERGENCY, NEEDS MEDICAL CONSULTATION, or GENERAL GUIDANCE."""
        if not patient.valid:
            raise ValueError("Cannot assess urgency for an invalid PatientRecord.")

        combined_text = self._build_searchable_text(patient)
        duration_text = patient.duration.lower()
        clauses = self._split_clauses(combined_text)

        # Separate active (non-negated, non-history) text from history clauses
        active_clauses: list[str] = []
        history_clauses: list[str] = []
        for clause in clauses:
            if self._is_history_clause(clause) and not _ACUTE_ONSET_RE.search(clause):
                history_clauses.append(clause)
            else:
                active_clauses.append(clause)

        # Priority 1a: Exact regex emergency matches on active non-negated text.
        emergency_matches = self._evaluate_rules_on_clauses(
            self.emergency_rules, active_clauses
        )

        # Priority 1b: Combined-context emergency rules (multi-symptom pairs + newborn).
        active_non_negated_text = " ; ".join(
            self._strip_negated_segments(c) for c in active_clauses
        )
        combo_emg = self._evaluate_emergency_combos(patient.age, active_non_negated_text)
        emergency_matches.extend(combo_emg)

        # Priority 1c: Conservative fuzzy typo matching (exact regex already ran first).
        if not emergency_matches:
            fuzzy_matches = self._evaluate_fuzzy_emergency(active_clauses)
            emergency_matches.extend(fuzzy_matches)

        if emergency_matches:
            deduped = self._dedupe_matches(emergency_matches)
            warning_signs = [m["label"] for m in deduped]
            reasons = " ".join(m["reason"] for m in deduped)
            return UrgencyResult(
                category=EMERGENCY,
                explanation=(
                    f"Potential emergency warning sign(s) detected: {', '.join(warning_signs)}. "
                    f"{reasons}"
                ),
                recommended_action=(
                    "Contact local emergency services or go to the nearest emergency "
                    "department immediately. Do not wait before seeking urgent medical care."
                ),
                triggered_rules=deduped,
                warning_signs=warning_signs,
            )

        # Priority 2: Medical consultation rules.
        consultation_matches = self._evaluate_rules_on_clauses(
            self.consultation_rules, active_clauses
        )

        # Past history of serious condition -> consultation caution (NOT emergency).
        history_note = self._check_past_history_caution(history_clauses)
        if history_note:
            consultation_matches.append(history_note)

        # Combined consultation rules (dengue-like, fever+confusion).
        consultation_matches.extend(
            self._evaluate_consultation_combos(active_non_negated_text)
        )

        # Prolonged duration (supports word numbers, excludes hours/minutes).
        duration_flag = self._check_prolonged_duration(duration_text)
        if duration_flag:
            consultation_matches.append(duration_flag)

        # Age cautions (age 0 urgent same-day fever, age <= 2 fever, age >= 65 fever).
        age_flag = self._check_age_caution(patient.age, active_non_negated_text)
        if age_flag:
            consultation_matches.append(age_flag)

        # Deduplicate & remove redundant MILD_FEVER when a more specific fever rule fired.
        matched_ids = {m["id"] for m in consultation_matches}
        if (
            {"CON_PERSISTENT_FEVER", "CON_AGE_INFANT_FEVER", "CON_AGE_ELDERLY_FEVER", "CON_FEVER_CONFUSION", "CON_DENGUE_LIKE"}
            & matched_ids
            and "CON_MILD_FEVER" in matched_ids
        ):
            consultation_matches = [
                m for m in consultation_matches if m["id"] != "CON_MILD_FEVER"
            ]

        if consultation_matches:
            deduped = self._dedupe_matches(consultation_matches)
            warning_signs = [m["label"] for m in deduped]
            reasons = " ".join(m["reason"] for m in deduped)
            if any(m["id"] == "CON_AGE_INFANT_URGENT" for m in deduped):
                action = (
                    "Seek urgent same-day medical evaluation from a pediatrician or "
                    "healthcare facility for this infant. Go to emergency care immediately "
                    "if the baby becomes drowsy, refuses feeds, or has breathing trouble."
                )
            else:
                action = (
                    "Schedule an appointment or consult a qualified healthcare professional "
                    "for a proper evaluation. Seek immediate emergency care if symptoms worsen "
                    "suddenly or new warning signs appear."
                )
            return UrgencyResult(
                category=NEEDS_MEDICAL_CONSULTATION,
                explanation=(
                    f"No listed emergency warning signs were matched, but the following "
                    f"factor(s) suggest professional medical evaluation: {', '.join(warning_signs)}. "
                    f"{reasons}"
                ),
                recommended_action=action,
                triggered_rules=deduped,
                warning_signs=warning_signs,
            )

        # Priority 3: General educational guidance.
        return UrgencyResult(
            category=GENERAL_GUIDANCE,
            explanation=(
                "The reported symptoms and duration did not match any emergency or "
                "specific medical-consultation rules in this assessment."
            ),
            recommended_action=(
                "Review general self-care guidance below and monitor your symptoms. "
                "Consult a qualified healthcare professional if symptoms worsen, persist, "
                "or cause concern."
            ),
            triggered_rules=[],
            warning_signs=[],
        )

    @staticmethod
    def _build_searchable_text(patient: PatientRecord) -> str:
        """Combine reported symptoms and additional notes for rule matching."""
        parts = list(patient.symptoms)
        if patient.additional_information:
            parts.append(patient.additional_information)
        return " ; ".join(parts).lower()

    @staticmethod
    def _split_clauses(text: str) -> list[str]:
        parts = _CLAUSE_SPLIT_RE.split(text)
        return [p.strip() for p in parts if p.strip()]

    @staticmethod
    def _is_history_clause(clause: str) -> bool:
        return bool(_HISTORY_MARKER_RE.search(clause))

    @staticmethod
    def _strip_negated_segments(clause: str) -> str:
        """Remove text following a negation marker inside the same clause.

        Handles lists like 'no fever or chest pain' and 'never had chest pain'
        while preserving positive text before the negation marker.
        """
        match = _NEGATION_MARKER_RE.search(clause)
        if not match:
            return clause
        return clause[: match.start()].strip()

    def _evaluate_rules_on_clauses(
        self, rules: tuple[SafetyRule, ...], clauses: list[str]
    ) -> list[dict[str, str]]:
        matches: list[dict[str, str]] = []
        for rule in rules:
            for clause in clauses:
                positive_text = self._strip_negated_segments(clause)
                if not positive_text:
                    continue
                for pattern in rule.patterns:
                    m = re.search(pattern, positive_text, flags=re.IGNORECASE)
                    if m:
                        matches.append(
                            {
                                "id": rule.rule_id,
                                "label": rule.label,
                                "matched_text": m.group(0),
                                "reason": rule.explanation,
                            }
                        )
                        break
                else:
                    continue
                break
        return matches

    def _evaluate_fuzzy_emergency(self, clauses: list[str]) -> list[dict[str, str]]:
        """Run conservative rapidfuzz matching on word n-grams inside positive text."""
        if _rapidfuzz is None:
            return []
        matches: list[dict[str, str]] = []
        for clause in clauses:
            positive = self._strip_negated_segments(clause)
            words = re.findall(r"[a-z']+", positive.lower())
            if not words:
                continue
            ngrams: list[str] = []
            for n in (1, 2, 3):
                for i in range(len(words) - n + 1):
                    cand = " ".join(words[i : i + n]).replace("'", "")
                    if len(cand) >= 5:
                        ngrams.append(cand)
            for target, rule_id, label in _FUZZY_EMERGENCY_TARGETS:
                target_n = len(target.split())
                threshold = 88 if len(target) <= 8 else 86
                for ng in ngrams:
                    if abs(len(ng.split()) - target_n) > 0:
                        continue
                    if abs(len(ng) - len(target)) > 3:
                        continue
                    score = _rapidfuzz.ratio(ng, target)
                    if score >= threshold:
                        matches.append(
                            {
                                "id": rule_id,
                                "label": label,
                                "matched_text": ng,
                                "reason": (
                                    f"Reported wording closely matches a potential emergency "
                                    f"warning sign ({label.lower()})."
                                ),
                            }
                        )
                        return matches
        return matches

    @staticmethod
    def _evaluate_emergency_combos(age: int | None, text: str) -> list[dict[str, str]]:
        matches: list[dict[str, str]] = []
        has = lambda pat: bool(re.search(pat, text, flags=re.IGNORECASE))

        # Head injury + red-flag symptoms
        if has(r"\bhead\s+(?:injury|trauma|hit|bump)\b") and has(
            r"\b(?:vomit(?:ing)?|drowsy|drowsiness|confus(?:ed|ion)|unconscious|slurred|bleeding|faint(?:ed|ing)?)\b"
        ):
            matches.append(
                {
                    "id": "EMG_HEAD_INJURY",
                    "label": "Head injury with warning signs",
                    "matched_text": "head injury with vomiting/drowsiness",
                    "reason": (
                        "A head injury accompanied by vomiting, drowsiness, confusion, "
                        "or bleeding can indicate serious brain injury requiring emergency care."
                    ),
                }
            )

        # Diabetic / low blood sugar + confusion/shaking/sweating
        if has(r"\b(?:diabet(?:ic|es)|low\s+blood\s+sugar|hypoglycemi(?:a|c))\b") and has(
            r"\b(?:confus(?:ed|ion)|shak(?:ing|y)|sweat(?:ing|y)|drowsy|faint(?:ing|ed)?|pass(?:ed|ing)\s+out)\b"
        ):
            matches.append(
                {
                    "id": "EMG_HYPOGLYCEMIA",
                    "label": "Possible severe low blood sugar",
                    "matched_text": "diabetic with shaking/sweating/confusion",
                    "reason": (
                        "Sweating, shaking, or confusion in someone with diabetes can "
                        "signal dangerously low blood sugar requiring immediate emergency care."
                    ),
                }
            )

        # Pregnancy + bleeding or severe pain
        if has(r"\b(?:pregnant|pregnancy)\b") and has(
            r"\b(?:bleeding|spotting|severe\s+pain|severe\s+cramp(?:s|ing)?|abdominal\s+pain)\b"
        ):
            matches.append(
                {
                    "id": "EMG_PREGNANCY",
                    "label": "Bleeding or severe pain during pregnancy",
                    "matched_text": "bleeding/severe pain in pregnancy",
                    "reason": (
                        "Vaginal bleeding or severe pain during pregnancy requires "
                        "immediate emergency obstetric evaluation."
                    ),
                }
            )

        # Animal/dog/spider bite + swelling/breathlessness
        if has(r"\b(?:animal|dog|cat|spider|insect|bee|wasp)\s+bites?\b|\bbitten\s+by\b") and has(
            r"\b(?:swelling|breathless|shortness\s+of\s+breath|difficulty\s+breathing|dizzy|vomiting|heavy\s+bleeding)\b"
        ):
            matches.append(
                {
                    "id": "EMG_BITE",
                    "label": "Animal bite with swelling or breathing symptoms",
                    "matched_text": "bite with swelling/breathlessness",
                    "reason": (
                        "A bite accompanied by significant swelling, dizziness, or "
                        "breathing trouble requires immediate emergency medical care."
                    ),
                }
            )

        # Meningitis signs: fever + stiff neck / rash / light sensitivity
        if has(r"\bfever\b") and has(
            r"\b(?:stiff\s+neck|neck\s+stiffness|light\s+sensitivity|sensitivity\s+to\s+light|photophobia|purple\s+rash|non[\s\-]?blanching\s+rash)\b"
        ):
            matches.append(
                {
                    "id": "EMG_MENINGITIS",
                    "label": "Possible meningitis warning signs",
                    "matched_text": "fever with stiff neck/light sensitivity",
                    "reason": (
                        "Fever combined with a stiff neck or sensitivity to light can "
                        "be a warning sign of meningitis requiring immediate emergency care."
                    ),
                }
            )

        # Severe dehydration in a child
        is_child = (age is not None and age <= 12) or has(r"\b(?:child|kid|baby|infant|toddler)\b")
        if is_child and (
            has(r"\bsevere\s+dehydration\b")
            or has(r"\b(?:sunken\s+eyes|no\s+tears|no\s+wet\s+diapers?|not\s+peeing|barely\s+waking|lethargic)\b")
        ):
            matches.append(
                {
                    "id": "EMG_SEVERE_DEHYDRATION_CHILD",
                    "label": "Possible severe dehydration in a child",
                    "matched_text": "child severe dehydration",
                    "reason": (
                        "Severe dehydration in a child can worsen rapidly and requires "
                        "immediate emergency medical evaluation."
                    ),
                }
            )

        # Newborn / young infant (< 3 months) fever -> EMERGENCY
        if age == 0 and has(r"\bfever\b") and has(
            r"\b(?:newborn|neonate|days?\s*old|weeks?\s*old|[12]\s*months?\s*old)\b"
        ):
            matches.append(
                {
                    "id": "EMG_NEWBORN_FEVER",
                    "label": "Fever in a newborn or very young infant",
                    "matched_text": "newborn fever",
                    "reason": (
                        "A fever in a newborn or infant under 3 months old is a medical "
                        "emergency requiring immediate hospital evaluation."
                    ),
                }
            )

        return matches

    @staticmethod
    def _evaluate_consultation_combos(text: str) -> list[dict[str, str]]:
        matches: list[dict[str, str]] = []
        has = lambda pat: bool(re.search(pat, text, flags=re.IGNORECASE))

        if has(r"\bfever\b") and has(r"\b(?:confus(?:ed|ion)|disorient(?:ed|ation))\b"):
            matches.append(
                {
                    "id": "CON_FEVER_CONFUSION",
                    "label": "Fever with confusion",
                    "matched_text": "fever and confusion",
                    "reason": (
                        "Fever accompanied by confusion warrants urgent evaluation "
                        "by a healthcare professional."
                    ),
                }
            )

        if (
            has(r"\bfever\b")
            and has(r"\b(?:body\s+(?:pain|aches?)|muscle\s+(?:pain|aches?)|joint\s+(?:pain|aches?))\b")
            and has(r"\b(?:rash|pain\s+behind\s+(?:the\s+)?eyes|retro[\s\-]?orbital|eye\s+pain)\b")
        ):
            matches.append(
                {
                    "id": "CON_DENGUE_LIKE",
                    "label": "Fever with body pain and rash or eye pain",
                    "matched_text": "fever, body pain, rash/eye pain",
                    "reason": (
                        "Fever combined with body pain and rash or pain behind the eyes "
                        "requires prompt medical evaluation and appropriate testing."
                    ),
                }
            )

        return matches

    @staticmethod
    def _check_past_history_caution(history_clauses: list[str]) -> dict[str, str] | None:
        if not history_clauses:
            return None
        serious_pat = re.compile(
            r"\b(?:stroke|heart\s+attack|seizure|chest\s+pain|anaphylaxis|asthma|diabetes|bleeding)\b",
            flags=re.IGNORECASE,
        )
        for clause in history_clauses:
            m = serious_pat.search(clause)
            if m:
                return {
                    "id": "CON_PAST_HISTORY",
                    "label": f"Reported past/family history ({m.group(0)})",
                    "matched_text": m.group(0),
                    "reason": (
                        "A past or family history of a serious condition is worth "
                        "mentioning during a routine consultation with a healthcare professional."
                    ),
                }
        return None

    @staticmethod
    def _check_prolonged_duration(duration_text: str) -> dict[str, str] | None:
        """Flag symptoms lasting 3+ days, weeks, or months (word or digit numbers).

        Minutes and hours are explicitly NOT treated as prolonged.
        """
        if re.search(r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|a|an|couple|few|several)\s*(?:minutes?|mins?|hours?|hrs?)\b", duration_text):
            return None

        # Explicit numeric days (e.g. "4 days", "3 day").
        day_match = re.search(r"\b(\d+)\s*days?\b", duration_text)
        if day_match and int(day_match.group(1)) >= 3:
            return {
                "id": "CON_PROLONGED_DURATION",
                "label": f"Prolonged symptom duration ({day_match.group(0)})",
                "matched_text": day_match.group(0),
                "reason": (
                    "Symptoms lasting 3 days or longer should generally be discussed "
                    "with a healthcare professional."
                ),
            }

        # Word-number days (e.g. "three days", "few days", "several days").
        word_day_match = re.search(
            r"\b(one|two|three|four|five|six|seven|eight|nine|ten|couple|few|several|many)\s*(?:of\s+)?days?\b",
            duration_text,
        )
        if word_day_match:
            word = word_day_match.group(1)
            if word in {"several", "many"} or _WORD_NUMBERS.get(word, 0) >= 3:
                return {
                    "id": "CON_PROLONGED_DURATION",
                    "label": f"Prolonged symptom duration ({word_day_match.group(0)})",
                    "matched_text": word_day_match.group(0),
                    "reason": (
                        "Symptoms lasting 3 days or longer should generally be discussed "
                        "with a healthcare professional."
                    ),
                }

        # Weeks, months, or "since last week".
        prolonged_match = re.search(
            r"\b(?:(?:\d+|a|an|one|two|three|four|few|several)\s*)?(?:weeks?|months?|over\s+a\s+week|since\s+last\s+week|since\s+last\s+month)\b",
            duration_text,
        )
        if prolonged_match:
            return {
                "id": "CON_PROLONGED_DURATION",
                "label": f"Prolonged symptom duration ({prolonged_match.group(0)})",
                "matched_text": prolonged_match.group(0),
                "reason": (
                    "Ongoing symptoms lasting a week, weeks, or months warrant "
                    "evaluation by a healthcare professional."
                ),
            }

        return None

    @staticmethod
    def _check_age_caution(age: int | None, text: str) -> dict[str, str] | None:
        """Add consultation cautions for infants (age 0 / <=2) and older adults (>=65) with fever."""
        if age is None or not re.search(r"\bfever\b", text, flags=re.IGNORECASE):
            return None
        if age == 0:
            return {
                "id": "CON_AGE_INFANT_URGENT",
                "label": "Fever in an infant (urgent same-day evaluation advised)",
                "matched_text": "age 0 with fever",
                "reason": (
                    "Fever in an infant requires urgent same-day evaluation by a "
                    "pediatrician or healthcare professional."
                ),
            }
        if age <= 2:
            return {
                "id": "CON_AGE_INFANT_FEVER",
                "label": "Fever in a very young child",
                "matched_text": f"age {age} with fever",
                "reason": (
                    "Fever in infants and toddlers should be promptly evaluated "
                    "by a pediatric healthcare professional."
                ),
            }
        if age >= 65:
            return {
                "id": "CON_AGE_ELDERLY_FEVER",
                "label": "Fever in an older adult (age 65+)",
                "matched_text": f"age {age} with fever",
                "reason": (
                    "Fever in adults aged 65 or older carries higher risk of "
                    "complications and should be evaluated promptly by a healthcare professional."
                ),
            }
        return None

    @staticmethod
    def _dedupe_matches(matches: list[dict[str, str]]) -> list[dict[str, str]]:
        seen: set[str] = set()
        result: list[dict[str, str]] = []
        for m in matches:
            rid = m["id"]
            if rid not in seen:
                seen.add(rid)
                result.append(m)
        return result
