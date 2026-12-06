import re
from dataclasses import dataclass


@dataclass
class EmotionCue:
    tone_hint: str  # concise_and_direct | calm_and_supportive | warm_and_upbeat | neutral
    confidence: float
    reason: str
    adaptation_applied: bool


CORRECTION_PATTERNS = re.compile(
    r"\b(don't use that tone|just give me the answer|stop being|be neutral|no emotion)\b",
    re.IGNORECASE,
)
HURRIED_CUES = re.compile(
    r"\b(quick|quickly|hurry|asap|urgent|short|tldr|fast|busy)\b",
    re.IGNORECASE,
)
FRUSTRATED_CUES = re.compile(
    r"\b(stuck|broken|failing|failed|frustrated|annoyed|confused|not working|why won't|error again)\b",
    re.IGNORECASE,
)
CELEBRATION_CUES = re.compile(
    r"\b(awesome|great|yay|finished|passed|worked|nailed it|amazing|thank you|thanks)\b",
    re.IGNORECASE,
)


class EmotionAdaptationService:
    """Ephemeral, low-risk conversational tone adaptation (Blueprint Sec 6).

    - Never stores durable mood profiles by default.
    - Never claims human feelings or diagnoses user emotion.
    - Never authorizes actions or changes permissions.
    """

    def analyze_ephemeral(
        self,
        text: str,
        enabled: bool = True,
    ) -> EmotionCue:
        if not enabled:
            return EmotionCue(
                tone_hint="neutral",
                confidence=1.0,
                reason="disabled_by_user",
                adaptation_applied=False,
            )

        if CORRECTION_PATTERNS.search(text):
            return EmotionCue(
                tone_hint="concise_and_direct",
                confidence=0.95,
                reason="user_tone_correction",
                adaptation_applied=True,
            )

        if HURRIED_CUES.search(text):
            return EmotionCue(
                tone_hint="concise_and_direct",
                confidence=0.78,
                reason="time_pressure_cue",
                adaptation_applied=True,
            )

        if FRUSTRATED_CUES.search(text):
            return EmotionCue(
                tone_hint="calm_and_supportive",
                confidence=0.75,
                reason="troubleshooting_friction_cue",
                adaptation_applied=True,
            )

        if CELEBRATION_CUES.search(text):
            return EmotionCue(
                tone_hint="warm_and_upbeat",
                confidence=0.72,
                reason="positive_progress_cue",
                adaptation_applied=True,
            )

        return EmotionCue(
            tone_hint="neutral",
            confidence=0.5,
            reason="neutral_fallback",
            adaptation_applied=False,
        )

    @staticmethod
    def build_tone_instruction(cue: EmotionCue) -> str:
        if cue.tone_hint == "concise_and_direct":
            return "Tone guidance: Keep your answer extra brief, direct, and scannable."
        if cue.tone_hint == "calm_and_supportive":
            return "Tone guidance: Stay calm, patient, acknowledge friction briefly without diagnosing feelings, and give a clear step-by-step fix."
        if cue.tone_hint == "warm_and_upbeat":
            return "Tone guidance: Respond warmly and encouragingly without claiming human consciousness or literal feelings."
        return "Tone guidance: Respond clearly, warmly, and naturally."
