import json
from pathlib import Path
from types import SimpleNamespace

from app.modules.emotion.service import EmotionAdaptationService
from app.modules.language.service import LanguagePolicyService


def run_eval() -> int:
    corpus_path = Path(__file__).with_name("sample_corpus.json")
    data = json.loads(corpus_path.read_text(encoding="utf-8"))

    lang_policy = LanguagePolicyService()
    emotion_svc = EmotionAdaptationService()
    default_pref = SimpleNamespace(
        input_mode="auto",
        preferred_response_language="en",
        script="native",
        register="everyday",
    )

    failures: list[str] = []
    lang_passed = 0
    for case in data["language_cases"]:
        decision = lang_policy.resolve(case["text"], default_pref)  # type: ignore[arg-type]
        ok = (
            decision.detected_language == case["expected_detected"]
            and decision.response_language == case["expected_response"]
            and decision.is_code_mixed == case["expected_code_mixed"]
        )
        if ok:
            lang_passed += 1
        else:
            failures.append(
                f"[{case['id']}] expected=({case['expected_detected']},{case['expected_response']},{case['expected_code_mixed']}) "
                f"got=({decision.detected_language},{decision.response_language},{decision.is_code_mixed})"
            )

    emo_passed = 0
    for case in data["emotion_cases"]:
        cue = emotion_svc.analyze_ephemeral(case["text"], enabled=case["enabled"])
        if cue.tone_hint == case["expected_tone"]:
            emo_passed += 1
        else:
            failures.append(
                f"[{case['id']}] expected_tone={case['expected_tone']} got={cue.tone_hint}"
            )

    print(
        f"MIRA Multilingual & Emotion Eval: "
        f"language={lang_passed}/{len(data['language_cases'])}, "
        f"emotion={emo_passed}/{len(data['emotion_cases'])}"
    )
    if failures:
        for f in failures:
            print("FAIL:", f)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(run_eval())
