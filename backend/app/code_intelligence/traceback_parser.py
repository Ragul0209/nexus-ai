"""Read a Python error message: what went wrong, and where."""

import re
from dataclasses import dataclass

_FRAME = re.compile(r'^\s*File "([^"\n]+)", line (\d{1,7})(?:, in (.+))?$')
_LAST_LINE = re.compile(r"^([A-Za-z_][\w.]*)(?::\s+(.*))?$")
# For an error message without a traceback, for example from a log file.
_ERROR_NAME = re.compile(
    r"\b([A-Za-z_][\w.]{0,200}(?:Error|Exception))\b(?::[ \t]*([^\n]*))?"
)
_LIBRARY = re.compile(r"(^<)|/(site-packages|dist-packages|lib/python3[\d.]*|python3\d+/lib)/", re.I)


@dataclass(frozen=True)
class Frame:
    """One step of the traceback."""

    path: str  # always with "/"
    line: int
    function: str | None
    code: str | None  # the line of code that Python printed

    @property
    def is_library(self) -> bool:
        """Python itself or an installed package, not the user's own code."""
        return _LIBRARY.search(self.path) is not None


@dataclass(frozen=True)
class ParsedError:
    error_type: str | None  # "KeyError"
    message: str | None
    frames: list[Frame]  # in the printed order, so the last one failed
    description: str  # what the user wrote above the traceback


def parse_error(text: str) -> ParsedError:
    """Finds what it can. Ordinary sentences give an empty result."""
    lines = text.replace("\r\n", "\n").split("\n")
    frames = []
    after_last_frame = 0
    for number, line in enumerate(lines):
        match = _FRAME.match(line)
        if match is None:
            continue
        path, line_number, function = match.groups()
        after_last_frame = number + 1
        # The code is on the next line, further to the right. It can be missing.
        following = lines[number + 1] if number + 1 < len(lines) else ""
        has_code = following.startswith("    ") and not _FRAME.match(following)
        frames.append(
            Frame(
                path=path.replace("\\", "/"),
                line=int(line_number),
                function=function,
                code=following.strip() if has_code else None,
            )
        )

    if not frames:
        found = _ERROR_NAME.search(text)
        error_type, message = found.groups() if found else (None, None)
        return ParsedError(error_type, message, [], "")

    error_type = message = None
    for line in lines[after_last_frame:]:
        match = _LAST_LINE.match(line)
        if match is not None:
            error_type, message = match.groups()
            break
    description = text.partition("Traceback (most recent call last)")[0]
    description = "" if _FRAME.search(description) else description.strip()
    return ParsedError(error_type, message, frames, description)
