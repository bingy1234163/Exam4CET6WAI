"""Pydantic schemas for Exam4CET6WAI REST API and typed chat widgets."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    target_score: Optional[int] = Field(default=None, ge=300, le=710)
    exam_date: Optional[str] = None
    persona_version: Optional[Literal["V1_CRAMMER", "V2_HIGH_SCORE", "V3_FOUNDATION"]] = None
    avg_daily_minutes: Optional[int] = Field(default=None, ge=15, le=240)
    weekday_minutes_map: Optional[Dict[str, int]] = None
    chat_retention_days: Optional[int] = Field(default=None, ge=1, le=365)


class DiagnosticSubmission(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    answers: Dict[str, str]
    duration_sec: int = 600


class PlanGenerateRequest(BaseModel):
    target_score: Optional[int] = Field(default=None, ge=300, le=710)
    exam_date: Optional[str] = None
    avg_daily_minutes: Optional[int] = Field(default=None, ge=15, le=240)
    weekday_minutes_map: Optional[Dict[str, int]] = None


class TaskStatusUpdate(BaseModel):
    completed: bool


class McqSubmission(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    section: Literal["listening", "reading"]
    subsection: str = ""
    answers: Dict[str, str]
    duration_sec: int = 300


class WritingGradeRequest(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    prompt: str
    essay_text: str
    target_band: int = Field(default=425, ge=425, le=600)


class TranslationGradeRequest(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    source_chinese: str
    translation_text: str
    reference_english: str = ""
    target_band: int = Field(default=425, ge=425, le=600)


class MockExamSubmission(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    mcq_answers: Dict[str, str] = Field(default_factory=dict)
    essay_text: str = ""
    translation_text: str = ""
    duration_sec: int = 7800
    mode: Literal["timed", "flexible"] = "timed"


class SimilarPracticeRequest(BaseModel):
    section: Literal["listening", "reading", "writing", "translation"]
    subsection: str = ""
    difficulty_mode: Literal["same", "step_up", "target_error"] = "same"
    current_item_id: Optional[str] = None
    exclude_ids: List[str] = Field(default_factory=list)


class MistakeRedrillRequest(BaseModel):
    selected_answer: str


class VocabCreateRequest(BaseModel):
    word: str
    meaning: str = ""
    source_sentence: str
    section: str = "reading"
    question_number: Optional[int] = None
    audio_ref: Dict[str, Any] = Field(default_factory=dict)


class VocabReviewRequest(BaseModel):
    rating: Literal["again", "hard", "good", "easy"]


class ChatContext(BaseModel):
    active_tab: str = "dashboard"
    exam_id: str = "cet6-mock-demo-001"
    section: Optional[str] = None
    subsection: Optional[str] = None
    question_number: Optional[int] = None
    selected_text: Optional[str] = None
    audio_item_id: Optional[str] = None
    audio_title: Optional[str] = None
    audio_script: Optional[str] = None
    focus_line_index: Optional[int] = None
    analytics_slice: Optional[Dict[str, Any]] = None


class ChatMessageRequest(BaseModel):
    message: str
    context: ChatContext = Field(default_factory=ChatContext)
    voice_mode: bool = False


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=6000)
    base_wpm: int = Field(160, ge=90, le=260)
    voice_preset: str = Field("helen", max_length=32)
    dialogue_mode: bool = True
    speaker_voices: Optional[Dict[str, str]] = None
