"""
Pure Feeling Multimodal Vibe Analyzer for TALKMATE Vibe Engine.
Evaluates emotional state, mood, acoustic delivery intensity, and multi-turn feeling trajectory.
Supports Deep 20-Turn Narrative Context Memory and Live Rapid Partial Emoji Fetching.
"""
import numpy as np
from typing import List, Dict, Any, Optional
import re

from .vector_search import LocalVectorSearchEngine

class TurnRecord:
    """Stores rich metadata for a single conversation turn in feeling context memory."""
    def __init__(self, text: str, vector: np.ndarray, speaker: str = None, 
                 category: str = "feelings_neutral", sentiment: str = "neutral"):
        self.text = text
        self.vector = vector
        self.speaker = speaker
        self.category = category
        self.sentiment = sentiment
        self.word_count = len(text.strip().split())

class ContextBuffer:
    """
    Sliding memory window of recent feeling vector embeddings.
    Supports deep 20-turn conversation memory while tracking emotional trajectories and topic shifts.
    """
    def __init__(self, max_turns: int = 20, decay_factor: float = 0.80):
        self.max_turns = max_turns
        self.decay_factor = decay_factor
        self.history: List[TurnRecord] = []

    def add_turn(self, turn: TurnRecord):
        self.history.append(turn)
        if len(self.history) > self.max_turns:
            self.history.pop(0)

    def get_context_vector(self) -> Optional[np.ndarray]:
        if not self.history:
            return None
            
        vectors = [t.vector for t in self.history]
        weights = [self.decay_factor ** (len(vectors) - 1 - i) for i in range(len(vectors))]
        weighted_sum = sum(w * v for w, v in zip(weights, vectors))
        total_weight = sum(weights)
        norm_vec = weighted_sum / total_weight
        norm = np.linalg.norm(norm_vec)
        return norm_vec / norm if norm > 0 else norm_vec

    def detect_recent_distress(self) -> bool:
        """Returns True if any of the last 4 turns exhibited panic, rage, or burnout feelings."""
        distress_categories = {"feelings_panic", "feelings_rage", "feelings_burnout"}
        return any(t.category in distress_categories or t.sentiment == "negative" for t in self.history[-4:])

    def reset_context(self):
        self.history.clear()


class MultimodalVibeAnalyzer:
    def __init__(self):
        print("[EMOTIONAL VIBE] Initializing Deep 20-Turn Feeling Vector Engine...")
        self.device = "CPU (Feeling Embeddings)"
        self.search_engine = LocalVectorSearchEngine()
        self.context_buffer = ContextBuffer(max_turns=20, decay_factor=0.80)
        self.anti_repeat_last = ""

    def analyze_vibe(self, text: str, acoustics: Dict[str, Any] = None, 
                     speaker_name: str = None, is_final: bool = True) -> str:
        """
        Evaluates the emotional feeling and tone of the sentence.
        Returns contextually accurate modern WhatsApp/Instagram style GenZ emojis.
        Supports both live partials (is_final=False) and final utterances (is_final=True).
        """
        if not text or not text.strip():
            return ""

        clean_text = re.sub(r'[^\w\s]', '', text.lower()).strip()
        raw_words = clean_text.split()
        words = set(raw_words)
        word_count = len(raw_words)

        # Incomplete Fragment & Weak Filler Suppression Filter
        incomplete_connectors = {"an", "and", "to", "with", "of", "the", "in", "or", "a", "is", "was", "at", "when", "their", "for", "on", "as"}
        has_punctuation = any(c in text for c in ["!", "?", "..."])
        
        if raw_words and raw_words[-1] in incomplete_connectors and not has_punctuation:
            return ""

        if word_count < 3 and not has_punctuation and not (words & {"fool", "idiot", "cap", "facts", "hype", "win", "dead", "fire"}):
            return ""

        # 1. Encode text to feeling vector space
        text_vec = self.search_engine.encode_query(text)

        # 2. Deep 20-Turn Context Memory Fusion
        context_vec = self.context_buffer.get_context_vector()
        if context_vec is not None and len(context_vec) == len(text_vec):
            topic_sim = float(np.dot(context_vec, text_vec))
            
            if topic_sim < 0.15:
                context_weight = 0.0
            elif word_count <= 4:
                context_weight = min(0.40, 0.15 + (0.25 * topic_sim))
            else:
                context_weight = min(0.30, 0.10 + (0.20 * topic_sim))
                
            fused_vec = (1.0 - context_weight) * text_vec + context_weight * context_vec
            norm = np.linalg.norm(fused_vec)
            fused_vec = fused_vec / norm if norm > 0 else fused_vec
        else:
            fused_vec = text_vec

        # 3. Vector Similarity Search over Emotional Anchors (strict 0.38 threshold)
        match = self.search_engine.search_vibe(text, min_score=0.38, query_vec=fused_vec)
        emoji = match["emoji"]
        category = match.get("category", "feelings_neutral")
        sentiment = match.get("sentiment", "neutral")

        # 4. Special Feeling Rules & Trajectory Overrides
        # A. Distress -> Relief Transition Rule
        has_resolution = bool(words & {"fixed", "resolved", "solved", "finally", "working", "works", "done", "survived"})
        if self.context_buffer.detect_recent_distress() and has_resolution:
            emoji = "😮‍💨"
            category = "feelings_relief"
            sentiment = "positive"

        # B. Spitting Facts / Agreement Override
        if any(w in clean_text for w in ["bilkul sahi", "spitting facts", "facts", "preach", "say it louder"]):
            emoji = "🗣️💯"
            category = "feelings_hype"
            sentiment = "positive"

        # C. Question / Curiosity Override
        elif text.strip().endswith("?") and category not in ["feelings_curiosity", "feelings_cap"]:
            emoji = "🤔"

        # 5. Acoustic Delivery Emotion Amplification
        if acoustics:
            vol = acoustics.get("volume_level", "NORMAL")
            tone = acoustics.get("tone_variance", "NORMAL")

            if vol == "LOUD" and tone == "EXPRESSIVE":
                if category == "feelings_hype":
                    emoji = "🔥🗣️"
                elif category == "feelings_rage":
                    emoji = "🤬💥"
                elif emoji == "👍":
                    emoji = "👏"
            elif vol == "QUIET" and tone == "DEADPAN":
                if category in ["feelings_rage", "feelings_panic"]:
                    emoji = "🫠"

        # 6. Anti-Repetition Suppression Filter (No repeating emojis, no forced smirks)
        if emoji == self.anti_repeat_last and emoji != "":
            emoji = ""

        self.anti_repeat_last = emoji

        # 7. Push ONLY FINAL turns to Permanent Context Buffer (prevents partial fragments from polluting history)
        if is_final:
            self.context_buffer.add_turn(TurnRecord(
                text=text,
                vector=text_vec,
                speaker=speaker_name,
                category=category,
                sentiment=sentiment
            ))

        return emoji
