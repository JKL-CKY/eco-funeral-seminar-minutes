import os
from typing import List, Dict, Any
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()


class OpenAIService:
    def __init__(self, api_key: str = None):
        self.client = AsyncOpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY")
        )

    async def generate_summary(
        self,
        transcript_with_speakers: List[Dict[str, Any]],
        participants: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        full_transcript = self._format_transcript(transcript_with_speakers, participants)

        prompt = f"""你是一位专业的会议纪要撰写助手，专注于生态葬法推广研讨会的内容整理。
请基于以下会议内容，生成一份专业的会议纪要，包含以下四个部分：

1. 宣传倡议：提炼本次研讨会的核心精神，形成可对外发布的宣传倡议文案
2. 园区设计建议：基于讨论内容，为树葬、花葬等生态葬园区提供具体的设计建议
3. 环保诉求：整理会上提出的关于生态环境保护的具体诉求和建议
4. 人文关怀：整理会上关于殡葬人文关怀、家属情感需求等方面的讨论要点

另外，请列出5-8个本次会议的核心要点。

会议参与者信息：
{self._format_participants(participants)}

会议转写内容：
{full_transcript}

请以JSON格式返回，包含以下字段：
- advocacy_initiative: 宣传倡议（约300-500字）
- park_design_suggestions: 园区设计建议（约300-500字）
- environmental_concerns: 环保诉求（约200-300字）
- humanistic_care: 人文关怀（约200-300字）
- key_points: 核心要点列表（5-8条）
"""

        response = await self.client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {
                    "role": "system",
                    "content": "你是一位专业的会议纪要撰写助手，擅长从会议讨论中提取关键信息并生成结构化的会议纪要。请严格按照要求的JSON格式返回结果。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            response_format={"type": "json_object"}
        )

        import json
        result = json.loads(response.choices[0].message.content)
        return result

    def _format_transcript(
        self,
        transcript_with_speakers: List[Dict[str, Any]],
        participants: List[Dict[str, Any]]
    ) -> str:
        speaker_map = {}
        for p in participants:
            if p.get("speaker_label"):
                speaker_map[p["speaker_label"]] = f"{p['name']}({p['role']})"

        formatted = []
        for seg in transcript_with_speakers:
            speaker_info = speaker_map.get(seg["speaker"], seg["speaker"])
            formatted.append(f"[{seg['start']:.1f}s] {speaker_info}: {seg['text']}")

        return "\n".join(formatted)

    def _format_participants(self, participants: List[Dict[str, Any]]) -> str:
        return "\n".join([
            f"- {p['name']} | {p['role']} | {p['organization']}"
            for p in participants
        ])

    async def generate_markdown_minutes(
        self,
        meeting_title: str,
        meeting_date: str,
        participants: List[Dict[str, Any]],
        summary_result: Dict[str, Any]
    ) -> str:
        md_content = f"""# 生态葬法推广研讨会会议纪要

## 会议基本信息
- **会议主题**：{meeting_title}
- **会议时间**：{meeting_date}

## 参会人员
| 姓名 | 职务 | 单位 |
|------|------|------|
"""

        for p in participants:
            md_content += f"| {p['name']} | {p['role']} | {p['organization']} |\n"

        md_content += f"""
## 一、宣传倡议

{summary_result.get('advocacy_initiative', '')}

## 二、园区设计建议

{summary_result.get('park_design_suggestions', '')}

## 三、环保诉求

{summary_result.get('environmental_concerns', '')}

## 四、人文关怀

{summary_result.get('humanistic_care', '')}

## 五、核心要点

"""

        for idx, point in enumerate(summary_result.get('key_points', []), 1):
            md_content += f"{idx}. {point}\n"

        md_content += """
---
*本纪要由AI自动生成，如有疑问请联系会议组织者。*
"""

        return md_content
