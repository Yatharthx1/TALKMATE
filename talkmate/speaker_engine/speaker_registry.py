import numpy as np


class SpeakerRegistry:
    """
    Speaker clustering for ECAPA-TDNN embeddings over WASAPI loopback audio.

    Loopback audio is noisier than direct mic input (DAC → speaker → room →
    mic path baked into the signal), so same-speaker cosine similarity
    typically lands in the 0.40–0.70 range rather than the 0.75–0.95 range
    seen with clean microphone recordings.

    We use a *three-tier* matching strategy to handle this:

      1. score >= MATCH_THRESHOLD  → confident match, update centroid
      2. UNCERTAIN_FLOOR <= score < MATCH_THRESHOLD → uncertain, assign to
         closest speaker but do NOT touch the centroid (prevents pollution)
      3. score < UNCERTAIN_FLOOR (and cap not reached) → genuinely new voice,
         register a new speaker
    """

    MATCH_THRESHOLD = 0.22      # Confident same-speaker match (loopback audio is lower score)
    UNCERTAIN_FLOOR = 0.12      # Below this = genuinely new speaker
    MAX_SPEAKERS = 4            # Hard cap on distinct speakers
    MAX_REFS = 15               # Rolling buffer of reference embeddings
    CENTROID_ALPHA = 0.15       # EMA learning rate for centroid updates

    def __init__(self, match_threshold: float | None = None):
        self.threshold = match_threshold or self.MATCH_THRESHOLD
        # speaker_id -> {"name", "centroid", "refs", "count"}
        self.speakers: dict[str, dict] = {}
        self.next_id = 1
        self.last_speaker_id = "spk_001"
        self.last_speaker_name = "Speaker 1"

    # ── helpers ──────────────────────────────────────────────────────────
    @staticmethod
    def _cosine(a: np.ndarray, b: np.ndarray) -> float:
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        return float(np.dot(a, b) / (na * nb)) if na > 1e-9 and nb > 1e-9 else 0.0

    @staticmethod
    def _l2(v: np.ndarray) -> np.ndarray:
        n = np.linalg.norm(v)
        return v / n if n > 1e-9 else v

    def _update_centroid(self, sid: str, emb: np.ndarray) -> None:
        """Update the centroid with a confirmed-good embedding."""
        data = self.speakers[sid]
        data["refs"].append(emb)
        if len(data["refs"]) > self.MAX_REFS:
            data["refs"].pop(0)
        # Recompute centroid as the L2-normalised mean of all refs
        data["centroid"] = self._l2(np.mean(data["refs"], axis=0))
        data["count"] += 1

    # ── main API ─────────────────────────────────────────────────────────
    def identify(self, embedding: np.ndarray) -> tuple[str, str]:
        emb = self._l2(embedding)

        # Reject garbage (zero-energy) embeddings
        if np.linalg.norm(embedding) < 1e-6:
            return self.get_last_speaker()

        # Find best match
        best_spk, best_score = None, -1.0
        for sid, data in self.speakers.items():
            s = self._cosine(emb, data["centroid"])
            if s > best_score:
                best_score, best_spk = s, sid

        print(f"  [SPK] best={best_spk}  score={best_score:.4f}  "
              f"thr={self.threshold}  speakers={len(self.speakers)}")

        # ── Tier 1: Confident match ──────────────────────────────────
        if best_score >= self.threshold and best_spk is not None:
            self._update_centroid(best_spk, emb)
            return self._set_last(best_spk)

        # ── Tier 2: Uncertain — assign but don't pollute centroid ────
        if best_score >= self.UNCERTAIN_FLOOR and best_spk is not None:
            print(f"  [SPK] Uncertain — assigned to {best_spk} (no centroid update)")
            return self._set_last(best_spk)

        # ── Tier 3: Genuinely new voice ──────────────────────────────
        if len(self.speakers) >= self.MAX_SPEAKERS:
            # Cap reached — force-assign to closest, still no centroid update
            if best_spk is not None:
                print(f"  [SPK] Cap reached — assigned to {best_spk}")
                return self._set_last(best_spk)
            return self.get_last_speaker()

        # Register
        new_id = f"spk_{self.next_id:03d}"
        new_name = f"Speaker {self.next_id}"
        self.speakers[new_id] = {
            "name": new_name,
            "refs": [emb],
            "centroid": emb.copy(),
            "count": 1,
        }
        self.next_id += 1
        print(f"  [SPK] NEW speaker: {new_id}")
        return self._set_last(new_id)

    # ── internal ─────────────────────────────────────────────────────────
    def _set_last(self, sid: str) -> tuple[str, str]:
        self.last_speaker_id = sid
        self.last_speaker_name = self.speakers[sid]["name"]
        return sid, self.last_speaker_name

    def get_last_speaker(self) -> tuple[str, str]:
        if not self.speakers:
            return "spk_001", "Speaker 1"
        return self.last_speaker_id, self.last_speaker_name
