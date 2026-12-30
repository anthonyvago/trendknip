"""Video processing pipeline stages."""

from __future__ import annotations

from enum import StrEnum

__all__ = ["STAGES", "Stage"]


class Stage(StrEnum):
    """Ordered pipeline stages.

    Stage order matters: a job that fails at ``REFRAME`` resumes from
    ``REFRAME``, reusing the artifacts every earlier stage left in
    ``work/{job_id}/``.

    Exporting is not a stage. It is a separate action of the user, after
    looking at the clips.
    """

    DOWNLOAD = "download"  # only for a source that has no file yet
    PREPARE = "prepare"
    TRANSCRIBE = "transcribe"
    HIGHLIGHTS = "highlights"
    REFRAME = "reframe"
    CAPTIONS = "captions"


#: Canonical stage order.
STAGES: tuple[Stage, ...] = tuple(Stage)
