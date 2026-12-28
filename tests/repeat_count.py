"""运行 python tests/repeat_count.py <DanmakuFactory 可执行文件路径>。"""
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from xml.etree import ElementTree as ET


class RepeatCount(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cwd = Path(folder.name)
        (self.cwd / 'count.json').write_text('{"showRepeatCount": true}', encoding='utf-8')
        # 程序会自动读取可执行文件旁的配置，用隔离副本检查出厂默认值。
        self.cli = shutil.copy2(cli, self.cwd)

    def convert(self, name, rows, *options):
        doc = ET.Element('i')
        for time, mode, text in rows:
            ET.SubElement(doc, 'd', p=f'{time},{mode},25,16777215,0,0,a,1').text = text
        ET.ElementTree(doc).write(self.cwd / 'in.xml', encoding='utf-8', xml_declaration=True)
        output = name + '.ass'
        subprocess.run([self.cli, '-o', output, '-i', 'in.xml', '-s', '12', '-f', '5', *options],
                       cwd=self.cwd, check=True, capture_output=True, timeout=15)
        lines = (self.cwd / output).read_text(encoding='utf-8-sig').splitlines()
        return [line.split(',', 9) for line in lines if line.startswith(('Dialogue:', 'Comment:'))]

    def test_window_and_original_comments(self):
        rows = [(0, 1, '好耶'), (1, 1, '好耶'), (3, 1, '别的'), (11.99, 1, '好耶'), (12, 1, '好耶')]
        saved = self.convert('saved', rows, '-b', 'REPEAT', '-c', 'count.json', '--saveblocked', 'true')
        shown = [e for e in saved if e[0].startswith('Dialogue:')]
        hidden = [e for e in saved if e[0].startswith('Comment:')]
        self.assertEqual([e[1] for e in shown], ['0:00:00.00', '0:00:03.00', '0:00:12.00'])
        self.assertEqual([re.sub(r'^\{[^}]*\}', '', e[9]) for e in shown], [r'好耶\h×3', '别的', '好耶'])
        self.assertEqual([e[9].split('}')[-1] for e in hidden], ['好耶', '好耶'])
        self.assertEqual(shown, self.convert('drop', rows, '-b', 'REPEAT', '--showrepeatcount', 'true',
                                             '--saveblocked', 'false'))
        # 手写同样的正文，滚动轨迹和占用的行也应相同。
        literal = [(0, 1, '好耶 ×3'), (3, 1, '别的'), (12, 1, '好耶')]
        self.assertEqual(shown, self.convert('literal', literal))

    def test_opt_in(self):
        rows = [(0, 1, 'A'), (1, 1, 'A')]
        original = self.convert('default', rows, '-b', 'REPEAT', '--saveblocked', 'false')
        self.assertEqual(len(original), 1)
        self.assertTrue(original[0][9].endswith('}A'))
        self.assertEqual(self.convert('plain', rows), self.convert('only', rows, '--showrepeatcount', 'true'))
        self.assertEqual(original, self.convert('off', rows, '-b', 'REPEAT', '--saveblocked', 'false',
                                                '-c', 'count.json', '--showrepeatcount', 'false'))

    def test_escaped_text_and_reimport(self):
        text = '光 ' * 239 + '🌟'
        escaped = text.replace(' ', r'\h')
        options = ('-b', 'REPEAT', '--showrepeatcount', 'true', '--saveblocked', 'true')
        events = self.convert('long', [(0, 6, text), (1, 6, text)], *options)
        self.assertEqual([e[9].split('}')[-1] for e in events], [escaped + r'\h×2', escaped])
        subprocess.run([self.cli, '-o', 'back.ass', '-i', 'long.ass', *options],
                       cwd=self.cwd, check=True, capture_output=True, timeout=15)
        lines = (self.cwd / 'back.ass').read_text(encoding='utf-8-sig').splitlines()
        self.assertEqual([line.split('}')[-1] for line in lines if line.startswith('Dialogue:')],
                         [escaped + r'\h×2'])

    def test_ignore_special_and_blocked_types(self):
        special = '[0.45,0.3,"1-1",7,"好耶",0,0,0.45,0.3,0,0,true,"Microsoft YaHei",1]'
        rows = [(0, 1, '好耶'), (1, 7, special), (2, 5, '好耶'), (3, 6, '好耶')]
        events = self.convert('mixed', rows, '-b', 'TOP-REPEAT', '--showrepeatcount', 'true',
                              '--saveblocked', 'true')
        self.assertEqual([(e[3], e[9].split('}')[-1]) for e in events],
                         [('R2L', r'好耶\h×2'), ('SP', '好耶'), ('TOP', '好耶'), ('L2R', '好耶')])
        self.assertEqual([e[3] for e in events if e[0].startswith('Comment:')], ['TOP', 'L2R'])

    def test_no_room_for_first_copy(self):
        rows = [(0, 5, 'A'), (1, 5, 'B'), (5, 5, 'B'), (6, 5, 'B')]
        events = self.convert('crowded', rows, '-b', 'REPEAT', '--showrepeatcount', 'true',
                              '--saveblocked', 'true', '--displayarea', '0.04', '-d', '-1')
        self.assertEqual([(e[0].split(':')[0], e[9].split('}')[-1]) for e in events],
                         [('Dialogue', 'A'), ('Comment', 'B'), ('Dialogue', r'B\h×2'), ('Comment', 'B')])

    def test_fixed_window_and_literal_suffix(self):
        rows = [(0, 5, 'A ×7'), (4.99, 1, 'A ×7'), (5, 4, 'A ×7')]
        events = self.convert('fixed', rows, '-b', 'REPEAT', '--showrepeatcount', 'true', '--saveblocked', 'false')
        self.assertEqual([(e[3], e[9].split('}')[-1]) for e in events],
                         [('TOP', r'A\h×7\h×2'), ('BTM', r'A\h×7')])


if __name__ == '__main__':
    cli = Path(sys.argv.pop(1)).resolve(strict=True)
    main()
