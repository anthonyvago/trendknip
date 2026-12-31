"""Figures of published clips, typed in by the user (docs/API.md, "Results")."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from ..db.results_store import Figures
from ..publish import figures, learning
from ..publish.errors import PublishError
from ..publish.validation import Id
from .errors import api_error

router = APIRouter(prefix="/api/results", tags=["results"])

_MOST = 10**12


class FiguresModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    views: int | None = Field(default=None, ge=0, le=_MOST)
    engaged_views: int | None = Field(default=None, ge=0, le=_MOST)
    viewed_percent: float | None = Field(default=None, ge=0, le=100)
    #: Above 100 when people watch a Short more than once.
    average_percent: float | None = Field(default=None, ge=0, le=1000)


class RowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    clip_id: str
    channel_id: str
    clip_title: str
    source_title: str
    published_at: str | None
    remote_url: str | None
    figures: FiguresModel | None


class ComparisonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subject: str
    metric: learning.Metric
    verdict: learning.Verdict
    first_count: int
    second_count: int
    first_median: float | None
    second_median: float | None
    split: float | None
    older: learning.Group | None


class ChannelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    channel_id: str
    channel_name: str
    rows: list[RowOut]
    filled: int
    comparisons: list[ComparisonOut]


class ResultsOut(BaseModel):
    enough: int
    step: int
    channels: list[ChannelOut]


class ResultIn(BaseModel):
    clip_id: Id
    #: Empty for a clip that was uploaded without Postiz.
    channel_id: str = Field(pattern=r"^[A-Za-z0-9_-]{0,100}$")
    figures: FiguresModel


@router.get("")
async def results() -> ResultsOut:
    channels = await asyncio.to_thread(figures.overview)
    return ResultsOut(
        enough=learning.ENOUGH,
        step=learning.STEP,
        channels=[ChannelOut.model_validate(c) for c in channels],
    )


@router.put("", status_code=204)
async def save(payload: ResultIn) -> None:
    values = Figures(**payload.figures.model_dump())
    try:
        await asyncio.to_thread(figures.save, payload.clip_id, payload.channel_id, values)
    except PublishError as exc:
        raise api_error(404, exc.code, exc.message) from None
