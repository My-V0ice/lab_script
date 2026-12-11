
import json
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REPORT_PATH = BASE_DIR / 'Отчёт.txt'
STATE_PATH = BASE_DIR / 'Состояние.json'


def append_report(folder, message):
    stamp = datetime.now().strftime('%d.%m.%Y %H:%M')

    with REPORT_PATH.open('a', encoding='utf-8') as report:
        report.write(
            f'{stamp} — папка «{folder.name}»\n'
            f'{message}\n\n'
        )


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv

    if len(args) != 1:
        print(
            'Укажите папку: python monitor.py Входящие',
            file=sys.stderr
        )
        return 2

    folder = BASE_DIR / args[0]

    try:
        folder = folder.resolve()

        if not folder.is_dir():
            append_report(
                folder,
                'Папка не найдена. Проверьте её название и расположение.'
            )
            return 3

        # Получаем список файлов, исключая скрытые.
        current = {
            p.name for p in folder.iterdir()
            if not p.name.startswith('.') and p.is_file()
        }

        # Загружаем состояние предыдущей проверки.
        state = {}

        if STATE_PATH.exists():
            state = json.loads(
                STATE_PATH.read_text(encoding='utf-8')
            )

            if not isinstance(state, dict) or any(
                not isinstance(v, list)
                or not all(isinstance(n, str) for n in v)
                for v in state.values()
            ):
                raise ValueError('Некорректный список файлов')

        key = str(folder)

        if key not in state:
            message = (
                f'Первая проверка. Файлов в папке: {len(current)}.'
            )
        else:
            previous = set(state[key])

            added = sorted(current - previous)
            removed = sorted(previous - current)

            changes = []

            if added:
                changes.append(
                    'Появились: ' + ', '.join(added)
                )

            if removed:
                changes.append(
                    'Исчезли: ' + ', '.join(removed)
                )

            message = (
                '\n'.join(changes)
                if changes
                else 'Ничего не изменилось.'
            )

        append_report(folder, message)

        # Сохраняем текущее состояние.
        state[key] = sorted(current)

        temporary = STATE_PATH.with_suffix('.tmp')

        temporary.write_text(
            json.dumps(state, ensure_ascii=False, indent=2),
            encoding='utf-8'
        )

        temporary.replace(STATE_PATH)

        return 0

    except (OSError, ValueError, RuntimeError):
        message = (
            'Не удалось проверить папку или сохранить данные. '
            'Проверьте права доступа и служебные файлы.'
        )

        try:
            append_report(folder, message)
        except OSError:
            print(message, file=sys.stderr)

        return 2


if __name__ == '__main__':
    sys.exit(main())
