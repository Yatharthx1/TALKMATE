import sys
import threading
from talkmate.event_bus import EventBus

class TimelineEngine:
    """
    Subscribes to: TranscriptionCompleted
    Publishes: ConversationUpdated
    
    Responsible for stitching together individual transcript chunks into a 
    chronological, beautiful chat-like format. It merges back-to-back sentences 
    from the same speaker so the UI doesn't get flooded with fragments.
    """
    def __init__(self, event_bus: EventBus, merge_gap_seconds: float = 2.0):
        self._bus = event_bus
        self._bus.subscribe("TranscriptionCompleted", self._on_transcription)
        
        self.merge_gap_seconds = merge_gap_seconds
        self._lock = threading.Lock()
        self.transcripts = []
        
    def _on_transcription(self, payload: dict) -> None:
        with self._lock:
            try:
                # 1. Update or Insert the transcript
                replaced = False
                for i, t in enumerate(self.transcripts):
                    if t.get("utterance_id") == payload.get("utterance_id", "unknown"):
                        self.transcripts[i] = payload
                        replaced = True
                        break
                        
                if not replaced:
                    self.transcripts.append(payload)
                
                # Sort chronologically
                self.transcripts.sort(key=lambda x: x["start_time"])
                
                # Prune old transcripts (older than 5 seconds from the latest audio) 
                # to prevent old subtitles from resurrecting when a new video starts playing.
                if self.transcripts:
                    latest_time = self.transcripts[-1]["end_time"]
                    self.transcripts = [t for t in self.transcripts if (latest_time - t["end_time"]) < 5.0]
                
                # 2. Compute the beautifully merged timeline for the UI
                # We don't overwrite self.transcripts, we just build a display version
                display_timeline = []
                for t in self.transcripts:
                    if not display_timeline:
                        display_timeline.append(t.copy())
                        continue
                        
                    last = display_timeline[-1]
                    
                    if last["speaker_id"] == t["speaker_id"]:
                        gap = t["start_time"] - last["end_time"]
                        # Stop merging if it's been > 2 seconds OR if the text block has > 30 words
                        if gap <= self.merge_gap_seconds and len(last["text"].split()) < 30:
                            last["text"] += " " + t["text"]
                            last["end_time"] = max(last["end_time"], t["end_time"])
                            last["confidence"] = (last["confidence"] + t["confidence"]) / 2
                            # Concatenate words for the UI
                            last["words"] = last.get("words", []) + t.get("words", [])
                            continue
                            
                    display_timeline.append(t.copy())
                    
                # Publish the merged view
                self._bus.publish("ConversationUpdated", {"timeline": display_timeline})
                
            except Exception as e:
                import traceback
                print(f"Error in TimelineEngine: {e}", file=sys.stderr)
                traceback.print_exc()
