from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class Participant(BaseModel):
    id: str
    name: str
    role: str
    organization: str
    speaker_label: Optional[str] = None


class TranscriptSegment(BaseModel):
    start: float
    end: float
    speaker: str
    text: str
    role: Optional[str] = None


class MeetingDiscussion(BaseModel):
    id: str
    title: str
    date: datetime
    participants: List[Participant]
    transcript: List[TranscriptSegment]
    raw_audio_path: Optional[str] = None


class SummaryResult(BaseModel):
    advocacy_initiative: str
    park_design_suggestions: str
    environmental_concerns: str
    humanistic_care: str
    key_points: List[str]


class EmailRequest(BaseModel):
    to_emails: List[str]
    subject: str
    content_md: str
    meeting_id: str
