
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import monitor


class MonitorTests(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.base = Path(temp.name)
        self.folder = self.base / 'Входящие'
        self.folder.mkdir()

        self.report = self.base / 'Отчёт.txt'
        self.state = self.base / 'Состояние.json'

        patches = patch.multiple(
            monitor,
            BASE_DIR=self.base,
            REPORT_PATH=self.report,
            STATE_PATH=self.state
        )

        patches.start()
        self.addCleanup(patches.stop)

    def run_monitor(self):
        return monitor.main(['Входящие'])

    def text(self):
        return self.report.read_text(encoding='utf-8')

    def add(self, name):
        (self.folder / name).write_text(
            'Учебный файл',
            encoding='utf-8'
        )

    # Проверка первого запуска.
    def test_first_check(self):
        self.add('Пример.txt')
        self.add('Заметка.txt')

        self.assertEqual(self.run_monitor(), 0)
        self.assertIn(
            'Первая проверка. Файлов в папке: 2.',
            self.text()
        )

        self.assertRegex(
            self.text(),
            r'^\d{2}\.\d{2}\.\d{4} \d{2}:\d{2} — папка «Входящие»'
        )

        self.assertTrue(self.state.is_file())

    # Проверка отсутствия изменений и дополнения отчёта.
    def test_unchanged_and_append(self):
        self.add('Пример.txt')

        self.assertEqual(self.run_monitor(), 0)
        first = self.text()

        self.assertEqual(self.run_monitor(), 0)
        self.assertTrue(self.text().startswith(first))
        self.assertIn(
            'Ничего не изменилось.',
            self.text()[len(first):]
        )

    # Проверка появления и исчезновения файлов.
    def test_added_and_removed(self):
        self.add('Пример.txt')

        self.assertEqual(self.run_monitor(), 0)

        (self.folder / 'Пример.txt').unlink()
        self.add('договор.docx')

        self.assertEqual(self.run_monitor(), 0)
        self.assertIn(
            'Появились: договор.docx\nИсчезли: Пример.txt',
            self.text()
        )

        self.assertEqual(self.run_monitor(), 0)
        self.assertTrue(
            self.text().rstrip().endswith(
                'Ничего не изменилось.'
            )
        )

    # Проверка отсутствия папки.
    def test_missing_folder(self):
        self.add('Пример.txt')
        self.assertEqual(self.run_monitor(), 0)

        previous = self.state.read_bytes()

        self.folder.rename(self.base / 'Резерв')

        self.assertEqual(self.run_monitor(), 3)
        self.assertIn('Папка не найдена.', self.text())
        self.assertEqual(self.state.read_bytes(), previous)

        (self.base / 'Резерв').rename(self.folder)

        self.assertEqual(self.run_monitor(), 0)
        self.assertTrue(
            self.text().rstrip().endswith(
                'Ничего не изменилось.'
            )
        )

    # Проверка скрытых файлов и вложенных папок.
    def test_hidden_and_subfolders(self):
        self.add('.hidden')
        self.add('видимый.txt')

        sub = self.folder / 'Подпапка'
        sub.mkdir()
        (sub / 'вложенный.txt').touch()

        self.assertEqual(self.run_monitor(), 0)
        self.assertIn(
            'Файлов в папке: 1.',
            self.text()
        )

        self.add('.new')

        self.assertEqual(self.run_monitor(), 0)
        self.assertTrue(
            self.text().rstrip().endswith(
                'Ничего не изменилось.'
            )
        )

    # Проверка пустой папки.
    def test_empty_folder(self):
        self.assertEqual(self.run_monitor(), 0)
        self.assertIn(
            'Файлов в папке: 0.',
            self.text()
        )

    # Проверка повреждённого файла состояния.
    def test_corrupted_state(self):
        self.state.write_text(
            'broken',
            encoding='utf-8'
        )

        self.assertEqual(self.run_monitor(), 2)
        self.assertIn(
            'Не удалось проверить папку',
            self.text()
        )

    # Проверка запуска из другой директории.
    def test_cli_from_another_directory(self):
        script = self.base / 'monitor.py'
        script.write_bytes(
            Path(monitor.__file__).read_bytes()
        )

        other = self.base / 'Другая папка'
        other.mkdir()

        result = subprocess.run(
            [sys.executable, str(script), 'Входящие'],
            cwd=other,
            capture_output=True
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b'')
        self.assertIn('Первая проверка.', self.text())

        self.folder.rmdir()

        result = subprocess.run(
            [sys.executable, str(script), 'Входящие'],
            cwd=other,
            capture_output=True
        )

        self.assertEqual(result.returncode, 3)
        self.assertEqual(result.stderr, b'')
        self.assertIn('Папка не найдена.', self.text())


if __name__ == '__main__':
    unittest.main()
