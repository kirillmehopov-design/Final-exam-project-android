"""Run on a disposable Android emulator with the local demo database."""
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

PACKAGE = 'com.example.lab10_from_lab9'
OUT = Path('screenshots')
OUT.mkdir(exist_ok=True)


def adb(*args):
    return subprocess.check_output(['adb', *map(str, args)], timeout=60)


def screen(name):
    time.sleep(2)
    (OUT / f'{name}.png').write_bytes(adb('exec-out', 'screencap', '-p'))
    print('Captured', name, flush=True)


def find(label):
    for _ in range(8):
        time.sleep(1)
        adb('shell', 'uiautomator', 'dump', '/sdcard/ui.xml')
        xml = ET.fromstring(adb('exec-out', 'cat', '/sdcard/ui.xml'))
        fields = [n for n in xml.iter('node') if n.get('class') == 'android.widget.EditText']
        if label == 'password' and fields:
            return fields[-1]
        for n in xml.iter('node'):
            if label in n.get('content-desc', '') or label in n.get('text', ''):
                return n
    raise AssertionError('Missing on screen: ' + label)


def tap(label):
    left, top, right, bottom = map(int, re.findall(r'\d+', find(label).get('bounds')))
    adb('shell', 'input', 'tap', (left + right) // 2, (top + bottom) // 2)


def start():
    adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity')


server = subprocess.Popen(['python', '-m', 'uvicorn', 'app:app', '--app-dir', 'backend'])
try:
    adb('shell', 'wm', 'size', '640x1280')
    adb('shell', 'wm', 'density', 320)
    adb('reverse', 'tcp:8000', 'tcp:8000')
    adb('install', '-r', 'build/app/outputs/flutter-apk/app-debug.apk')
    adb('logcat', '-c')
    start()
    find('password')
    screen('login')
    tap('password')
    adb('shell', 'input', 'text', "'DemoPass123!'")
    adb('shell', 'input', 'keyevent', 'KEYCODE_ENTER')
    find('Shopping bag')
    screen('catalog')
    adb('shell', 'am', 'start', '-W', '-a', 'android.intent.action.VIEW',
        '-d', 'narxoz://store/product/2', PACKAGE)
    find('Nike Air Max')
    screen('product')
    adb('shell', 'input', 'swipe', 440, 1040, 440, 230, 500)
    tap('Add to bag')
    find('Shopping bag.')
    screen('bag')
    tap('Account & notifications')
    tap('Dark appearance')
    screen('profile')
    adb('shell', 'am', 'force-stop', PACKAGE)
    start()
    tap('Shopping bag')
    find('Nike Air Max')
    screen('restored')
    logs = adb('logcat', '-d', 'flutter:I', '*:S').decode(errors='replace')
    errors = [l for l in logs.splitlines() if 'overflowed by' in l or 'EXCEPTION CAUGHT' in l]
    assert not errors, errors[:8]
except Exception:
    screen('failure')
    raise
finally:
    server.terminate()
