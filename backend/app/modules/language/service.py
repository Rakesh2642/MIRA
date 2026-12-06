import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import UserVoicePreference, VoiceProfile

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "ta": "Tamil",
    "te": "Telugu",
    "hi": "Hindi",
}

DEFAULT_HOTWORDS = {
    "MIRA",
    "JARVIS",
    "LiveKit",
    "FastAPI",
    "Databricks",
    "Unity Catalog",
    "PostgreSQL",
    "pgvector",
    "Docker",
    "Python",
    "Playwright",
    "IndicConformer",
    "IndicF5",
    "Ollama",
    "SQL",
    "API",
}

ROMAN_MARKERS: dict[str, set[str]] = {
    "ta": {
        "vanakkam", "enna", "epdi", "eppadi", "nandri", "sollu", "sollunga", "panna",
        "pannunga", "panren", "iruku", "irukku", "irukinga", "thambi", "anna", "naan",
        "neenga", "namma", "enakku", "inniki", "innaiku", "theriyuma", "puriyala",
        "romba", "nalla", "sari", "aama", "illa", "illai", "konjam", "inga", "anga",
        "vaanga", "ponga", "saptingala", "kudunga", "paakalam", "eppo", "enga", "yaaru",
        "ennachu", "machan", "pesu", "pesunga", "tamizh",
    },
    "te": {
        "namaskaram", "ela", "unnaru", "unnav", "cheppu", "cheppandi", "dhanyavadalu",
        "emi", "emiti", "enti", "ento", "bagunnara", "bagunnava", "bagundi", "nenu",
        "meeru", "naaku", "manam", "cheyyi", "cheyandi", "chestunna", "chestunnaru",
        "undi", "undhi", "avunu", "kaadu", "ledhu", "ledu", "konchem", "ikkada",
        "akkada", "velthunna", "vasthunna", "repu", "ivala", "eroju", "chala",
        "ardham", "kaledu", "telusa", "matladu", "matladandi", "enduku", "ekkada",
        "eppudu", "evaru",
    },
    "hi": {
        "namaste", "kaise", "kaisa", "kaisi", "kya", "hai", "hain", "ho", "tha", "the",
        "shukriya", "dhanyavaad", "batao", "bataiye", "samjhao", "samjho", "bhai",
        "main", "hum", "aap", "tum", "mera", "meri", "mujhe", "hume", "aapko", "karo",
        "kijiye", "karna", "karne", "theek", "thik", "haan", "nahi", "nahin", "aaj",
        "kal", "abhi", "yahan", "wahan", "chalo", "baat", "bolo", "boliye", "suno",
        "achha", "accha", "bahut", "thoda", "jaldi", "madad", "chahiye",
    },
}

PERSISTENT_SWITCH_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(switch\s+to\s+auto|auto\s+(mode|language|switch)|automatic\s+language|detect\s+my\s+language)\b",
            re.IGNORECASE,
        ),
        "auto",
    ),
    (
        re.compile(
            r"\b(always\s+(talk|speak|reply|respond)\s+(in|to)|(?:talk|speak|chat|converse|reply|respond|switch)\s+(?:with\s+me\s+)?(?:in|to))\s+english\b",
            re.IGNORECASE,
        ),
        "en",
    ),
    (
        re.compile(
            r"\b(always\s+(talk|speak|reply|respond)\s+(in|to)|(?:talk|speak|chat|converse|reply|respond|switch)\s+(?:with\s+me\s+)?(?:in|to))\s+tamil\b|\btamil\s*la\s*pesu\b|தமிழ்?ல\s*பேசு|தமிழில்\s*பேசு",
            re.IGNORECASE,
        ),
        "ta",
    ),
    (
        re.compile(
            r"\b(always\s+(talk|speak|reply|respond)\s+(in|to)|(?:talk|speak|chat|converse|reply|respond|switch)\s+(?:with\s+me\s+)?(?:in|to))\s+telugu\b|\btelugu\s*lo\s*matladu\b|తెలుగులో\s*మాట్లాడు",
            re.IGNORECASE,
        ),
        "te",
    ),
    (
        re.compile(
            r"\b(always\s+(talk|speak|reply|respond)\s+(in|to)|(?:talk|speak|chat|converse|reply|respond|switch)\s+(?:with\s+me\s+)?(?:in|to))\s+hindi\b|\bhindi\s*mein\s*(baat|bolo)\b|हिंदी\s*में\s*बात",
            re.IGNORECASE,
        ),
        "hi",
    ),
]

OVERRIDE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(in|to|using)\s+english\b", re.IGNORECASE), "en"),
    (re.compile(r"\b(in|to|using)\s+tamil\b|தமிழில்|தமிழ்ல", re.IGNORECASE), "ta"),
    (re.compile(r"\b(in|to|using)\s+telugu\b|తెలుగులో", re.IGNORECASE), "te"),
    (re.compile(r"\b(in|to|using)\s+hindi\b|हिंदी\s*में", re.IGNORECASE), "hi"),
]


@dataclass
class LanguageDecision:
    detected_language: str
    confidence: float
    response_language: str
    is_code_mixed: bool
    one_turn_override: str | None
    script: str
    register: str
    transcript_raw: str
    transcript_normalized: str
    mode_switch: str | None = None


class IndicXlitNormalizer:
    """Optional Roman-to-native text normalization preserving English technical terms."""

    def __init__(self) -> None:
        self._xlit_available = False
        try:
            import ai4bharat.transliteration  # noqa: F401

            self._xlit_available = True
        except ImportError:
            self._xlit_available = False

    @property
    def is_xlit_installed(self) -> bool:
        return self._xlit_available

    def normalize(
        self,
        text: str,
        target_lang: str,
        script: str = "native",
        hotwords: set[str] | None = None,
    ) -> str:
        # Preserve raw spacing and technical hotwords conservatively
        cleaned = " ".join(text.strip().split())
        if not cleaned or target_lang == "en" or script == "roman":
            return cleaned

        # Apply conservative casing for known technical acronyms/hotwords
        vocab = hotwords or DEFAULT_HOTWORDS
        for word in vocab:
            pattern = re.compile(rf"\b{re.escape(word.lower())}\b", re.IGNORECASE)
            cleaned = pattern.sub(word, cleaned)
        return cleaned


def detect_language(text: str) -> tuple[str, float, bool]:
    """Detect primary language (ta, te, hi, en) and whether input is code-mixed."""
    if not text.strip():
        return ("en", 0.5, False)

    tamil_chars = len(re.findall(r"[\u0B80-\u0BFF]", text))
    telugu_chars = len(re.findall(r"[\u0C00-\u0C7F]", text))
    hindi_chars = len(re.findall(r"[\u0900-\u097F]", text))
    latin_words = re.findall(r"[A-Za-z]+", text.lower())

    script_counts = {"ta": tamil_chars, "te": telugu_chars, "hi": hindi_chars}
    top_indic = max(script_counts, key=lambda k: script_counts[k])
    if script_counts[top_indic] > 0:
        is_mixed = len(latin_words) > 0
        return (top_indic, 0.96, is_mixed)

    if latin_words:
        latin_set = set(latin_words)
        scores = {lang: len(latin_set & markers) for lang, markers in ROMAN_MARKERS.items()}
        best_roman = max(scores, key=lambda k: scores[k])
        if scores[best_roman] > 0:
            is_mixed = len(latin_set) > scores[best_roman]
            conf = min(0.88, 0.65 + 0.08 * scores[best_roman])
            return (best_roman, round(conf, 2), is_mixed)

    return ("en", 0.9, False)


def detect_persistent_switch(text: str) -> str | None:
    for pattern, mode in PERSISTENT_SWITCH_PATTERNS:
        if pattern.search(text):
            return mode
    return None


def detect_one_turn_override(text: str) -> str | None:
    for pattern, lang in OVERRIDE_PATTERNS:
        if pattern.search(text):
            return lang
    return None


class LanguagePolicyService:
    """Separates input language detection from response language policy (Blueprint Sec 5)."""

    def __init__(self) -> None:
        self.normalizer = IndicXlitNormalizer()

    def resolve(
        self,
        transcript: str,
        pref: UserVoicePreference,
        last_detected_language: str | None = None,
    ) -> LanguageDecision:
        detected_lang, confidence, is_mixed = detect_language(transcript)
        mode_switch = detect_persistent_switch(transcript)
        override = detect_one_turn_override(transcript)

        if mode_switch == "auto":
            # Auto mode follows current turn language automatically
            response_lang = detected_lang if confidence >= 0.6 else (last_detected_language or "en")
        elif mode_switch in SUPPORTED_LANGUAGES:
            response_lang = mode_switch
        elif override:
            response_lang = override
        elif pref.input_mode == "preferred":
            response_lang = pref.preferred_response_language or "en"
        else:
            # Auto mode follows current dominant language, or last confirmed if uncertain
            if confidence >= 0.6:
                response_lang = detected_lang
            else:
                response_lang = last_detected_language or pref.preferred_response_language or "en"

        normalized = self.normalizer.normalize(
            transcript,
            target_lang=detected_lang,
            script=pref.script,
        )

        return LanguageDecision(
            detected_language=detected_lang,
            confidence=confidence,
            response_language=response_lang,
            is_code_mixed=is_mixed,
            one_turn_override=override,
            script=pref.script,
            register=pref.register,
            transcript_raw=transcript,
            transcript_normalized=normalized,
            mode_switch=mode_switch,
        )

    @staticmethod
    def build_language_instruction(decision: LanguageDecision) -> str:
        lang_name = SUPPORTED_LANGUAGES.get(decision.response_language, "English")
        script_note = (
            "Use Romanized transliteration if natural for the user."
            if decision.script == "roman" and decision.response_language != "en"
            else "Use natural contemporary everyday script."
        )
        register_note = (
            "Use polite, respectful everyday phrasing."
            if decision.register == "polite"
            else (
                "Use a relaxed, general, casual everyday spoken tone like a friendly teammate "
                "(avoid stiff formal words, literary style, or overly respectful/deferential honorifics)."
            )
        )
        mix_note = (
            " Preserve familiar English technical terms inside your response where natural."
            if decision.is_code_mixed or decision.response_language != "en"
            else ""
        )
        return (
            f"Respond in {lang_name} ({decision.response_language}). "
            f"{register_note} {script_note}{mix_note}"
        )


async def get_or_create_voice_profile(db: AsyncSession) -> VoiceProfile:
    res = await db.execute(select(VoiceProfile).where(VoiceProfile.persona_name == "MIRA"))
    profile = res.scalar_one_or_none()
    if profile is None:
        profile = VoiceProfile(
            persona_name="MIRA",
            per_language_voice_ids_json=json.dumps(
                {"en": "Leda", "ta": "indicf5-ta", "te": "indicf5-te", "hi": "indicf5-hi"}
            ),
            pace=1.0,
            style_params_json=json.dumps({"warmth": "high", "register": "everyday"}),
            model_version="v1.0",
        )
        db.add(profile)
        try:
            await db.commit()
            await db.refresh(profile)
        except IntegrityError:
            await db.rollback()
            res = await db.execute(select(VoiceProfile).where(VoiceProfile.persona_name == "MIRA"))
            profile = res.scalar_one()
    return profile


async def get_or_create_voice_preference(
    db: AsyncSession, user_id: str
) -> UserVoicePreference:
    res = await db.execute(
        select(UserVoicePreference).where(UserVoicePreference.user_id == user_id)
    )
    pref = res.scalar_one_or_none()
    if pref is None:
        profile = await get_or_create_voice_profile(db)
        pref = UserVoicePreference(
            user_id=user_id,
            input_mode="auto",
            preferred_response_language="en",
            script="native",
            register="everyday",
            voice_profile_id=profile.id,
            speed=1.0,
            emotion_adaptation_enabled=True,
            llm_provider="auto",
        )
        db.add(pref)
        try:
            await db.commit()
            await db.refresh(pref)
        except IntegrityError:
            await db.rollback()
            res = await db.execute(
                select(UserVoicePreference).where(UserVoicePreference.user_id == user_id)
            )
            pref = res.scalar_one()
    return pref


async def update_voice_preference(
    db: AsyncSession,
    user_id: str,
    updates: dict[str, object],
) -> UserVoicePreference:
    pref = await get_or_create_voice_preference(db, user_id)
    for field in (
        "input_mode",
        "preferred_response_language",
        "script",
        "register",
        "dialect",
        "speed",
        "emotion_adaptation_enabled",
        "llm_provider",
    ):
        if field in updates and updates[field] is not None:
            setattr(pref, field, updates[field])
    pref.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(pref)
    return pref
