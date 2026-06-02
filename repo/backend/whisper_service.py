import os
import tempfile
from typing import List, Dict, Any
import whisper


class WhisperService:
    def __init__(self, model_size: str = "base"):
        self.model = whisper.load_model(model_size)

    async def transcribe(self, audio_file_path: str) -> List[Dict[str, Any]]:
        result = self.model.transcribe(
            audio_file_path,
            language="zh",
            verbose=False,
            word_timestamps=True
        )

        segments = []
        for segment in result["segments"]:
            segments.append({
                "start": segment["start"],
                "end": segment["end"],
                "text": segment["text"].strip(),
                "words": [
                    {
                        "word": word["word"],
                        "start": word["start"],
                        "end": word["end"]
                    }
                    for word in segment.get("words", [])
                ]
            })

        return segments

    async def transcribe_from_bytes(self, audio_bytes: bytes) -> List[Dict[str, Any]]:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_file:
            temp_file.write(audio_bytes)
            temp_path = temp_file.name

        try:
            return await self.transcribe(temp_path)
        finally:
            os.unlink(temp_path)
