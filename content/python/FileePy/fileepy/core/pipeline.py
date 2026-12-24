"""Conversion pipeline translated/adapted from Filee.Core.JobQueue/ConversionService."""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

from .converter import Converter, ConverterResult
from .errors import ConversionError, MissingDependency, UnsupportedConversion
from .registry import registry
from .routing import RoutePlanner, RouteStep


class JobState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ConversionJob:
    """A single file conversion job, possibly spanning multiple steps."""
    source: Path
    target: Path
    source_format: str
    target_format: str
    route: List[RouteStep] = field(default_factory=list)
    state: JobState = JobState.PENDING
    outputs: List[Path] = field(default_factory=list)
    error: Optional[str] = None
    progress: float = 0.0

    def describe(self) -> str:
        chain = " -> ".join([self.source_format] + [s.target for s in self.route])
        return f"{self.source.name}: {chain}"


def _converter_for(source: str, target: str) -> Optional[Converter]:
    s = registry.get(source)
    t = registry.get(target)
    s_id = s.id if s else source.lower().lstrip(".")
    t_id = t.id if t else target.lower().lstrip(".")
    for conv in _all_converters():
        if conv.supports(s_id, t_id):
            return conv
    return None


# Converters are registered here when the engines package is imported.
_CONVERTERS: List[Converter] = []


def register_converter(conv: Converter) -> Converter:
    _CONVERTERS.append(conv.register())
    return conv


def _all_converters() -> List[Converter]:
    if not _CONVERTERS:
        # Lazy-import engines so merely importing fileepy has no heavy deps.
        from ..engines import load_all
        load_all()
    return _CONVERTERS


def run_job(
    job: ConversionJob,
    planner: Optional[RoutePlanner] = None,
    options: Optional[dict] = None,
    progress_cb: Optional[Callable[[ConversionJob], None]] = None,
) -> ConversionJob:
    """Execute a conversion job in place and return it with final state."""
    planner = planner or RoutePlanner()
    options = options or {}
    try:
        if not job.route:
            job.route = planner.plan(job.source_format, job.target_format)
        job.state = JobState.RUNNING
        total = max(len(job.route), 1)
        current = job.source
        workdir = Path(tempfile.mkdtemp(prefix="fileepy-"))
        try:
            for i, step in enumerate(job.route):
                conv = _converter_for(step.source, step.target)
                if conv is None:
                    raise ConversionError(
                        f"No converter registered for edge {step.source}->{step.target}")
                conv.require()
                # Determine the extension for this intermediate output.
                is_last = i == len(job.route) - 1
                if is_last:
                    out = job.target
                else:
                    out = workdir / f"step{i}_{job.source.stem}.{step.target}"
                out.parent.mkdir(parents=True, exist_ok=True)
                result = conv.convert_file(
                    current, out, step.source, step.target,
                    final=is_last, **options,
                )
                if result.skipped:
                    job.outputs = result.outputs or [out]
                else:
                    job.outputs = result.outputs or ([out] if out.exists() else [])
                if not job.outputs:
                    raise ConversionError(
                        f"{conv.id} produced no output for {step.source}->{step.target}")
                current = job.outputs[0]
                job.progress = (i + 1) / total
                if progress_cb:
                    progress_cb(job)
            job.state = JobState.COMPLETED
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
    except (UnsupportedConversion, MissingDependency, ConversionError) as exc:
        job.state = JobState.FAILED
        job.error = str(exc)
    except Exception as exc:  # keep the job object consistent on any failure
        job.state = JobState.FAILED
        job.error = f"{type(exc).__name__}: {exc}"
    return job


def convert(
    source: str | Path,
    target_format: str,
    output: Optional[str | Path] = None,
    *,
    source_format: Optional[str] = None,
    options: Optional[dict] = None,
    planner: Optional[RoutePlanner] = None,
) -> ConversionJob:
    """Convenience one-shot conversion.

    ``output`` may be a file path or a directory. When a directory is given,
    the output file keeps the source stem with the new extension.
    """
    src = Path(source).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(src)
    sfmt = source_format or src.suffix.lstrip(".").lower()
    tfmt = registry.get(target_format)
    tfmt_id = tfmt.id if tfmt else target_format.lower().lstrip(".")

    if output is None:
        dst = src.with_suffix("." + tfmt_id)
    else:
        out = Path(output).expanduser().resolve()
        dst = out / f"{src.stem}.{tfmt_id}" if out.is_dir() else out

    job = ConversionJob(src, dst, sfmt, tfmt_id)
    return run_job(job, planner=planner, options=options)
