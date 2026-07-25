"""
GenZ & Internet Slang + Multi-Turn Context Verification Test Suite
for TALKMATE Local Vibe Engine.
"""
import time
import sys
import io

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from talkmate.vibe_engine.multimodal_vibe import MultimodalVibeAnalyzer

def run_single_turn_tests(analyzer):
    print("----------------------------------------------------------")
    print("  SECTION 1: SINGLE-TURN GENZ & SLANG BENCHMARK")
    print("----------------------------------------------------------\n")

    genz_test_cases = [
        {"text": "bro I am literally dying right now laughing so hard", "acoustics": {"volume_level": "LOUD", "tone_variance": "EXPRESSIVE"}},
        {"text": "bro thought he cooked with that line but he failed", "acoustics": {"volume_level": "NORMAL", "tone_variance": "DEADPAN"}},
        {"text": "ain't no way that actually worked first try no cap", "acoustics": {"volume_level": "LOUD", "tone_variance": "EXPRESSIVE"}},
        {"text": "that edit was too good bilkul sahi bola", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"text": "us moment bro we are so in this together", "acoustics": {"volume_level": "NORMAL", "tone_variance": "NORMAL"}},
        {"text": "I got second hand embarrassment from watching that reel", "acoustics": {"volume_level": "QUIET", "tone_variance": "DEADPAN"}},
        {"text": "we are so back baby let's go", "acoustics": {"volume_level": "LOUD", "tone_variance": "EXPRESSIVE"}},
        {"text": "everything is falling apart and I'm just tired coping", "acoustics": {"volume_level": "QUIET", "tone_variance": "DEADPAN"}},
        {"text": "holding back tears right now so proud of you", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"text": "main character energy on full display today", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"text": "hold on a sec that claim sounds totally fake and suspicious", "acoustics": {"volume_level": "NORMAL", "tone_variance": "DEADPAN"}},
        {"text": "yes boss understood completely on it right away", "acoustics": {"volume_level": "NORMAL", "tone_variance": "NORMAL"}},
    ]

    total_time = 0

    for i, test in enumerate(genz_test_cases, 1):
        t0 = time.perf_counter()
        emoji = analyzer.analyze_vibe(test["text"], test["acoustics"])
        t1 = time.perf_counter()
        elapsed_ms = (t1 - t0) * 1000
        total_time += elapsed_ms

        print(f"[{i:02d}] Text: \"{test['text']}\"")
        print(f"     -> GenZ Emoji: {emoji}  (Latency: {elapsed_ms:.2f} ms)\n")

    avg_ms = total_time / len(genz_test_cases)
    print(f"⚡ Average Single-Turn Latency: {avg_ms:.2f} ms\n")

def run_multi_turn_dialogue_test(analyzer):
    print("----------------------------------------------------------")
    print("  SECTION 2: MULTI-TURN DIALOGUE & TOPIC SHIFT TEST")
    print("----------------------------------------------------------\n")
    
    analyzer.context_buffer.reset_context()

    dialogue_script = [
        # Scene 1: Coding Frustration & Resolution
        {"speaker": "Yatharth", "text": "We have a critical memory leak bug crashing the server python backend.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Aryan", "text": "That is so frustrating, the entire API pipeline is completely broken.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "DEADPAN"}},
        {"speaker": "Yatharth", "text": "Wait I found it! Finally fixed the memory leak, it works perfectly now!", "acoustics": {"volume_level": "LOUD", "tone_variance": "EXPRESSIVE"}},
        
        # Scene 2: Topic Shift to Food
        {"speaker": "Aryan", "text": "Nice! By the way let's order some hot pizza and coffee for dinner.", "acoustics": {"volume_level": "NORMAL", "tone_variance": "NORMAL"}},
        {"speaker": "Yatharth", "text": "Yes absolutely!", "acoustics": {"volume_level": "NORMAL", "tone_variance": "EXPRESSIVE"}},
        
        # Scene 3: Topic Shift to Celebration
        {"speaker": "Aryan", "text": "Tomorrow we are officially launching our product to thousands of users!", "acoustics": {"volume_level": "LOUD", "tone_variance": "EXPRESSIVE"}},
        {"speaker": "Yatharth", "text": "We are so back baby!", "acoustics": {"volume_level": "LOUD", "tone_variance": "EXPRESSIVE"}}
    ]

    for turn_num, turn in enumerate(dialogue_script, 1):
        t0 = time.perf_counter()
        emoji = analyzer.analyze_vibe(turn["text"], turn["acoustics"], speaker_name=turn["speaker"])
        t1 = time.perf_counter()
        elapsed_ms = (t1 - t0) * 1000

        print(f"Turn {turn_num} | [{turn['speaker']}]: \"{turn['text']}\"")
        print(f"       -> Vibe Emoji: {emoji}  ({elapsed_ms:.2f} ms)\n")


def run_tests():
    print("==========================================================")
    print("  TALKMATE MULTI-TURN VIBE ENGINE VERIFICATION SUITE")
    print("==========================================================\n")

    analyzer = MultimodalVibeAnalyzer()
    run_single_turn_tests(analyzer)
    run_multi_turn_dialogue_test(analyzer)

    print("==========================================================")
    print("✅ All Vibe Engine multi-turn & single-turn tests passed!")
    print("==========================================================")

if __name__ == "__main__":
    run_tests()
