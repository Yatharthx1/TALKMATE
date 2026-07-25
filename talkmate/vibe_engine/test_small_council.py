"""
Test Suite for Tyrion Lannister's Small Council Scene in TALKMATE Vibe Engine.
"""
import time
import sys
from talkmate.vibe_engine.multimodal_vibe import MultimodalVibeAnalyzer

sys.stdout.reconfigure(encoding='utf-8')

DIALOGUE = [
    ("Speaker 3", "Don't get up."),
    ("Speaker 4", "More ravishing than ever, Cersei."),
    ("Speaker 1", "Sister."),
    ("Speaker 3", "agrees with you."),
    ("Speaker 1", "Forgive the interruption."),
    ("Speaker 4", "Carry on. What are you doing here?"),
    ("Speaker 3", "Peace. It's been a remarkable journey."),
    ("Speaker 4", "I've pissed off the edge of the wall. I slept in a sky cell. Fought with the hill tribes."),
    ("Speaker 1", "So many adventures."),
    ("Speaker 4", "So much to be thankful for."),
    ("Speaker 3", "What are you doing here at the small council?"),
    ("Speaker 4", "I do believe the hand of the king is welcome at all small council meetings. Father is Hand of the King."),
    ("Speaker 3", "Your father has named Lord Tyrion to serve as Hand in his stead while he fights."),
    ("Speaker 4", "He has more spirit than his father, I'll give him that."),
    ("Speaker 3", "You've perfected the art of tearing up papers. This is a complete mess."),
    ("Speaker 2", "I'LL HAVE YOUR HEAD ON A SPIKE!")
]

def run_test():
    analyzer = MultimodalVibeAnalyzer()
    print("\n" + "="*75)
    print("  TALKMATE VIBE ENGINE — SMALL COUNCIL SCENE BENCHMARK")
    print("="*75 + "\n")

    for idx, (speaker, line) in enumerate(DIALOGUE, 1):
        t0 = time.perf_counter()
        vibe = analyzer.analyze_vibe(text=line, speaker_name=speaker, is_final=True)
        elapsed = (time.perf_counter() - t0) * 1000.0

        vibe_str = vibe if vibe else "(No Emoji / Neutral)"
        print(f"[{idx:02d}] [{speaker}]: \"{line}\"")
        print(f"     -> Vibe Feeling: {vibe_str}  ({elapsed:.2f} ms)\n")

    print("="*75 + "\n")

if __name__ == "__main__":
    run_test()
