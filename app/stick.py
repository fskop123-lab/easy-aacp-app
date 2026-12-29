#!/usr/bin/env python3
"""Easy AACP without a window: make the USB stick from a command line. For AI agents and people who like a terminal.

    python3 stick.py list               the USB sticks that are plugged in, each with an ID. Changes nothing
    python3 stick.py make ID            puts the newest CarPlay / Android Auto for the NBT on that stick, checks and ejects it
    python3 stick.py make ID --erase    formats it as FAT32 first: EVERYTHING ON THE STICK IS DELETED
    python3 stick.py make ID --remove   a stick that removes CarPlay from the car instead

Windows and macOS, Python 3.9 or newer, nothing to install. The answer is one JSON object, "ok" says whether it worked (exit
code 0, else 1; 2: wrong words). What it is doing goes to stderr. Agents: read docs/AI-AGENTS.md first. The owner has to say which
stick, and has to say yes before --erase.
"""
import argparse
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import easy_aacp as easy  # noqa: E402

FATS = ('FAT32', 'FAT')


def say(text):
    print(easy.private(str(text)), file=sys.stderr, flush=True)


def number(stick):
    """The ID: of this stick, at this place, with this format. Formatted or swapped for another one, it is another ID."""
    return hashlib.sha256(repr((stick[0], stick[1], stick[2], stick[4], stick[5])).encode('utf-8')).hexdigest()[:8]


def about(stick):
    root, name, kind, free, size = stick[:5]
    old = easy.in_the_way(stick) if kind in FATS else None
    ready, fits = kind in FATS and not old, 0 < size <= easy.FORMAT_LIMIT
    told = {'id': number(stick), 'name': name, 'place': easy.short(root), 'format': kind, 'size': easy.amount(size), 'free': easy.amount(free),
            'ready': ready, 'needs_erase': not ready and fits}
    if not ready:
        told['note'] = (old[1] + ' ' if old else '') + (
            'It has to be formatted first: "make %s --erase". That deletes everything on it, so ask the owner.' % told['id'] if fits else
            'Take an empty one.' if old else 'Too large. Take a stick of 32 GB or less.')
    if os.path.isdir(root):
        try:                    # what the owner would lose
            files = sorted(n for n in os.listdir(root) if not n.startswith('.') and n != 'System Volume Information')
            told['files'], told['first_files'] = len(files), files[:10]
        except OSError as exc:
            told['note'] = easy.ALLOW if easy.MAC and exc.errno == 1 else 'It could not be read (%s).' % (exc.strerror or exc)
    return told


def there(wait=0):
    """The sticks. wait: seconds to give a stick that was just plugged in."""
    end = time.monotonic() + wait
    found = easy.sticks()
    while not found and time.monotonic() < end:
        time.sleep(1)
        found = easy.sticks()
    return found


def the_one(wanted):
    found = [s for s in there(12) if number(s) == wanted]
    if len(found) != 1:
        raise easy.InstallError('No stick with the ID %s is plugged in. Nothing was changed. Run "list" again: the ID is another one after a '
                                'stick was swapped, renamed or formatted.' % wanted)
    return found[0]


def do_list(_):
    page = easy.UsbStick
    if easy.MAC and not easy.mac_stick.answers():
        raise easy.InstallError('The Mac did not answer which disks there are. Is this running in a sandbox? Then run it outside of it.')
    found = [about(s) for s in there(12)]
    return {'sticks': found, 'not_used': list(easy.mac_stick.refused), 'tell_the_owner_before': ['%s %s' % line for line in page.WHAT['nbt'][0]]}


def do_make(told):
    stick, page, kind = the_one(told.id), easy.UsbStick, 'nbt-off' if told.remove else 'nbt'
    root = stick[0]
    if told.erase:
        root = easy.format_stick(stick, say)
    elif stick[2] not in FATS:
        raise easy.InstallError(about(stick)['note'] + ' Nothing was changed.')
    try:
        version = easy.make_stick(kind, root, say)
    except easy.InstallError as exc:
        raise easy.InstallError('%s%s' % (exc, ' (The stick is formatted, and has nothing for the car on it.)' if told.erase else ''))
    out = easy.eject(root)
    steps = lambda first: ['%s: %s' % line for line in page.IN_CAR + [page.RESTART[first]] + page.WHAT[kind][1]]
    car = {'removes CarPlay': steps(False)} if told.remove else {'first install': steps(True), 'CarPlay from this project is in the car already': steps(False)}
    return {'version': version, 'erased': told.erase, 'ejected': out,
            'next': 'Pull the stick out.' if out else easy.NOT_OUT, 'in_the_car': car}


def main(words=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parts = parser.add_subparsers(dest='what', required=True)
    parts.add_parser('list', help='the USB sticks that are plugged in').set_defaults(do=do_list)
    make = parts.add_parser('make', help='make the stick')
    make.add_argument('id', help='from "list"')
    make.add_argument('--erase', action='store_true', help='format it first. DELETES EVERYTHING on it. Only after the owner said yes')
    make.add_argument('--remove', action='store_true', help='a stick that removes CarPlay from the car')
    make.set_defaults(do=do_make)
    told = parser.parse_args(words)
    try:
        if sys.version_info < (3, 9):
            raise easy.InstallError('This needs Python 3.9 or newer.')
        if sys.platform not in ('win32', 'darwin'):
            raise easy.InstallError('This finds USB sticks on Windows and macOS only.')
        answer = dict({'ok': True}, **told.do(told))
    except (easy.InstallError, OSError) as exc:
        answer = {'ok': False, 'error': easy.private(str(exc))}
    print(json.dumps(answer, indent=2))
    return 0 if answer['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
