from pathlib import Path
import subprocess
import sys


def test_launcher_blocks_imagemath_but_keeps_screenshot_encoding():
    # Exercise the actual entry point without starting a desktop or capturing a screen.
    probe = """
import importlib, io, runpy, sys
sys.argv = ['main.py', '--help']
try:
    runpy.run_path('main.py', run_name='__main__')
except SystemExit as exc:
    assert exc.code == 0
else:
    raise AssertionError('Expected argparse to exit')
for name in ('PIL.ImageMath', 'PIL._imagingmath'):
    try:
        importlib.import_module(name)
    except ModuleNotFoundError as exc:
        assert exc.name == name and name in sys.modules and sys.modules[name] is None
    else:
        raise AssertionError(name)
from PIL import Image
buffer = io.BytesIO()
Image.new('RGB', (2, 2)).save(buffer, format='PNG')
assert buffer.getvalue().startswith(b'\\x89PNG')
"""
    subprocess.run([sys.executable, "-c", probe], cwd=Path(__file__).resolve().parents[1],
                   check=True, timeout=60)
