#!/usr/bin/env python3
"""Is there a release of valinet's that this app cannot use yet? For the owner of the app, not part of it.

    python app/check_upstream.py            the answer, in words
    python app/check_upstream.py --github   also the files a GitHub workflow reads (upstream-watch.yml)

The app looks for releases by itself each time somebody clicks "Get version", so a new release that comes with an
nbt_aa_installer.py it knows needs nothing at all. Work is only needed when that file changed: docs/UPDATING.md.
The cable part and the USB stick part are looked at on their own: look() and look_usb(). A title stays the same until
somebody did something about it, so that a check every day opens one issue and not one for each release.
Only reads valinet's public release page.
"""
import hashlib
import io
import json
import os
import sys
import tempfile
import urllib.request
import zipfile

import easy_aacp as easy
import usb_stick

TODO_USB = ('Until then the app makes sticks with the version above, so nobody gets stuck. What to do: docs/UPDATING.md, "The USB '
            'stick part"')
TODO = 'Until then the app keeps offering the release above, so nobody gets stuck. What to do: docs/UPDATING.md'


def ask(url, *more):
    """As easy.fetch, but known to GitHub where it runs there: machines without a name are often turned away."""
    token = os.environ.get('GITHUB_TOKEN')
    if not token or not url.startswith('https://api.github.com/'):      # only there, never to a download page
        return easy.fetch(url, *more)
    question = urllib.request.Request(url, headers={'User-Agent': 'easy-aacp', 'Authorization': 'Bearer ' + token})
    with urllib.request.urlopen(question, timeout=30) as answer:
        return answer.read()


def look(fetch=ask):
    """(title or None when nothing is to be done, the report as Markdown)"""
    releases = [r for r in easy.ask_github(easy.RELEASES, fetch) if isinstance(r, dict) and not r.get('draft')
                and easy.version_key(str(r.get('tag_name', '')))]
    # his test versions come several a day, and nobody gets them by himself: only the normal ones count
    newest = max([r for r in releases if not r.get('prerelease')] or releases, key=lambda r: easy.version_key(r['tag_name']))
    tag, usable, stop = newest['tag_name'], easy.list_releases(fetch), '.'.join(map(str, easy.NEWEST))
    lines = ['Newest normal release of valinet: **%s**%s, %s' % (tag, ' (only a test version, there is no normal one)' if newest.get('prerelease') else '',
                                                          str(newest.get('published_at', ''))[:10]),
             'The app installs: **%s**' % (easy.recommended(usable)['tag_name'] if usable else 'none')]
    package = next((a for a in newest.get('assets', []) if str(a.get('name', '')).endswith('-python.zip')), None)
    if not package:
        return 'valinet %s has no -python.zip' % tag, '\n\n'.join(lines + ['The app cannot use a release without it.'])
    data = fetch(easy.DOWNLOADS + tag + '/' + package['name'])
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [n for n in archive.namelist() if 'payload/' not in n and n.endswith('nbt_aa_installer.py')]
            known = bool(names) and hashlib.sha256(archive.read(names[0]).replace(b'\r\n', b'\n')).hexdigest() in easy.INSTALLERS
            manifest = json.loads(archive.read([n for n in archive.namelist() if n.endswith('payload/manifest.json')][0]))
        outside = [f['target'] for f in manifest['files']
                   if not f['target'].startswith(('{slot}/', easy.RT_DIR + '/', easy.engine.PLUGIN_DIR + '/'))]
    except (zipfile.BadZipFile, ValueError, LookupError, TypeError, AttributeError) as exc:
        return 'The cable part stops at %s: valinet\'s releases are packed in a new way' % stop, '\n\n'.join(lines + [
            'This check cannot read it (%s: %s), so the app cannot either.' % (type(exc).__name__, exc), TODO])
    lines += ['Its nbt_aa_installer.py: %s' % ('known to the app' if known else '**new**, not in `INSTALLERS`'),
              'Files for places the app does not know: %s' % (', '.join('`%s`' % t for t in outside) or 'none')]
    if known and not outside and easy.fits(tag):
        return None, '\n\n'.join(lines + ['Nothing to do.'])
    if known and not outside:
        return 'The cable part stops at %s, but could go on' % stop, '\n\n'.join(lines + [
            'The installer did not change: raising `NEWEST` in `app/easy_aacp.py` is enough.', TODO])
    return 'The cable part stops at %s: valinet has a newer installer' % stop, '\n\n'.join(lines + [TODO])


def look_usb(fetch=ask):
    """The same for the USB stick part. It goes the way the app itself goes (easy.get_stick_release)."""
    said = []
    newest = next(iter(easy.stick_releases(fetch)), None)
    if not newest:
        return 'The USB stick part finds no release of valinet', 'The app falls back to %s.\n\n%s' % (usb_stick.NBT_TAG, TODO_USB)
    with tempfile.TemporaryDirectory() as cache:
        used = easy.get_stick_release(said.append, fetch, cache).name
    lines = ['Newest normal release of valinet: **%s**' % newest['tag_name'], 'The app makes USB sticks with: **%s**' % used]
    if used == newest['tag_name']:
        return None, '\n\n'.join(lines + ['Nothing to do.'])
    return 'The USB stick part stays at %s' % used, '\n\n'.join(lines + ['What the app said:'] + ['- ' + s for s in said] + [TODO_USB])


def main():
    found = [('cable', 'Cable', look()), ('usb', 'USB stick', look_usb())]
    for name, heading, (title, report) in found:
        print('--- %s\n%s\n' % (heading, report.replace('**', '')))
        if '--github' in sys.argv:
            with open(name + '.md', 'w', encoding='utf-8') as file:
                file.write(report + '\n')
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as file:
                file.write('%s=%s\n' % (name, title or ''))
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as file:
                file.write('## %s: %s\n\n%s\n\n' % (heading, title or 'nothing to do', report))


if __name__ == '__main__':
    main()
