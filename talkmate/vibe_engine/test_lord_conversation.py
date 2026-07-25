"""
Test suite running Lord A & Lord B Royal Dialogue through TALKMATE Vibe Engine.
"""
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from talkmate.vibe_engine.multimodal_vibe import MultimodalVibeAnalyzer

def run_lord_conversation():
    print("=========================================================================")
    print("  TALKMATE VIBE ENGINE — ROYAL VERBAL DUEL (LORD A vs LORD B)")
    print("=========================================================================\n")

    analyzer = MultimodalVibeAnalyzer()
    analyzer.context_buffer.reset_context()

    script = [
        {"speaker": "Lord A", "text": "You've become remarkably brave since surrounding yourself with soldiers. Courage seems to grow wherever numbers do.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord B", "text": "And you've become remarkably honest since losing influence. Defeat has a curious way of polishing the tongue.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Lord A", "text": "I don't fear your army. I fear your judgment. Steel rusts. Bad decisions survive generations.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord B", "text": "You mistake patience for weakness.", "acoustics": {"volume_level": "QUIET", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord A", "text": "No. I mistake silence for plotting. Weak men shout. Dangerous men whisper.", "acoustics": {"volume_level": "QUIET", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord B", "text": "Careful. You're speaking as though the throne belongs to you.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Lord A", "text": "The throne belongs to whoever can sit without trembling. You're gripping the armrests as if they'll run away.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Lord B", "text": "Perhaps I'm only making room... for your head.", "acoustics": {"volume_level": "QUIET", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord A", "text": "You've always been generous with promises. It's the deliveries that arrive empty.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord B", "text": "Your loyalty changes with the wind.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Lord A", "text": "The wind changes because it has sense. Trees that refuse to bend make excellent firewood.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Lord B", "text": "One more insult and you'll leave this hall in chains.", "acoustics": {"volume_level": "LOUD", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Lord A", "text": "Chains? I assumed you preferred collars. They suit those who enjoy pretending obedience is honor.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord B", "text": "You've grown bold.", "acoustics": {"volume_level": "QUIET", "tone_variance": "DEADPAN"}},
        {"speaker": "Lord A", "text": "No. You've simply grown easier to mock.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}}
    ]

    for turn_num, turn in enumerate(script, 1):
        t0 = time.perf_counter()
        emoji = analyzer.analyze_vibe(turn["text"], turn["acoustics"], speaker_name=turn["speaker"])
        t1 = time.perf_counter()
        elapsed_ms = (t1 - t0) * 1000

        print(f"[{turn_num:02d}] [{turn['speaker']}]: \"{turn['text']}\"")
        print(f"     -> Vibe Feeling: {emoji}  ({elapsed_ms:.2f} ms)\n")

    print("=========================================================================")

if __name__ == "__main__":
    run_lord_conversation()
