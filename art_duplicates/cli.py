import argparse
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.text import Text

from .report import write_report
from .scanner import scan


def main() -> int:
    parser = argparse.ArgumentParser(description="Поиск дубликатов локальных изображений")
    parser.add_argument("folder", type=Path, nargs="?", default=Path.cwd(), help="папка поиска")
    parser.add_argument("-r", "--recursive", action="store_true", help="включить подпапки")
    parser.add_argument("--no-html", action="store_true", help="вывести только консольный отчёт")
    args = parser.parse_args()
    root = args.folder.expanduser().resolve()
    if not root.is_dir():
        parser.error(f"Папка недоступна: {root}")

    console = Console()
    errors = Console(stderr=True)
    result = scan(root, args.recursive)
    for path, error in result.errors:
        errors.print(Text(f"Пропущено: {path} — {error}", style="yellow"))

    console.print(Text(f"Папка: {root}"))
    console.print(f"Проверено файлов: {result.checked}   Найдено пар: {len(result.matches)}")
    if not result.matches:
        return int(bool(result.errors))

    table = Table(header_style="bold cyan", show_lines=True, expand=True)
    table.add_column("Совпадение", ratio=1)
    table.add_column("Первый файл", ratio=2)
    table.add_column("Второй файл", ratio=2)
    for match in result.matches:
        table.add_row(
            Text(match.label, style="green" if match.exact else "yellow"),
            Text(str(match.first.relative_to(root))),
            Text(str(match.second.relative_to(root))),
        )
    console.print(table)

    if not args.no_html:
        try:
            report = write_report(result.matches, root)
        except OSError as error:
            errors.print(Text(f"Не удалось сохранить HTML-отчёт: {error}", style="yellow"))
            return 1
        console.print()
        console.print(Text("Открыть HTML-отчёт", style=f"bold cyan underline link {report.as_uri()}"))
        console.print(Text(str(report), style="dim"))
    return int(bool(result.errors))


if __name__ == "__main__":
    raise SystemExit(main())
