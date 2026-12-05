from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from .scanner import Match


def image_cell(path: Path, root: Path) -> str:
    url = escape(path.as_uri(), quote=True)
    name = escape(str(path.relative_to(root)))
    return (
        f'<td><a href="{url}"><img src="{url}" alt="" loading="lazy">'
        f"<span>{name}</span></a></td>"
    )


def write_report(matches: list[Match], root: Path) -> Path:
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", prefix="art-duplicates-", suffix=".html", delete=False
    ) as report:
        report.write("""<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Дубликаты изображений</title>
<style>
:root { color-scheme: light dark; }
body { font: 1rem system-ui, sans-serif; max-width: 76rem; margin: 2rem auto; padding: 0 1rem; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
th, td { padding: .8rem; border-bottom: 1px solid GrayText; text-align: left; vertical-align: top; }
th:first-child { width: 22%; }
img { display: block; width: 100%; height: 12rem; object-fit: contain; object-position: left center; }
span { display: block; overflow-wrap: anywhere; margin-top: .5rem; }
</style>
<h1>Дубликаты изображений</h1>
<table><thead><tr><th>Совпадение</th><th>Первый файл</th><th>Второй файл</th></tr></thead><tbody>
""")
        for match in matches:
            report.write(
                f"<tr><td>{escape(match.label)}</td>"
                f"{image_cell(match.first, root)}{image_cell(match.second, root)}</tr>\n"
            )
        report.write("</tbody></table></html>\n")
        return Path(report.name)
