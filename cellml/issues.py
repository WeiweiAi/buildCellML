"""
Structured issue reporting.

Every step of the CellML pipeline (parse, validate, resolve imports, flatten,
analyse) reports what it found as an :class:`IssueLog`. This replaces the
HTML strings used by earlier versions while still offering HTML output via
:meth:`IssueLog.to_html` (and automatic rendering in Jupyter).
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from enum import IntEnum
from typing import Iterable, Iterator, Protocol

from libcellml import Issue, cellmlElementTypeAsString

__all__ = ["Level", "CellMLIssue", "IssueLog", "CellMLError", "collect_issues"]


class Level(IntEnum):
    """Severity of an issue (values mirror ``libcellml.Issue.Level``)."""

    ERROR = 0
    WARNING = 1
    MESSAGE = 2


@dataclass(frozen=True)
class CellMLIssue:
    """A single issue reported by libcellml or by this package."""

    source: str
    level: Level
    description: str
    element_type: str = ""
    reference: str = ""

    def __str__(self) -> str:
        text = f"[{self.source}] {self.level.name}: {self.description}"
        if self.element_type:
            text += f" (element: {self.element_type})"
        if self.reference:
            text += f" (rule: {self.reference})"
        return text


class _IssueLogger(Protocol):
    """Any libcellml logger: Parser, Validator, Importer, Analyser, Annotator..."""

    def issueCount(self) -> int: ...  # noqa: N802 - libcellml API
    def issue(self, index: int) -> Issue: ...


class IssueLog:
    """An ordered collection of :class:`CellMLIssue` objects.

    An empty log is falsy, so ``if issues:`` reads naturally as
    "were any issues reported?". Use :attr:`has_errors` to decide whether a
    step actually failed: warnings and messages are informational.
    """

    def __init__(self, issues: Iterable[CellMLIssue] = ()) -> None:
        self._issues: list[CellMLIssue] = list(issues)

    # -- building -----------------------------------------------------------
    def add(self, issue: CellMLIssue) -> None:
        self._issues.append(issue)

    def error(self, source: str, description: str) -> None:
        """Record an error raised by this package (not by libcellml)."""
        self.add(CellMLIssue(source, Level.ERROR, description))

    def extend(self, other: Iterable[CellMLIssue]) -> IssueLog:
        self._issues.extend(other)
        return self

    def __add__(self, other: IssueLog) -> IssueLog:
        return IssueLog([*self._issues, *other])

    # -- querying -----------------------------------------------------------
    @property
    def errors(self) -> list[CellMLIssue]:
        return [i for i in self._issues if i.level == Level.ERROR]

    @property
    def warnings(self) -> list[CellMLIssue]:
        return [i for i in self._issues if i.level == Level.WARNING]

    @property
    def has_errors(self) -> bool:
        return any(i.level == Level.ERROR for i in self._issues)

    def __iter__(self) -> Iterator[CellMLIssue]:
        return iter(self._issues)

    def __len__(self) -> int:
        return len(self._issues)

    def __bool__(self) -> bool:
        return bool(self._issues)

    def __getitem__(self, index: int) -> CellMLIssue:
        return self._issues[index]

    # -- rendering ----------------------------------------------------------
    def to_text(self) -> str:
        if not self._issues:
            return "No issues found."
        return "\n".join(str(i) for i in self._issues)

    def to_html(self) -> str:
        if not self._issues:
            return "No issues found.<br>"
        return "".join(html.escape(str(i)) + "<br>" for i in self._issues)

    def _repr_html_(self) -> str:  # Jupyter integration
        return self.to_html()

    def __str__(self) -> str:
        return self.to_text()

    def __repr__(self) -> str:
        return (
            f"IssueLog(errors={len(self.errors)}, warnings={len(self.warnings)}, "
            f"total={len(self)})"
        )


class CellMLError(RuntimeError):
    """Raised by high-level operations when a CellML step fails.

    The :attr:`issues` attribute holds the full :class:`IssueLog`.
    """

    def __init__(self, message: str, issues: IssueLog | None = None) -> None:
        self.issues = issues if issues is not None else IssueLog()
        detail = f"\n{self.issues.to_text()}" if self.issues else ""
        super().__init__(f"{message}{detail}")


def collect_issues(source: str, logger: _IssueLogger) -> IssueLog:
    """Convert the issues held by a libcellml logger into an :class:`IssueLog`."""
    log = IssueLog()
    for i in range(logger.issueCount()):
        issue = logger.issue(i)
        item = issue.item()
        element_type = cellmlElementTypeAsString(item.type()) if item is not None else ""
        log.add(
            CellMLIssue(
                source=source,
                level=Level(int(issue.level())),
                description=issue.description(),
                element_type=element_type,
                reference=issue.referenceHeading(),
            )
        )
    return log
