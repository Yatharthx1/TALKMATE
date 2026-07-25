"""
Local Vector Semantic Search Engine for TALKMATE Vibe Engine.
Uses sentence-transformers / local embedding matrix with Top-K Reranking
and Key Intent Sentiment Boosting for accurate emoji selection.
"""
import os
import json
import numpy as np
import re

POSITIVE_RESOLUTION_WORDS = {
    "fixed", "relieved", "resolved", "solved", "finally", "working", "works",
    "solution", "great", "thank", "thanks", "awesome", "perfect", "completed", "done"
}

NEGATIVE_FRUSTRATION_WORDS = {
    "annoying", "angry", "terrible", "horrible", "furious", "unacceptable", "hate",
    "broken", "failed", "failing", "worst"
}

class LocalVectorSearchEngine:
    def __init__(self, catalog_path: str = None):
        if catalog_path is None:
            catalog_path = os.path.join(os.path.dirname(__file__), "emoji_catalog.json")
            
        self.catalog_path = catalog_path
        self.emojis_data = []
        self.anchors_list = []
        self.anchor_to_emoji_map = []
        self.model = None
        self.anchor_embeddings = None
        self._is_ready = False
        
        self.load_catalog()
        self.init_model()

    def load_catalog(self):
        """Loads emoji catalog and flattens anchor phrases."""
        if not os.path.exists(self.catalog_path):
            raise FileNotFoundError(f"Emoji catalog not found at {self.catalog_path}")
            
        with open(self.catalog_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        self.emojis_data = data.get("emojis", [])
        self.anchors_list = []
        self.anchor_to_emoji_map = []
        
        for idx, item in enumerate(self.emojis_data):
            for anchor in item.get("anchors", []):
                self.anchors_list.append(anchor)
                self.anchor_to_emoji_map.append(idx)
                
        print(f"[VECTOR SEARCH] Loaded {len(self.emojis_data)} emojis and {len(self.anchors_list)} semantic anchors.")

    def init_model(self):
        """Initializes the local embedding encoder on CPU and pre-computes anchor matrix."""
        try:
            from sentence_transformers import SentenceTransformer
            print("[VECTOR SEARCH] Loading SentenceTransformer 'all-MiniLM-L6-v2' on CPU...")
            self.model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')
            
            # Pre-compute all anchor embeddings
            print("[VECTOR SEARCH] Pre-computing semantic anchor vector matrix...")
            embeddings = self.model.encode(self.anchors_list, normalize_embeddings=True)
            self.anchor_embeddings = np.array(embeddings, dtype=np.float32)
            self._is_ready = True
            print(f"[VECTOR SEARCH] Ready! Anchor Matrix Shape: {self.anchor_embeddings.shape}")
        except Exception as e:
            print(f"[VECTOR SEARCH WARNING] SentenceTransformer load error: {e}")
            print("[VECTOR SEARCH] Falling back to lightweight lexical n-gram vectorizer.")
            self._init_fallback_vectorizer()

    def _init_fallback_vectorizer(self):
        """Lightweight zero-dependency N-gram TF-IDF vectorizer fallback."""
        from collections import Counter
        
        def tokenize(text):
            text = re.sub(r'[^\w\s]', '', text.lower())
            words = text.split()
            ngrams = list(words)
            for i in range(len(words) - 1):
                ngrams.append(f"{words[i]}_{words[i+1]}")
            return ngrams
            
        # Build vocabulary
        vocab = {}
        for anchor in self.anchors_list:
            for tok in tokenize(anchor):
                if tok not in vocab:
                    vocab[tok] = len(vocab)
                    
        self.vocab = vocab

        def text_to_vec(text):
            vec = np.zeros(len(self.vocab), dtype=np.float32)
            toks = tokenize(text)
            counts = Counter(toks)
            for tok, cnt in counts.items():
                if tok in self.vocab:
                    vec[self.vocab[tok]] = cnt
            norm = np.linalg.norm(vec)
            return vec / norm if norm > 0 else vec

        embeddings = [text_to_vec(a) for a in self.anchors_list]
        self.anchor_embeddings = np.array(embeddings, dtype=np.float32)
        self.text_to_vec_func = text_to_vec
        self._is_ready = True
        print(f"[VECTOR SEARCH] Fallback Vectorizer Ready! Vocab Size: {len(self.vocab)}")

    def encode_query(self, text: str) -> np.ndarray:
        """Encodes query text into a normalized 1D vector."""
        if self.model is not None:
            vec = self.model.encode([text], normalize_embeddings=True)[0]
            return np.array(vec, dtype=np.float32)
        elif hasattr(self, "text_to_vec_func"):
            return self.text_to_vec_func(text)
        else:
            return np.zeros(1, dtype=np.float32)

    def search_vibe(self, text: str, top_k: int = 1, min_score: float = 0.22, query_vec: np.ndarray = None) -> dict:
        """
        Performs Top-K vector similarity search with Key Intent Reranking.
        """
        if not text.strip() or not self._is_ready:
            return {"emoji": "💬", "score": 0.0, "category": "neutral", "tags": []}
            
        if query_vec is None:
            query_vec = self.encode_query(text)
        
        # Cosine similarity dot product against pre-computed matrix
        if self.model is not None:
            sims = np.dot(self.anchor_embeddings, query_vec)
        else:
            norms = np.linalg.norm(self.anchor_embeddings, axis=1) * np.linalg.norm(query_vec)
            norms[norms == 0] = 1e-9
            sims = np.dot(self.anchor_embeddings, query_vec) / norms

        # Get top 15 anchor matches for reranking
        top_anchor_indices = np.argsort(sims)[::-1][:15]
        
        words = set(re.sub(r'[^\w\s]', '', text.lower()).split())
        has_pos_res = bool(words & POSITIVE_RESOLUTION_WORDS)
        has_neg_frust = bool(words & NEGATIVE_FRUSTRATION_WORDS)

        candidate_scores = {}
        for anchor_idx in top_anchor_indices:
            base_sim = float(sims[anchor_idx])
            emoji_idx = self.anchor_to_emoji_map[anchor_idx]
            emoji_info = self.emojis_data[emoji_idx]
            emoji_char = emoji_info["emoji"]

            score = base_sim

            # Keyword Sentiment Intent Reranking
            if has_pos_res:
                if emoji_info.get("sentiment") == "positive" or emoji_char in ["😮‍💨", "✅", "👍", "🙏", "😊"]:
                    score += 0.15
                elif emoji_info.get("sentiment") == "negative" or emoji_char in ["😠", "😭", "🐛"]:
                    score -= 0.20

            if has_neg_frust:
                if emoji_info.get("sentiment") == "negative":
                    score += 0.15

            if emoji_char not in candidate_scores or score > candidate_scores[emoji_char]["score"]:
                candidate_scores[emoji_char] = {
                    "emoji": emoji_char,
                    "score": score,
                    "base_sim": base_sim,
                    "category": emoji_info["category"],
                    "tags": emoji_info.get("tags", []),
                    "matched_anchor": self.anchors_list[anchor_idx]
                }

        best_candidate = max(candidate_scores.values(), key=lambda x: x["score"])

        if best_candidate["score"] < min_score:
            return {"emoji": "", "score": best_candidate["score"], "category": "neutral", "tags": ["neutral"]}

        return best_candidate
