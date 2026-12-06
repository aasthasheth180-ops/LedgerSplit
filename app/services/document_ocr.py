import csv
import os
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO, StringIO
from typing import Protocol

from PIL import Image, ImageOps


@dataclass(frozen=True)
class RecognizedWord:
    text: str
    confidence: int
    left: int
    top: int
    width: int
    height: int


@dataclass(frozen=True)
class RecognizedLine:
    text: str
    confidence: int
    words: tuple[RecognizedWord, ...] = ()


class OCRProvider(Protocol):
    def recognize(self, image: bytes) -> list[RecognizedLine]: ...


class OCRFailure(Exception):
    pass


class TesseractOCR:
    def __init__(self, executable: str = "tesseract", timeout: int = 15):
        self.executable = executable
        self.timeout = timeout

    def recognize(self, image: bytes) -> list[RecognizedLine]:
        with Image.open(BytesIO(image)) as source:
            normalized = BytesIO()
            ImageOps.autocontrast(ImageOps.grayscale(source)).save(normalized, format="PNG")
        child_environment = {
            key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "TESSDATA_PREFIX")
            if key in os.environ
        }
        child_environment["OMP_THREAD_LIMIT"] = "1"
        try:
            result = subprocess.run(
                [self.executable, "stdin", "stdout", "-l", "eng", "--psm", "6", "tsv"],
                input=normalized.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=self.timeout, check=True, env=child_environment,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise OCRFailure("OCR unavailable") from exc
        if len(result.stdout) > 1_000_000:
            raise OCRFailure("OCR response too large")
        lines = defaultdict(list)
        try:
            for row in csv.DictReader(StringIO(result.stdout.decode("utf-8")), delimiter="\t"):
                if row.get("level") == "5" and row.get("text", "").strip():
                    identity = tuple(row[field] for field in (
                        "page_num", "block_num", "par_num", "line_num",
                    ))
                    lines[identity].append(RecognizedWord(
                        row["text"], int(float(row["conf"])),
                        *(int(row[key]) for key in ("left", "top", "width", "height")),
                    ))
        except (UnicodeError, KeyError, ValueError, OverflowError, csv.Error) as exc:
            raise OCRFailure("Invalid OCR response") from exc
        return [
            RecognizedLine(" ".join(word.text for word in words)[:500],
                           min(word.confidence for word in words), tuple(words))
            for words in list(lines.values())[:200]
        ]
