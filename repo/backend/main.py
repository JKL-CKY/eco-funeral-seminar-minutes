import os
import uuid
from datetime import datetime
from typing import List, Dict, Any
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

from models import (
    Participant,
    TranscriptSegment,
    MeetingDiscussion,
    SummaryResult,
    EmailRequest
)
from whisper_service import WhisperService
from pyannote_service import PyannoteService
from openai_service import OpenAIService
from email_service import EmailService

app = FastAPI(title="生态葬法推广研讨会纪要系统", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("uploads", exist_ok=True)
os.makedirs("outputs", exist_ok=True)

whisper_service = WhisperService(model_size="base")
pyannote_service = PyannoteService()
openai_service = OpenAIService()
email_service = EmailService()

meetings_db: Dict[str, Dict[str, Any]] = {}


@app.get("/")
async def root():
    return {
        "name": "生态葬法推广研讨会纪要系统",
        "version": "1.0.0",
        "endpoints": {
            "POST /api/upload-audio": "上传会议音频",
            "POST /api/transcribe": "音频转写",
            "POST /api/diarize": "说话人分离",
            "POST /api/merge": "合并转写与说话人信息",
            "POST /api/summarize": "生成会议摘要",
            "POST /api/send-email": "发送会议纪要邮件",
            "GET /api/meetings": "获取会议列表",
            "GET /api/meetings/{meeting_id}": "获取会议详情"
        }
    }


@app.post("/api/upload-audio")
async def upload_audio(file: UploadFile = File(...)):
    meeting_id = str(uuid.uuid4())
    file_location = f"uploads/{meeting_id}_{file.filename}"

    with open(file_location, "wb") as buffer:
        content = await file.read()
        buffer.write(content)

    meetings_db[meeting_id] = {
        "id": meeting_id,
        "audio_path": file_location,
        "upload_time": datetime.now().isoformat(),
        "status": "uploaded"
    }

    return {"meeting_id": meeting_id, "status": "uploaded", "file_path": file_location}


@app.post("/api/transcribe/{meeting_id}")
async def transcribe_meeting(meeting_id: str):
    meeting = meetings_db.get(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")

    audio_path = meeting.get("audio_path")
    if not audio_path or not os.path.exists(audio_path):
        raise HTTPException(status_code=400, detail="音频文件不存在")

    transcript = await whisper_service.transcribe(audio_path)
    meeting["transcript"] = transcript
    meeting["status"] = "transcribed"

    return {"meeting_id": meeting_id, "transcript": transcript, "status": "transcribed"}


@app.post("/api/diarize/{meeting_id}")
async def diarize_meeting(meeting_id: str):
    meeting = meetings_db.get(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")

    audio_path = meeting.get("audio_path")
    if not audio_path or not os.path.exists(audio_path):
        raise HTTPException(status_code=400, detail="音频文件不存在")

    diarization = await pyannote_service.diarize(audio_path)
    meeting["diarization"] = diarization
    meeting["status"] = "diarized"

    return {"meeting_id": meeting_id, "diarization": diarization, "status": "diarized"}


@app.post("/api/merge/{meeting_id}")
async def merge_transcript_and_diarization(meeting_id: str, participants: List[Participant]):
    meeting = meetings_db.get(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")

    transcript = meeting.get("transcript")
    diarization = meeting.get("diarization")

    if not transcript:
        raise HTTPException(status_code=400, detail="请先进行音频转写")
    if not diarization:
        raise HTTPException(status_code=400, detail="请先进行说话人分离")

    merged = pyannote_service.merge_transcript_with_diarization(transcript, diarization)

    speaker_role_map = {}
    for p in participants:
        if p.speaker_label:
            speaker_role_map[p.speaker_label] = {
                "name": p.name,
                "role": p.role,
                "organization": p.organization
            }

    for seg in merged:
        speaker_info = speaker_role_map.get(seg["speaker"], {})
        seg["speaker_name"] = speaker_info.get("name", seg["speaker"])
        seg["role"] = speaker_info.get("role", "未知")

    meeting["merged_transcript"] = merged
    meeting["participants"] = [p.dict() for p in participants]
    meeting["status"] = "merged"

    return {"meeting_id": meeting_id, "merged_transcript": merged, "status": "merged"}


@app.post("/api/summarize/{meeting_id}")
async def summarize_meeting(meeting_id: str, meeting_info: Dict[str, Any]):
    meeting = meetings_db.get(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")

    merged_transcript = meeting.get("merged_transcript")
    participants = meeting.get("participants", [])

    if not merged_transcript:
        raise HTTPException(status_code=400, detail="请先合并转写和说话人信息")

    summary = await openai_service.generate_summary(merged_transcript, participants)

    md_minutes = await openai_service.generate_markdown_minutes(
        meeting_title=meeting_info.get("title", "生态葬法推广研讨会"),
        meeting_date=meeting_info.get("date", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        participants=participants,
        summary_result=summary
    )

    output_file = f"outputs/{meeting_id}_minutes.md"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(md_minutes)

    meeting["summary"] = summary
    meeting["markdown_minutes"] = md_minutes
    meeting["title"] = meeting_info.get("title", "生态葬法推广研讨会")
    meeting["date"] = meeting_info.get("date")
    meeting["status"] = "summarized"

    return {
        "meeting_id": meeting_id,
        "summary": summary,
        "markdown_minutes": md_minutes,
        "output_file": output_file,
        "status": "summarized"
    }


@app.post("/api/send-email")
async def send_email(request: EmailRequest):
    meeting = meetings_db.get(request.meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")

    md_content = request.content_md or meeting.get("markdown_minutes", "")
    if not md_content:
        raise HTTPException(status_code=400, detail="没有可用的会议纪要内容")

    success = await email_service.send_markdown_email(
        to_emails=request.to_emails,
        subject=request.subject,
        markdown_content=md_content,
        attachment_name=f"会议纪要_{meeting.get('title', '生态葬法研讨会')}.md"
    )

    if success:
        meeting["email_sent"] = True
        meeting["email_recipients"] = request.to_emails
        return {"status": "success", "message": "邮件发送成功", "recipients": request.to_emails}
    else:
        raise HTTPException(status_code=500, detail="邮件发送失败")


@app.get("/api/meetings")
async def get_meetings():
    meetings_list = []
    for meeting_id, meeting in meetings_db.items():
        meetings_list.append({
            "id": meeting_id,
            "title": meeting.get("title", "未命名会议"),
            "upload_time": meeting.get("upload_time"),
            "status": meeting.get("status", "unknown"),
            "has_summary": "summary" in meeting,
            "email_sent": meeting.get("email_sent", False)
        })
    return {"meetings": meetings_list}


@app.get("/api/meetings/{meeting_id}")
async def get_meeting_detail(meeting_id: str):
    meeting = meetings_db.get(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")
    return meeting


@app.post("/api/process-full-pipeline")
async def process_full_pipeline(
    title: str = "生态葬法推广研讨会",
    participants: List[Participant] = None,
    file: UploadFile = File(...)
):
    meeting_id = str(uuid.uuid4())
    file_location = f"uploads/{meeting_id}_{file.filename}"

    with open(file_location, "wb") as buffer:
        content = await file.read()
        buffer.write(content)

    meetings_db[meeting_id] = {
        "id": meeting_id,
        "audio_path": file_location,
        "upload_time": datetime.now().isoformat(),
        "title": title,
        "participants": [p.dict() for p in participants] if participants else [],
        "status": "uploaded"
    }

    transcript = await whisper_service.transcribe(file_location)
    meetings_db[meeting_id]["transcript"] = transcript
    meetings_db[meeting_id]["status"] = "transcribed"

    diarization = await pyannote_service.diarize(file_location)
    meetings_db[meeting_id]["diarization"] = diarization
    meetings_db[meeting_id]["status"] = "diarized"

    merged = pyannote_service.merge_transcript_with_diarization(transcript, diarization)

    if participants:
        speaker_role_map = {}
        for p in participants:
            if p.speaker_label:
                speaker_role_map[p.speaker_label] = {
                    "name": p.name,
                    "role": p.role
                }
        for seg in merged:
            speaker_info = speaker_role_map.get(seg["speaker"], {})
            seg["speaker_name"] = speaker_info.get("name", seg["speaker"])
            seg["role"] = speaker_info.get("role", "未知")

    meetings_db[meeting_id]["merged_transcript"] = merged
    meetings_db[meeting_id]["status"] = "merged"

    summary = await openai_service.generate_summary(
        merged,
        [p.dict() for p in participants] if participants else []
    )

    md_minutes = await openai_service.generate_markdown_minutes(
        meeting_title=title,
        meeting_date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        participants=[p.dict() for p in participants] if participants else [],
        summary_result=summary
    )

    output_file = f"outputs/{meeting_id}_minutes.md"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(md_minutes)

    meetings_db[meeting_id]["summary"] = summary
    meetings_db[meeting_id]["markdown_minutes"] = md_minutes
    meetings_db[meeting_id]["status"] = "completed"

    return {
        "meeting_id": meeting_id,
        "status": "completed",
        "summary": summary,
        "markdown_minutes": md_minutes,
        "output_file": output_file
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
