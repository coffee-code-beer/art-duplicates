import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
FORMATS = {"JPEG", "PNG", "WEBP"}
ANALYSIS_SIZE = (320, 320)


@dataclass(frozen=True)
class Match:
    first: Path
    second: Path
    exact: bool

    @property
    def label(self) -> str:
        return "Точная копия" if self.exact else "Вероятный дубль"


@dataclass
class ScanResult:
    matches: list[Match]
    errors: list[tuple[Path, str]]
    checked: int = 0


@dataclass(frozen=True)
class ImageSample:
    path: Path
    aspect: float
    pixels: Image.Image
    coarse: Image.Image


def image_paths(root: Path, recursive: bool, errors: list[tuple[Path, str]]) -> Iterator[Path]:
    def record_error(error: OSError) -> None:
        errors.append((Path(error.filename or root), str(error)))

    for folder, directories, files in os.walk(root, onerror=record_error):
        directories.sort(key=str.casefold)
        for name in sorted(files, key=str.casefold):
            path = Path(folder) / name
            if path.suffix.lower() in EXTENSIONS:
                yield path
        if not recursive:
            break


def file_digest(path: Path) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.digest()


def sample_image(path: Path) -> ImageSample | None:
    with Image.open(path, formats=sorted(FORMATS)) as source:
        if getattr(source, "is_animated", False):
            return None
        oriented = ImageOps.exif_transpose(source)
        aspect = oriented.width / oriented.height
        # Premultiplication ignores hidden RGB values under fully transparent pixels.
        premultiplied = oriented.convert("RGBA").convert("RGBa").resize(
            ANALYSIS_SIZE, Image.Resampling.LANCZOS
        )
        pixels = Image.merge("RGBA", premultiplied.split())
        coarse = pixels.resize((24, 24), Image.Resampling.BOX)
        return ImageSample(path, aspect, pixels, coarse)


def visually_matches(first: ImageSample, second: ImageSample) -> bool:
    if abs(first.aspect - second.aspect) > max(first.aspect, second.aspect) * 0.01:
        return False
    coarse_difference = ImageChops.difference(first.coarse, second.coarse)
    if max(ImageStat.Stat(coarse_difference).mean) > 7:
        return False

    channels = ImageChops.difference(first.pixels, second.pixels).split()
    difference = channels[0]
    for channel in channels[1:]:
        difference = ImageChops.lighter(difference, channel)
    if ImageStat.Stat(difference).mean[0] > 9:
        return False

    # Check overlapping neighborhoods so a changed detail cannot disappear in a global average.
    changed = difference.point([0 if value < 32 else 255 for value in range(256)])
    return changed.filter(ImageFilter.BoxBlur(5)).getextrema()[1] < 105


def scan(root: Path, recursive: bool = False) -> ScanResult:
    result = ScanResult([], [])
    exact_files: dict[bytes, list[Path]] = {}
    samples: list[tuple[ImageSample, list[Path]]] = []

    for path in image_paths(root, recursive, result.errors):
        try:
            digest = file_digest(path)
            copies = exact_files.get(digest)
            sample = sample_image(path) if copies is None else None
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            result.errors.append((path, str(error)))
            continue

        result.checked += 1
        if copies is not None:
            result.matches.extend(Match(file, path, True) for file in copies)
            copies.append(path)
        else:
            copies = exact_files[digest] = [path]
            if sample is not None:
                samples.append((sample, copies))

    for index, (second, second_copies) in enumerate(samples):
        for first, first_copies in samples[:index]:
            if visually_matches(first, second):
                result.matches.extend(
                    Match(left, right, False)
                    for left in first_copies
                    for right in second_copies
                )
    return result
