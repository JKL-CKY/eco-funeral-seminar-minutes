import os
import tempfile
from typing import List, Dict, Any
from dotenv import load_dotenv

load_dotenv()


class PyannoteService:
    def __init__(self, auth_token: str = None):
        self.auth_token = auth_token or os.getenv("PYANNOTE_AUTH_TOKEN")
        self.pipeline = None

    def _initialize_pipeline(self):
        if self.pipeline is None:
            from pyannote.audio import Pipeline
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                use_auth_token=self.auth_token
            )

    async def diarize(self, audio_file_path: str) -> List[Dict[str, Any]]:
        self._initialize_pipeline()

        diarization = self.pipeline(audio_file_path)

        segments = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            segments.append({
                "start": turn.start,
                "end": turn.end,
                "speaker": speaker
            })

        return segments

    async def diarize_from_bytes(self, audio_bytes: bytes) -> List[Dict[str, Any]]:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_file:
            temp_file.write(audio_bytes)
            temp_path = temp_file.name

        try:
            return await self.diarize(temp_path)
        finally:
            os.unlink(temp_path)

    def merge_transcript_with_diarization(
        self,
        transcript_segments: List[Dict[str, Any]],
        diarization_segments: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        merged = []

        for trans_seg in transcript_segments:
            trans_mid = (trans_seg["start"] + trans_seg["end"]) / 2

            best_speaker = "UNKNOWN"
            best_overlap = 0

            for diar_seg in diarization_segments:
                overlap_start = max(trans_seg["start"], diar_seg["start"])
                overlap_end = min(trans_seg["end"], diar_seg["end"])
                overlap = max(0, overlap_end - overlap_start)

                if overlap > best_overlap:
                    best_overlap = overlap
                    best_speaker = diar_seg["speaker"]

            merged.append({
                "start": trans_seg["start"],
                "end": trans_seg["end"],
                "speaker": best_speaker,
                "text": trans_seg["text"]
            })

        return merged
