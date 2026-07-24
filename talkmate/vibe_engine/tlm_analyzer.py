import sys
import os
import json
import re
import requests

class TLMAnalyzer:
    """
    Cloud Vibe Analyzer (Replaces the local TLM).
    Uses Groq's API for instantaneous, 0% CPU vibe detection.
    Maintains the self-building hardcoded rule library (vibe_cache.json).
    """
    def __init__(self):
        # Load the self-building rule library
        self.cache_file = os.path.join(os.path.dirname(__file__), "vibe_cache.json")
        self.vibe_cache = {}
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    self.vibe_cache = json.load(f)
            except Exception:
                self.vibe_cache = {}
                
        print(f"Loaded {len(self.vibe_cache)} hardcoded vibe rules from cache.", file=sys.stderr)
        
        # Load API Keys from the local .env file
        env_path = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if "=" in line and not line.strip().startswith("#"):
                        key, val = line.strip().split("=", 1)
                        os.environ[key.strip()] = val.strip()
                        
        self.api_key_1 = os.environ.get("GROQ_API_KEY_1", "")
        self.api_key_2 = os.environ.get("GROQ_API_KEY_2", "")
        self.device = "CLOUD (Groq API)"
        
        if not self.api_key_1 and not self.api_key_2:
            print("[WARNING] No Groq API keys found! Please set GROQ_API_KEY_1", file=sys.stderr)
            
        print("Cloud Vibe Engine Ready! (0% CPU, 100% Groq)", file=sys.stderr)

    def _normalize_text(self, text: str) -> str:
        text = text.lower().strip()
        text = re.sub(r'[^\w\s]', '', text)
        return text
        
    def analyze_vibe(self, text: str, acoustics: dict = None) -> str:
        if not text.strip():
            return ""
            
        norm_text = self._normalize_text(text)
        
        if not acoustics:
            acoustics = {"volume_level": "NORMAL", "tone_variance": "NORMAL"}
            
        acoustic_label = f"{acoustics['volume_level']}_{acoustics['tone_variance']}"
        cache_key = f"{norm_text}_{acoustic_label}"
        
        # 1. Check Hardcoded Rule Library (Cache)
        if cache_key in self.vibe_cache:
            return self.vibe_cache[cache_key]
            
        # 2. If not found, use the Groq API
        messages = [
            {"role": "system", "content": "You are a GenZ slang and vibe detector. You analyze the text AND its acoustic delivery, then respond ONLY with 1 to 3 emojis that capture the raw GenZ vibe (sarcasm, hype, sadness, capping, etc). DO NOT output any text, letters, or punctuation. ONLY emojis."},
            {"role": "user", "content": "Text: \"bro I literally can't even right now, this is so dumb.\"\nAcoustics: LOUD_EXPRESSIVE"},
            {"role": "assistant", "content": "💀😭"},
            {"role": "user", "content": "Text: \"We are so back baby, let's go!!\"\nAcoustics: LOUD_EXPRESSIVE"},
            {"role": "assistant", "content": "🔥🗣️💯"},
            {"role": "user", "content": "Text: \"Everything is falling apart and I'm just tired.\"\nAcoustics: QUIET_DEADPAN"},
            {"role": "assistant", "content": "🫠🥀"},
            {"role": "user", "content": "Text: \"I believe no man here could ever question your honor.\"\nAcoustics: NORMAL_DEADPAN"},
            {"role": "assistant", "content": "🧢😒"},
            {"role": "user", "content": "Text: \"I believe no man here could ever question your honor.\"\nAcoustics: LOUD_EXPRESSIVE"},
            {"role": "assistant", "content": "👏😌"},
            {"role": "user", "content": f"Text: \"{text}\"\nAcoustics: {acoustic_label}"}
        ]
        
        # Try API Key 1
        response = self._call_groq(messages, self.api_key_1)
        
        # Fallback to API Key 2 if Key 1 fails
        if not response and self.api_key_2:
            print("[VIBE DEBUG] API Key 1 failed. Falling back to API Key 2...", file=sys.stderr)
            response = self._call_groq(messages, self.api_key_2)
            
        if response:
            # 3. Save the newly generated rule to the library instantly
            self.vibe_cache[cache_key] = response
            try:
                with open(self.cache_file, "w", encoding="utf-8") as f:
                    json.dump(self.vibe_cache, f, ensure_ascii=False, indent=2)
            except Exception as e:
                print(f"Failed to save vibe cache: {e}", file=sys.stderr, flush=True)
                
        return response

    def _call_groq(self, messages, api_key):
        import sys
        if not api_key:
            print(f"[VIBE DEBUG] _call_groq aborted because api_key is empty!", file=sys.stderr, flush=True)
            return ""
        try:
            print(f"[VIBE DEBUG] Sending Request to Groq API (Key starts with {api_key[:4]})...", file=sys.stderr, flush=True)
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            data = {
                "model": "openai/gpt-oss-20b",
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 15
            }
            res = requests.post(url, headers=headers, json=data, timeout=5)
            print(f"[VIBE DEBUG] Groq responded with HTTP {res.status_code}", file=sys.stderr, flush=True)
            
            if res.status_code == 200:
                content = res.json()["choices"][0]["message"]["content"].strip()
                print(f"[VIBE DEBUG] Groq Success! Result: {content}", file=sys.stderr, flush=True)
                return content
            else:
                print(f"[VIBE ERROR] Groq API returned {res.status_code}: {res.text}", file=sys.stderr, flush=True)
                return ""
        except Exception as e:
            import traceback
            print(f"[VIBE ERROR] Groq API Request failed: {e}", file=sys.stderr, flush=True)
            traceback.print_exc(file=sys.stderr)
            return ""
