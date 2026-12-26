"""用法：python scripts/test_sc.py <DanmakuFactory 可执行文件> <新输出目录>"""
import re
import subprocess
import sys
from pathlib import Path


def check(exe, folder, text, expected):
    folder.mkdir()
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n<i>\n'
           '  <BililiveRecorder version="2.20.0" />\n'
           '  <sc ts="1.000" user="TestSC" uid="1" price="30" time="60">'
           + text + '</sc>\n</i>\n')
    (folder / 'in.xml').write_bytes(xml.encode('utf-8-sig'))
    subprocess.run([exe, '-o', 'out.ass', '-i', 'in.xml', '--showmsgbox', 'true'],
                   cwd=folder, check=True, timeout=15, stdout=subprocess.DEVNULL)
    lines = (folder / 'out.ass').read_text(encoding='utf-8-sig').splitlines()
    events = [line for line in lines if line.startswith('Dialogue: ')]
    # 入场、停留、离场各有两个背景、用户名、金额、正文。
    if len(events) != 15 or lines[lines.index(events[0]):] != events:
        raise AssertionError('有内容脱离 Dialogue 或事件数不对')
    for i in (4, 9, 14):
        body = events[i].rsplit('}', 1)[-1]
        if body != expected:
            raise AssertionError(f'正文不符，收到 {body!r}')
    # 默认字号 38，单行底框高 47，下沿在 y=1074。
    height = 47 + 38 * len(re.findall(r'\\[Nn]', expected))
    if f'\\pos(20,{1074 - height})' not in events[6] or f' l 19 {height} b ' not in events[6]:
        raise AssertionError('正文底框的位置或高度不符')


def main():
    exe = Path(sys.argv[1]).resolve(strict=True)
    root = Path(sys.argv[2])
    root.mkdir(parents=True)
    wide = '甲乙丙丁戊己庚辛壬癸甲乙丙丁戊'
    cases = {
        'single': ('A1B2', 'A1B2'),
        'lf': ('A1\nB2', r'A1\NB2'),
        'crlf': ('春天\r\n秋天', r'春天\N秋天'),
        'blank': ('甲\r\n\n乙', r'甲\N\N乙'),
        'cr_crlf': ('A1\r\r\nB2', r'A1\N\NB2'),
        'crlf_crlf': ('A1\r\n\r\nB2', r'A1\N\NB2'),
        # 原始 1024 字节，CRLF 归一后 1023 字节，末字应完整保留。
        'limit_crlf': (wide + '甲' * 320 + '\r\nAB春夏秋冬尾',
                       wide + (r'\N' + '甲' * 16) * 20 + r'\NAB春夏秋冬尾'),
        'wrap': (wide + '己', wide + r'\N己'),
        'mixed': (wide + '己\n' + wide + '庚', wide + r'\N己\N' + wide + r'\N庚'),
        'cr': ('A1\rB2', r'A1\NB2'),
        'entity': ('A1&#10;B2', 'A1&#10;B2'),
        'ass': (r'A1\NB2', r'A1\NB2'),
        'soft': (r'A1\nB2', r'A1\nB2'),
    }
    failed = []
    for name, (text, expected) in cases.items():
        try:
            check(exe, root / name, text, expected)
        except (AssertionError, UnicodeDecodeError) as error:
            print(name, error)
            failed.append(name)
    print(f'{len(cases) - len(failed)}/{len(cases)}')
    return int(bool(failed))


if __name__ == '__main__':
    sys.exit(main())
