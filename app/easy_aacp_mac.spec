# PyInstaller's recipe for Easy-AACP.app, used by build_mac.sh. One app for Macs with an Apple chip and with an Intel one.
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

here = Path(SPECPATH)
version = re.search(r"^VERSION = '([^']+)'", (here / 'easy_aacp.py').read_text(encoding='utf-8'), re.M).group(1)
texts = [(str(here.parent / name), '.') for name in ('LICENSE', 'NOTICE.md', 'NOTICE-nbt-aacp.md')]      # they belong to the app
python_license = next(p for p in (Path(sys.base_prefix) / 'lib' / ('python%d.%d' % sys.version_info[:2]) / 'LICENSE.txt',
                                  Path(sys.base_prefix) / 'LICENSE.txt') if p.is_file())
for name in ('paramiko', 'bcrypt', 'pynacl', 'cffi', 'cryptography'):
    texts += copy_metadata(name)

a = Analysis([str(here / 'easy_aacp.py')], pathex=[str(here)], datas=texts + [(str(python_license), 'python-license')], excludes=['PIL'])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name='Easy-AACP', console=False, target_arch='universal2')
app = BUNDLE(COLLECT(exe, a.binaries, a.datas, name='Easy-AACP'), name='Easy-AACP.app', icon=str(here / 'easy.ico'),
             bundle_identifier='io.github.fskop123-lab.easy-aacp', version=version, info_plist={
                 'LSMinimumSystemVersion': '11.0',
                 'NSRemovableVolumesUsageDescription': 'Easy AACP writes the CarPlay files to your USB stick.',
                 'NSLocalNetworkUsageDescription': 'Only for the ENET cable: Easy AACP talks to your car through it.'})
