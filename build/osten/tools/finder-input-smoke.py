#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise Finder through QEMU input and capture its native test results."""
import csv
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

def normalized(text):
    return ''.join(character for character in text.lower()
        if character.isalnum())


def resedit_chooser(content):
    text = normalized(content)
    return ('resourceeditoropen' in text and 'name' in text
        and ('size' in text or 'modified' in text))


def resedit_browser(content):
    text = normalized(content)
    return ('resourceeditoropen' not in text and (
        'reseditresourcetypes' in text or 'nofileopened' in text
        or ('ostenreseditresourcet' in text
            and 'doubleclickaresourcetypetobrowseitscontents' in text)))


def finder_text_entries(content):
    text = normalized(content)
    return ('textresources' in text
        and 'doubleclickaresourcetoopenitseditor' in text)


def test_resedit_recognition():
    # OCR captured after actual launch in preview run 47685512325.
    chooser = ("OSTen +] Applications a Name 2 | Date Modified "
        "= Resource Editor: Open = =H OSTen Ht Resavece Editor "
        "12/06/2026 o Name Sie Modified _packages Applications data")
    browser = "OSTen ResEdit — Resource Types\nNo file opened"
    assert resedit_chooser(chooser) and not resedit_browser(chooser)
    assert resedit_browser(browser) and not resedit_chooser(browser)
    assert not resedit_chooser("Applications Name Date Modified Resource Editor")
    assert not resedit_chooser("Resource Editor: Open")
    assert not resedit_browser(chooser + " " + browser)
    # Exact failed run 53106591145: whole-screen OCR omitted Name while
    # the real chooser title, Modified, Size and Kind were visible.
    incomplete = ("File US Ti Fr M |» OSTen Applications a © = = NM o = "
        "Resource Editor: Open = a= Modified | Size | Kind OSTen Ht B "
        "Favorites Rc = = 7H anne Ze hod ified = p a ck Januar at AM")
    assert not resedit_chooser(incomplete)
    assert not resedit_browser(incomplete)
    assert not resedit_browser("Finder Open Cancel")
    truncated = ("JS =a i Of OSTen ResEdit — Resource T... © OSTen Ht "
        "Double-click a resource type to browse its contents Es — Ti")
    assert resedit_browser(truncated)
    assert not resedit_browser(chooser + " " + truncated)
    assert not resedit_browser("OSTen ResEdit — Resource T")
    assert finder_text_entries("TEXT — Resources\nDouble-click a resource to open its editor")
    assert not finder_text_entries("Finder — Resource Types")
    print("ResEdit screen-recognition fixtures passed")


if sys.argv[1:] == ['--test-resedit-recognition']:
    test_resedit_recognition()
    raise SystemExit(0)


from PIL import Image

qmp_events = []

def command(name, arguments=None):
    request = {'execute': name}
    if arguments is not None:
        request['arguments'] = arguments
    stream.write(json.dumps(request).encode() + b'\n')
    while True:
        response = json.loads(stream.readline())
        if 'event' in response:
            qmp_events.append(response)
            continue
        if 'error' in response:
            raise RuntimeError(response['error'])
        if 'return' in response:
            return response['return']




def move_pointer(x, y):
    command('input-send-event', {'events': [
        {'type': 'abs', 'data': {'axis': 'x', 'value': round(x * 32767 / (width - 1))}},
        {'type': 'abs', 'data': {'axis': 'y', 'value': round(y * 32767 / (height - 1))}},
    ]})


def click(x, y, button='left'):
    move_pointer(x, y)
    time.sleep(0.3)
    command('input-send-event', {'events': [
        {'type': 'btn', 'data': {'down': True, 'button': button}},
    ]})
    time.sleep(0.2)
    command('input-send-event', {'events': [
        {'type': 'btn', 'data': {'down': False, 'button': button}},
    ]})
    time.sleep(1)


def double_click(x, y):
    move_pointer(x, y)
    time.sleep(0.3)
    for _ in range(2):
        command('input-send-event', {'events': [
            {'type': 'btn', 'data': {'down': True, 'button': 'left'}},
        ]})
        time.sleep(0.1)
        command('input-send-event', {'events': [
            {'type': 'btn', 'data': {'down': False, 'button': 'left'}},
        ]})
        time.sleep(0.15)
    time.sleep(2)


def key(name):
    command('human-monitor-command', {'command-line': f'sendkey {name}'})
    time.sleep(2)


def screenshot(name):
    command('screendump', {'filename': str(output / f'{name}.ppm')})


def recognize(image_path, layout='11', tsv=False, box=None,
        resample=Image.Resampling.NEAREST):
    with Image.open(image_path) as source:
        image = source.convert('RGB')
        if box is not None:
            image = image.crop(box)
        scaled = image.resize((image.width * 3, image.height * 3),
            resample)
    data = io.BytesIO()
    scaled.save(data, format='PNG')
    args = ['tesseract', 'stdin', 'stdout', '--psm', layout]
    if tsv:
        args.append('tsv')
    result = subprocess.run(args, input=data.getvalue(),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=20)
    return result.stdout.decode()


def locate_text(image_path, target, min_top=60, exact=False, max_top=None,
        box=None, layout='11'):
    rows = csv.DictReader(io.StringIO(recognize(
        image_path, layout=layout, tsv=True, box=box)),
        delimiter='\t')
    words = [row for row in rows if row['text'].strip()]
    target = normalized(target)
    lines = {}
    for word in words:
        group = tuple(word[key] for key in
            ('page_num', 'block_num', 'par_num', 'line_num'))
        lines.setdefault(group, []).append(word)
    matches = []
    for line in lines.values():
        for start, first in enumerate(line):
            top = int(first['top']) / 3 + (box[1] if box else 0)
            if top < min_top or (max_top is not None and top >= max_top):
                continue
            text = ''
            for word in line[start:]:
                text += normalized(word['text'])
                if text == target or (not exact and target in text):
                    confidence = float(first['conf'])
                    # Click the first on-screen word, not whitespace between.
                    x = (int(first['left']) + int(first['width']) / 2) / 3
                    x += box[0] if box else 0
                    y = top + int(first['height']) / 6
                    matches.append((top, confidence, x, y))
                    break
                if exact and not target.startswith(text):
                    break
                if not exact:
                    break
    if not matches:
        raise RuntimeError(f'Could not find "{target}" in {image_path.name}')
    # A file or folder label is lower in the window than menu and title text.
    _, _, x, y = max(matches, key=lambda item: (item[0], item[1]))
    return round(x), round(y)


def resedit_stage(stage):
    # The workflow surfaces this file even if screenshot download is unavailable.
    (output / 'resedit-stage.txt').write_text(stage + '\n')
    print(f'ResEdit smoke: {stage}', flush=True)


def wait_for_screen(name, predicate, attempts=6):
    image = output / f'{name}.ppm'
    for _ in range(attempts):
        screenshot(name)
        recognized = recognize(image)
        (output / f'{name}.txt').write_text(recognized)
        if predicate(recognized):
            return image
        time.sleep(2)
    excerpt = ' '.join(recognized.split())[:230]
    raise RuntimeError(f'Unexpected {name} screen; OCR: {excerpt or "(empty)"}')


def chooser_geometry(image, directory=None):
    title_x, title_y = locate_text(image, 'Resource Editor: Open', exact=True)
    # The initial centered panel's title OCR can include its handle, shifting
    # the apparent first word 33 pixels left. Find the headings themselves
    # instead of deriving their narrow crops from that unstable word center.
    # Require exact separate column labels on the same baseline, with the
    # observed native spacing. This also excludes the underlying Finder list.
    header = (max(0, title_x - 15), max(0, title_y + 65),
        min(width, title_x + 340), min(height, title_y + 88))
    name_x, name_y = locate_text(image, 'Name', exact=True, box=header, layout='7')
    modified_x, modified_y = locate_text(image, 'Modified', exact=True,
        box=header, layout='7')
    if not (0 <= name_x - title_x <= 55
            and 253 <= modified_x - name_x <= 269
            and abs(name_y - modified_y) <= 3):
        raise RuntimeError('Native file panel headings do not match column geometry')

    # Canonical navigation anchor from the stable column label, not OCR of
    # the decoration. Retain the proven row/breadcrumb offsets.
    x, y = name_x - 12, modified_y - 80
    def area(left, top, right, bottom):
        return (max(0, x + left), max(0, y + top),
            min(width, x + right), min(height, y + bottom))

    if directory is not None:
        breadcrumb = recognize(image, layout='7', box=area(-9, 38, 83, 64))
        if normalized(breadcrumb) != normalized(directory):
            raise RuntimeError(f'Expected chooser directory {directory!r}, got {breadcrumb.strip()!r}')
    return x, y, area(-10, 86, 152, 218)


def verify_launch_chooser(image):
    # The same scoped geometry used throughout navigation is required at
    # initial launch. Whole-frame OCR can drop the Name heading depending
    # on the date columns; never relax the actual foreground header checks.
    chooser_geometry(image)
    return image


def locate_chooser_row(image, rows, target, required):
    target_xy = locate_text(image, target, exact=True, box=rows, layout='11')
    for label in required:
        _, witness_y = locate_text(image, label, exact=True, box=rows, layout='11')
        if abs(target_xy[1] - witness_y) < 8:
            raise RuntimeError(f'Chooser target {target!r} shares its row with {label!r}')
    return target_xy


def locate_chooser_target(image, target, required):
    _, _, rows = chooser_geometry(image)
    return locate_chooser_row(image, rows, target, required)


def chooser_viewport(image, rows):
    with Image.open(image) as screen:
        return screen.crop(rows).tobytes()


def wheel_down_at(x, y):
    move_pointer(x, y)
    time.sleep(0.3)
    for down in (True, False):
        command('input-send-event', {'events': [
            {'type': 'btn', 'data': {'down': down, 'button': 'wheel-down'}},
        ]})
        time.sleep(0.12)
    move_pointer(width - 64, height // 2)
    time.sleep(0.6)


def find_in_system_chooser(target="Finder"):
    move_pointer(width - 64, height // 2)
    time.sleep(0.5)
    name = 'resedit-system-folder'
    screenshot(name)
    image = output / f'{name}.ppm'
    x, y, rows = chooser_geometry(image, 'System Folder')
    try:
        return locate_chooser_row(image, rows, target, ())
    except RuntimeError:
        # Find the known visible sibling on the initial frame only.
        locate_chooser_row(image, rows, 'Resources', ())

    before = chooser_viewport(image, rows)
    changed = False
    for step in range(1, 5):
        resedit_stage(f'scroll System Folder chooser ({step}/4)')
        wheel_down_at(x + 85, y + 131)
        name = f'resedit-system-folder-scroll-{step}'
        screenshot(name)
        image = output / f'{name}.ppm'
        resedit_stage(f'validate System Folder chooser after scroll {step}')
        x, y, rows = chooser_geometry(image, 'System Folder')
        if chooser_viewport(image, rows) == before:
            continue
        changed = True
        try:
            return locate_chooser_row(image, rows, target, ())
        except RuntimeError:
            pass
    (output / 'resedit-system-folder-scroll.txt').write_text(recognize(image))
    if not changed:
        raise RuntimeError('System Folder chooser viewport did not move after four scroll events')
    raise RuntimeError(f'Exact {target} row was not found after scrolling System Folder')


def finder_catalog_geometry(image, target="Finder"):
    # At the preview's stock geometry, whole-frame OCR can merge the active
    # title with the open Finder window behind it. Validate three independent
    # regions in the native ResEdit window before acting on its list.
    # System's stock tab extends beyond Finder's right edge. Keep
    # each window's exact crop rather than loosening the title match.
    if target == 'System':
        title_box = (113, 55, 274, 71)
        caption_box = (320, 94, 395, 119)
    else:
        title_box = (110, 54, 267, 71)
        caption_box = (318, 94, 376, 119)
    x, y = locate_text(image, f'{target} Resource Types', min_top=0,
        exact=True, box=title_box, layout='7')
    caption = normalized(recognize(image, box=caption_box, layout='7'))
    hint = normalized(recognize(image, box=(101, 123, 411, 147), layout='7'))
    if caption != normalized(target) or hint != 'doubleclickaresourcetypetobrowseitscontents':
        raise RuntimeError(f'Unexpected installed {target} catalog caption or hint: {caption}, {hint}')
    # The exact title's OCR center depends on its first word. System's
    # observed label column is fixed separately from the title witness.
    if target == 'System':
        return x, y, (165, 150, 245, 570)
    # Use the label column, not the duplicate emblem at its left. Include
    # the entire scrolling client area and exclude the scrollbar/footer.
    return x, y, (max(0, x + 22), y + 87,
        min(width, x + 96), min(height, y + 499))


def wait_for_finder_catalog():
    name = 'resedit-finder-types'
    image = output / f'{name}.ppm'
    move_pointer(width - 64, height // 2)
    time.sleep(0.5)
    for _ in range(6):
        screenshot(name)
        try:
            finder_catalog_geometry(image)
        except RuntimeError as error:
            failure = str(error)
            time.sleep(2)
        else:
            return image
    (output / f'{name}.txt').write_text(recognize(image))
    raise RuntimeError(f'Could not verify installed Finder resource types: {failure}')


def find_finder_text_type(image, target="Finder", kind="TEXT"):
    # Finder has more type groups than the default viewport fits. Scroll
    # the native list rather than assuming TEXT is initially on-screen.
    for step in range(7):
        resedit_stage(f'validate installed {target} Resource Types (scroll {step})')
        x, y, column = finder_catalog_geometry(image, target)
        try:
            return locate_text(image, kind, exact=True, box=column, layout='11')
        except RuntimeError:
            if step == 6:
                break
        resedit_stage(f'scroll installed {target} Resource Types ({step + 1}/6)')
        wheel_down_at(x + 120, y + 190)
        name = f'resedit-finder-types-scroll-{step + 1}'
        screenshot(name)
        image = output / f'{name}.ppm'
    raise RuntimeError(f'{target} {kind} resource type did not become visible')


def finder_rename_entry(image):
    # Exact installed TEXT list and row identity from the green guest
    # evidence. Do not accept the generic list behind another window.
    locate_text(image, 'TEXT Resources', min_top=0, exact=True,
        box=(150, 86, 258, 104), layout='7')
    hint = normalized(recognize(image, box=(132, 114, 430, 140), layout='7'))
    if hint != 'doubleclickaresourcetoopenitseditor':
        raise RuntimeError('Unexpected Finder TEXT entries hint')
    x, y = locate_text(image, 'label.context.rename', exact=True,
        box=(206, 225, 395, 246), layout='7')
    identity = normalized(recognize(image, box=(206, 247, 405, 268), layout='7'))
    if identity != 'textresourceid214012b4':
        raise RuntimeError(f'Unexpected Finder Rename resource ID: {identity}')
    return x, y


def finder_rename_editor(image, expected_value, application="Finder",
        resource_key="label.context.rename", value_resample=Image.Resampling.NEAREST,
        exact_value=False, key_resample=Image.Resampling.NEAREST):
    # Stock inspector geometry (editor.window = 70,65,1025,700).
    # Assert the actual target, key and value before typing or saving.
    # After Owner unlock, Finder can overlap a still-visible inspector.
    # ResEdit publishes only File, so require its foreground native menu.
    menus = normalized(recognize(image, box=(78, 0, 268, 25), layout='7'))
    if menus != 'file':
        raise RuntimeError(f'ResEdit is not the active native application: {menus}')
    title = locate_text(image, 'OSTen Resource Editor', min_top=0,
        exact=True, box=(90, 42, 320, 65), layout='7')
    target = normalized(recognize(image, box=(192, 74, 687, 109), layout='7'))
    key_text = normalized(recognize(image, box=(487, 148, 1009, 167), layout='7',
        resample=key_resample))
    raw_value = recognize(image, box=(487, 184, 1009, 202), layout='7',
        resample=value_resample)
    value = raw_value.strip() if exact_value else normalized(raw_value)
    expected = expected_value if exact_value else normalized(expected_value)
    if (target != normalized(application) or key_text != normalized(resource_key)
            or value != expected):
        raise RuntimeError(f'Unexpected {application} {resource_key} inspector: {target}, {key_text}, {value}')
    save = locate_text(image, 'Save', exact=True,
        box=(939, 81, 987, 102), layout='7')
    return title, save


def system_about_entry(image):
    # ResEdit must own the native global menu and the foreground INFO
    # list must display both the entry name and its exact stable ID.
    menus = normalized(recognize(image, box=(78, 0, 268, 25), layout='7'))
    if menus != 'file':
        raise RuntimeError(f'ResEdit is not the active native application: {menus}')
    locate_text(image, 'INFO Resources', min_top=0, exact=True,
        box=(150, 86, 270, 104), layout='7')
    hint = normalized(recognize(image, box=(132, 114, 430, 140), layout='7'))
    if hint != 'doubleclickaresourcetoopenitseditor':
        raise RuntimeError('Expected the native INFO resource list')
    # Both crops are from the recorded first row. Sparse OCR over the
    # entire scrolling list loses this short dotted key. Pair single-line
    # key and ID witnesses so a different row cannot pass.
    x, y = locate_text(image, 'about.title', min_top=157, max_top=181,
        exact=True, box=(206, 157, 354, 181), layout='7')
    detail = normalized(recognize(image, box=(206, 181, 410, 203),
        layout='7'))
    if detail != 'inforesourceidcbf9fad7':
        raise RuntimeError(f'Unexpected System About title resource ID: {detail}')
    return x, y


def system_about_editor(image, expected_value):
    # The native Save handler selects the entire text field. On the
    # archived actual guest frame, nearest-neighbor makes the inverted
    # 'systemprobe' glyphs ambiguous. Bicubic preserves the complete line;
    # keep exact whole-field equality and every other inspector witness.
    return finder_rename_editor(image, expected_value, 'System', 'about.title',
        value_resample=Image.Resampling.BICUBIC)


def system_about_status(image, value, expected_status):
    result = system_about_editor(image, value)
    status = normalized(recognize(image, box=(83, 654, 1013, 679), layout='7'))
    if status != normalized(expected_status):
        raise RuntimeError(f'Expected System inspector status {expected_status!r}: {status}')
    return result


SYSTEM_ABOUT_PROBE = 'systemprobe'


def open_system_about_inspector(expected, name):
    resedit_stage('verify installed System Resource Types')
    types = wait_for_recognized('resedit-system-types',
        lambda image: finder_catalog_geometry(image, 'System') and image)
    double_click(*find_finder_text_type(types, 'System', 'INFO'))
    move_pointer(width - 64, height // 2)
    resedit_stage('locate exact System About title INFO row and stable ID')
    xy = wait_for_recognized('resedit-system-info-entries', system_about_entry)
    double_click(*xy)
    move_pointer(width - 64, height // 2)
    resedit_stage('read default System About title in the native inspector')
    return wait_for_recognized(name,
        lambda image: system_about_editor(image, expected))


def verify_system_about_locked():
    open_system_about_inspector('About OSTen', 'resedit-system-about-title')
    # This boot uses the disposable snapshot, never the original raw image
    # or the Finder acceptance overlay. Attempt a denied write only after
    # the native inspector has proved the exact target, key and value.
    resedit_stage('type distinctive replacement into locked System inspector')
    click(600, 196)
    key('alt-a')
    for letter in 'systemprobe':
        key(letter)
    move_pointer(width - 64, height // 2)
    _, save = wait_for_recognized('resedit-system-about-typed',
        lambda image: system_about_editor(image, 'systemprobe'))
    resedit_stage('verify System About Save is denied while locked')
    click(*save)
    move_pointer(width - 64, height // 2)
    title, _ = wait_for_recognized('resedit-system-about-locked',
        lambda image: system_about_status(image, 'systemprobe',
            "Unlock the System Folder in Finder's Special menu first."))
    resedit_stage('close denied System inspector and reopen original INFO resource')
    click(76, title[1])
    move_pointer(width - 64, height // 2)
    xy = wait_for_recognized('resedit-system-about-unchanged-list', system_about_entry)
    double_click(*xy)
    move_pointer(width - 64, height // 2)
    wait_for_recognized('resedit-system-about-unchanged-editor',
        lambda image: system_about_editor(image, 'About OSTen'))
    resedit_stage('System About locked save denied; original value and stable INFO ID reopened')


def wait_for_recognized(name, validate, attempts=6):
    image = output / f'{name}.ppm'
    for _ in range(attempts):
        screenshot(name)
        try:
            return validate(image)
        except RuntimeError as error:
            failure = str(error)
            time.sleep(2)
    (output / f'{name}.txt').write_text(recognize(image))
    raise RuntimeError(f'{name}: {failure}')


# The fixture changes only this one installed user-facing label, never its key.
FINDER_RENAME_PROBE = 'renameprobe'


def type_finder_value(value, name):
    click(600, 196)
    key('alt-a')
    for letter in value:
        key(letter)
    move_pointer(width - 64, height // 2)
    return wait_for_recognized(name,
        lambda image: finder_rename_editor(image, value))


def verify_finder_status(image, value, expected):
    result = finder_rename_editor(image, value)
    status = normalized(recognize(image, box=(83, 654, 1013, 679), layout='7'))
    if status != normalized(expected):
        raise RuntimeError(f'Expected inspector status {expected!r}, saw: {status}')
    return result


def covered_finder_text_list(image):
    # After closing the inspector, the already-open System Folder can
    # cover the TEXT list's title and Rename row. Identify the exact
    # obstruction, then witness an exposed stable row and a blank part
    # of the list's noninteractive header before raising it.
    fields = (
        ('System Folder', (83, 42, 173, 56)),
        ('label.context.select_all', (206, 481, 450, 500)),
        ('TEXT resource [ID 025b1892]', (206, 500, 450, 518)),
        ('label.context.arrange_name', (206, 547, 450, 565)),
    )
    for label, box in fields:
        if normalized(recognize(image, box=box, layout='7')) != normalized(label):
            raise RuntimeError(f'Expected covered Finder TEXT witness: {label}')
    with Image.open(image) as source:
        blank = source.convert('RGB').crop((608, 115, 633, 135))
        if blank.getextrema() != ((238, 238), (238, 238), (236, 236)):
            raise RuntimeError('Finder TEXT header is not safely exposed')
    return 620, 124


def prepare_finder_reopen_list(image):
    try:
        finder_rename_entry(image)
    except RuntimeError:
        return covered_finder_text_list(image)
    return None


def reopen_finder_rename(title, expected, prefix, may_be_covered=False):
    # Verify the same installed key and resource ID again. This closes the
    # prior editor, so the value must be freshly loaded, not a dirty field.
    click(76, title[1])
    move_pointer(width - 64, height // 2)
    if may_be_covered:
        raise_at = wait_for_recognized(prefix + '-before-raise',
            prepare_finder_reopen_list)
        if raise_at is not None:
            click(*raise_at)
            move_pointer(width - 64, height // 2)
    xy = wait_for_recognized(prefix + '-list', finder_rename_entry)
    double_click(*xy)
    move_pointer(width - 64, height // 2)
    return wait_for_recognized(prefix + '-editor',
        lambda image: finder_rename_editor(image, expected))


def verify_locked_finder_rename(entries):
    # This is deliberately a denied write on the isolated preview.
    resedit_stage('locate exact Finder Rename TEXT entry and stable ID')
    double_click(*finder_rename_entry(entries))
    move_pointer(width - 64, height // 2)
    resedit_stage('verify installed Finder Rename inspector')
    wait_for_recognized('resedit-finder-rename-editor',
        lambda image: finder_rename_editor(image, 'Rename...'))
    resedit_stage('type distinctive replacement into the locked inspector')
    _, save = type_finder_value('lockedprobe', 'resedit-finder-rename-typed')
    resedit_stage('verify Save is denied while System Folder is locked')
    click(*save)
    move_pointer(width - 64, height // 2)
    title, _ = wait_for_recognized('resedit-finder-rename-locked',
        lambda image: verify_finder_status(image, 'lockedprobe',
            "Unlock the System Folder in Finder's Special menu first."))
    resedit_stage('close denied inspector and reopen original Finder Rename entry')
    reopen_finder_rename(title, 'Rename...', 'resedit-finder-rename-unchanged')
    resedit_stage('Finder Rename locked save denied; original value reopened')


def finder_special(image):
    # Only Finder exposes these four menus. Require them before choosing the
    # Owner control; clicking a background window must not count as unlock.
    menus = normalized(recognize(image, box=(78, 0, 268, 25), layout='7'))
    if menus != 'fileeditviewspecial':
        raise RuntimeError(f'Finder menus are not active: {menus}')
    return locate_text(image, 'Special', min_top=0, max_top=25, exact=True,
        box=(200, 0, 265, 25), layout='7')


def restart_screen(image):
    """Recognize the actual stock Welcome or usable OSTen desktop.

    A boot splash, arbitrary text such as "Welcome", and a Finder menu
    without the two desktop icons are not sufficient to permit input.
    """
    with Image.open(image) as source:
        if source.size != (1280, 800):
            return "unknown geometry"
    def crop(box, layout='7'):
        return normalized(recognize(image, layout=layout, box=box,
            resample=Image.Resampling.BICUBIC))
    if (normalized(recognize(image, box=(78, 0, 268, 25), layout='7'))
            == 'fileeditviewspecial'
            and normalized(recognize(image, box=(0, 40, 120, 145))) == 'home'
            and normalized(recognize(image, box=(1150, 40, 1280, 145))) == 'osten'):
        return 'desktop'
    if (crop((325, 165, 438, 183)) == 'welcome'
            and crop((325, 196, 500, 232)) == 'language'
            and crop((520, 302, 940, 352))
            == 'thankyoufortryingoutouroperatingsystemwehopeyoulllikeit'
            and crop((894, 572, 948, 594)) == 'tryitout'):
        return 'welcome'
    return 'not ready'


def await_restart_desktop(timeout=150):
    # A cold boot can remain on the firmware/OS splash long after the fixed
    # sleep in boot-smoke. Never send desktop input until it really exists.
    # Do not reset the machine, rewrite the overlay, or retry a failed edit.
    resedit_stage('wait for native Finder desktop after independent boot')
    image = output / 'resedit-restart-readiness.ppm'
    deadline = time.monotonic() + timeout
    began = time.monotonic()
    accepted_welcome = False
    observations = []
    try:
        while True:
            screenshot('resedit-restart-readiness')
            state = restart_screen(image)
            # QMP counters are read-only; preserve them for distinguishing
            # a busy boot device from a stationary splash without guessing.
            stats = command('query-blockstats')
            observations.append({'elapsed_seconds': round(time.monotonic() - began, 2),
                'screen': state, 'block_stats': stats})
            if state == 'desktop':
                (output / 'resedit-restart-desktop.ppm').write_bytes(image.read_bytes())
                return
            if state == 'welcome' and not accepted_welcome:
                (output / 'resedit-restart-welcome.ppm').write_bytes(image.read_bytes())
                # Use only the witnessed Try it out button, not Return or Install.
                click(920, 582)
                accepted_welcome = True
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                status = command('query-status')
                (output / 'resedit-restart-qmp-status.json').write_text(
                    json.dumps(status) + '\n')
                try:
                    # HMP inspection only: no pause, reset, input, or write.
                    # Preserve CPU thread locations without guessing the
                    # guest's actual blocker from a static splash frame.
                    cpus = command('query-cpus-fast')
                    (output / 'resedit-restart-cpus.json').write_text(
                        json.dumps(cpus, indent=2) + '\n')
                    info = command('human-monitor-command',
                        {'command-line': 'info registers'})
                    (output / 'resedit-restart-registers.txt').write_text(info)
                except (RuntimeError, OSError, ValueError) as diagnostic_error:
                    (output / 'resedit-restart-cpu-error.txt').write_text(
                        str(diagnostic_error) + '\n')
                raise RuntimeError(
                    f'Cold boot never reached native desktop: last screen {state}; '
                    f'QEMU status {status.get("status", "unknown")}')
            time.sleep(min(5, remaining))
    finally:
        (output / 'resedit-restart-readiness.json').write_text(
            json.dumps(observations, indent=2) + '\n')


def native_alert_frames(image, center=None):
    # OSTen's native BAlert draws a single black perimeter around a
    # light-grey modal box. Both Finder and System create their confirmation
    # from application loopers, so BAlert::AlertPosition centers it on the
    # screen horizontally by default; a window looper centers on its parent.
    # Locate the real perimeter rather than assuming the same alert height.
    with Image.open(image) as source:
        screen = source.convert('RGB')
    w, h = screen.size
    px = screen.load()
    center = w // 2 if center is None else center
    if not 0 <= center < w:
        return
    black = (0, 0, 0)
    for top in range(60, min(h // 2, 400)):
        if px[center, top] != black:
            continue
        left = center
        right = center
        while left > 0 and px[left - 1, top] == black:
            left -= 1
        while right + 1 < w and px[right + 1, top] == black:
            right += 1
        if not 250 <= right - left <= 600 or abs(left + right - 2 * center) > 8:
            continue
        # Stock alert's light border and grey panel distinguish it from
        # an ordinary application frame. Reject incomplete/occluded edges.
        if px[left + 1, top + 1] != (255, 255, 255):
            continue
        if px[center, top + 2] != (216, 216, 216):
            continue
        for bottom in range(top + 1, min(h, top + 250)):
            if px[left, bottom] != black or px[right, bottom] != black:
                break
            if bottom - top >= 75 and all(
                    px[x, bottom] == black for x in range(left, right + 1)):
                yield left, top, right, bottom
                break


def alert_buttons(image, positive, negative, witness):
    # Require the actual centered native alert perimeter, its own exact
    # message and both isolated labels. The whole framebuffer contains
    # other overlapping windows and button outlines that confuse sparse OCR.
    matches = []
    for left, top, right, bottom in native_alert_frames(image):
        body_box = (left + 62, top + 13, right - 18, bottom - 52)
        buttons = (left + 62, bottom - 39, right - 14, bottom - 20)
        body = normalized(recognize(image, box=body_box, layout='6'))
        if body != normalized(witness):
            continue
        row = normalized(recognize(image, box=buttons, layout='7'))
        if row != normalized(negative + ' ' + positive):
            continue
        try:
            yes = locate_text(image, positive, exact=True, min_top=100,
                box=buttons, layout='7')
            no = locate_text(image, negative, exact=True, min_top=100,
                box=buttons, layout='7')
        except RuntimeError:
            continue
        if yes[0] > no[0] and abs(yes[1] - no[1]) <= 8:
            matches.append(yes)
    if len(matches) != 1:
        raise RuntimeError(f'Expected one native confirmation with exact question and buttons: {witness}')
    return matches[0]


def shutdown_confirmation(image):
    witness = 'Shut down OSTen now? Save your work first.'
    try:
        return alert_buttons(image, 'Shut Down', 'Cancel', witness)
    except RuntimeError:
        pass
    # The short System alert may begin behind the global menu. In that
    # case verify its visible perimeter and its own words, never a menu
    # item or a loose OCR match elsewhere in the framebuffer.
    with Image.open(image) as source:
        screen = source.convert('RGB')
    w, h = screen.size
    if w < 400 or h < 125:
        raise RuntimeError('No visible native shutdown confirmation')
    px = screen.load()
    black = (0, 0, 0)
    left, right = w // 2 - 175, w // 2 + 175
    if not all(px[x, 25] == (152, 152, 152) for x in (left, w // 2, right)):
        raise RuntimeError('Shutdown alert is not clipped by the global menu')
    matches = []
    for bottom in range(96, 113):
        if not all(px[x, bottom] == black for x in range(left, right + 1)):
            continue
        if not all(px[left, y] == px[right, y] == black
                and px[left + 1, y] == (255, 255, 255)
                and px[right - 1, y] == (156, 156, 156)
                for y in range(26, bottom - 1)):
            continue
        if not all(px[x, bottom - 1] == (156, 156, 156)
                for x in range(left + 1, right)):
            continue
        question = (left + 60, bottom - 72, right - 20, bottom - 52)
        cancel = (right - 163, bottom - 38, right - 112, bottom - 22)
        confirm = (right - 86, bottom - 38, right - 17, bottom - 22)
        if normalized(recognize(image, box=question, layout='7')) != normalized(witness):
            continue
        try:
            no = locate_text(image, 'Cancel', exact=True, min_top=25,
                box=cancel, layout='7')
            yes = locate_text(image, 'Shut Down', exact=True, min_top=25,
                box=confirm, layout='7')
        except RuntimeError:
            continue
        if yes[0] > no[0] and abs(yes[1] - no[1]) <= 8:
            matches.append(yes)
    if len(matches) != 1:
        raise RuntimeError('Expected exact native shutdown question and buttons')
    return matches[0]


def finder_unlocked_folder(image):
    # The Owner confirmation opens a stock Finder icon-view window at
    # (55, 38). Its very short native title tab is surrounded by grip
    # marks and window controls, and overlaps the Resource Editor title.
    # Read the title as its own line, then require three distinct installed
    # objects in the foreground folder. A background inspector, root disk
    # window, or still-open confirmation cannot satisfy these witnesses.
    finder_special(image)
    fields = (
        ('System Folder', (83, 42, 173, 56)),
        ('Finder', (376, 116, 431, 137)),
        ('System', (377, 204, 430, 224)),
        ('Resources', (184, 204, 246, 224)),
    )
    for expected, box in fields:
        actual = normalized(recognize(image, box=box, layout='7'))
        if actual != normalized(expected):
            raise RuntimeError(f'Expected unlocked System Folder {expected!r}: {actual}')
    return True


def finder_access_menu(image):
    # Three exact menu-owned rows, isolated from the Finder window and
    # resource editor beneath it. The broader OCR crop misread the
    # System Folder icon as part of the native menu in run 53054142805.
    rows = (
        ("Empty Trash...", (214, 25, 397, 44)),
        ("Dock / Undock Pop-Up Folder", (214, 44, 397, 65)),
        ("System Folder Access...", (214, 72, 397, 93)),
    )
    for expected, box in rows:
        actual = normalized(recognize(image, box=box, layout="7"))
        if actual != normalized(expected):
            raise RuntimeError(f"Expected exact native Finder Special row {expected!r}: {actual}")
    return locate_text(image, rows[-1][0], exact=True, min_top=72,
        max_top=93, box=rows[-1][1], layout="7")


def owner_unlock(require_finder_default=False, raise_inspector=True,
        finder_activation=None):
    resedit_stage('activate Finder for intentional Owner unlock')
    if finder_activation is None:
        double_click(width - 56, 75)
    else:
        if require_finder_default:
            raise RuntimeError("Root context check requires the disk window")
        click(*finder_activation)
    move_pointer(width - 64, height // 2)
    wait_for_recognized('resedit-finder-default-root', finder_special)
    if require_finder_default:
        verify_finder_context_label('Rename...', 'resedit-finder-default-context-label',
            output / 'resedit-finder-default-root.ppm')
    special = wait_for_recognized('resedit-finder-special-menu-bar', finder_special)
    click(*special)
    resedit_stage('locate System Folder Access in the opened Special menu')
    access = wait_for_recognized('resedit-finder-special-menu', finder_access_menu)
    click(*access)
    resedit_stage('confirm Owner unlock in the native Finder dialog')
    unlock = wait_for_recognized('resedit-finder-unlock-dialog',
        lambda image: alert_buttons(image, 'Unlock', 'Keep Locked',
            'Owner: Unlock the System Folder for changes in Finder? '
            'System files affect startup and stability. Finder will '
            'lock it again when restarted.'))
    click(*unlock)
    move_pointer(width - 64, height // 2)

    resedit_stage('verify Finder opened the unlocked System Folder')
    wait_for_recognized('resedit-finder-unlocked-folder', finder_unlocked_folder)

    if not raise_inspector:
        return
    # The inspector is wider than Finder's stock folder windows. Confirm
    # its exposed Save button before raising it via the blank preview pane.
    inspector = output / 'resedit-finder-unlocked-folder.ppm'
    locate_text(inspector, 'Save', exact=True,
        box=(939, 81, 987, 102), layout='7')
    click(950, 480)
    move_pointer(width - 64, height // 2)


def verify_unlocked_finder_rename():
    owner_unlock(require_finder_default=True)
    resedit_stage('verify original Rename inspector after Owner unlock')
    wait_for_recognized('resedit-finder-rename-unlocked',
        lambda image: finder_rename_editor(image, 'Rename...'))
    resedit_stage('type and save the Finder Rename replacement')
    _, save = type_finder_value(FINDER_RENAME_PROBE, 'resedit-finder-rename-owner-typed')
    click(*save)
    move_pointer(width - 64, height // 2)
    resedit_stage('verify successful native Save status')
    title, _ = wait_for_recognized('resedit-finder-rename-saved',
        lambda image: verify_finder_status(image, FINDER_RENAME_PROBE,
            'Saved. Restart the edited app.'))
    resedit_stage('close and reopen saved Finder Rename under original resource ID')
    reopen_finder_rename(title, FINDER_RENAME_PROBE,
        'resedit-finder-rename-saved-reopened', may_be_covered=True)
    resedit_stage('Finder Rename unlocked save and same-boot reopen passed')


def covered_system_info_list(image):
    # The foreground Owner folder can obscure the first INFO row. Require
    # the exact Finder obstruction AND exposed System-specific entries/ID.
    fields = (
        ('System Folder', (83, 42, 173, 56)),
        ('about.memory_label', (206, 416, 450, 438)),
        ('INFO resource [ID ed9d34fd]', (206, 438, 450, 458)),
        ('about.applications_label', (206, 480, 450, 502)),
        ('INFO resource [ID 7ef866c1]', (206, 502, 450, 523)),
    )
    for label, box in fields:
        if normalized(recognize(image, box=box, layout='7')) != normalized(label):
            raise RuntimeError(f'Expected covered System INFO witness: {label}')
    with Image.open(image) as source:
        blank = source.convert('RGB').crop((608, 115, 633, 135))
        if blank.getextrema() != ((238, 238), (238, 238), (236, 236)):
            raise RuntimeError('System INFO header is not safely exposed')
    return 620, 124


def prepare_system_reopen_list(image):
    try:
        system_about_entry(image)
    except RuntimeError:
        return covered_system_info_list(image)
    return None


def verify_unlocked_system_about(save_change=True):
    open_system_about_inspector('About OSTen', 'resedit-system-about-original')
    owner_unlock()
    resedit_stage('verify original System About inspector after Owner unlock')
    wait_for_recognized('resedit-system-about-unlocked',
        lambda image: system_about_editor(image, 'About OSTen'))
    resedit_stage('type the System About title replacement')
    click(600, 196)
    key('alt-a')
    for letter in SYSTEM_ABOUT_PROBE:
        key(letter)
    move_pointer(width - 64, height // 2)
    title, save = wait_for_recognized('resedit-system-about-owner-typed',
        lambda image: system_about_editor(image, SYSTEM_ABOUT_PROBE))
    # The paired control performs the same navigation, Owner unlock, text
    # entry and close/reopen as the edited run, but never clicks Save.
    # Read back the original value before shutdown so a control cannot
    # accidentally become a second write acceptance.
    expected = 'About OSTen'
    prefix = 'resedit-system-about-control'
    if save_change:
        click(*save)
        move_pointer(width - 64, height // 2)
        resedit_stage('verify successful native System Save status')
        title, _ = wait_for_recognized('resedit-system-about-saved',
            lambda image: system_about_status(image, SYSTEM_ABOUT_PROBE,
                'Saved. Restart the edited app.'))
        expected = SYSTEM_ABOUT_PROBE
        prefix = 'resedit-system-about-saved'
    else:
        # Match the normal save path's pointer movement, but do not
        # invoke any action or write a resource. Closing discards the draft.
        move_pointer(width - 64, height // 2)
        resedit_stage('control: leave the typed replacement unsaved')
    resedit_stage('close System inspector and reopen same INFO ID')
    click(76, title[1])
    move_pointer(width - 64, height // 2)
    raise_at = wait_for_recognized(prefix + '-before-raise',
        prepare_system_reopen_list)
    if raise_at is not None:
        click(*raise_at)
        move_pointer(width - 64, height // 2)
    xy = wait_for_recognized(prefix + '-list', system_about_entry)
    double_click(*xy)
    move_pointer(width - 64, height // 2)
    wait_for_recognized(prefix + '-editor',
        lambda image: system_about_editor(image, expected))
    resedit_stage('System About unlocked save and same-boot reopen passed'
        if save_change else 'control: original System INFO value reopened without Save')


def test_system_control_route():
    """Host checks compare exact native input calls, not a fake VM pass."""
    from unittest.mock import patch

    # Exercise title, exact column labels and geometry before dismissing any
    # chooser. Use the actual centered-panel offset from run 53119267446.
    panel = Path("launch-panel.ppm")
    headings = {"Resource Editor: Open": (416, 104), "Name": (461, 182),
                "Modified": (722, 182)}
    def panel_locate(image, label, exact, **kwargs):
        assert image == panel and exact
        if label != "Resource Editor: Open":
            assert kwargs == {"box": (401, 169, 756, 192), "layout": "7"}
        if label not in headings:
            raise RuntimeError("missing exact label")
        return headings[label]
    with patch.dict(globals(), {"width": 1280, "height": 800}), patch(
            __name__ + ".locate_text", side_effect=panel_locate):
        assert verify_launch_chooser(panel) == panel
        for label in tuple(headings):
            original = headings.pop(label)
            try:
                verify_launch_chooser(panel)
            except RuntimeError:
                pass
            else:
                raise AssertionError("Unverified native chooser accepted")
            finally:
                headings[label] = original
        headings["Modified"] = (690, 182)
        try:
            verify_launch_chooser(panel)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Incorrect column geometry accepted")

    # Witnessed OCR text of each isolated menu row. Verify that all are
    # required and the click remains confined to the access command.
    actual_rows = {
        (214, 25, 397, 44): "Empty Trash...\n",
        (214, 44, 397, 65): "Dock / Undock Pop-Up Folder\n",
        (214, 72, 397, 93): "System Folder Access...\n",
    }
    def menu_ocr(image, box, layout):
        assert layout == "7"
        return actual_rows[box]
    with patch(__name__ + ".recognize", side_effect=menu_ocr), patch(
            __name__ + ".locate_text", return_value=(285, 84)) as locate:
        assert finder_access_menu(Path("witness.ppm")) == (285, 84)
        locate.assert_called_once_with(Path("witness.ppm"), "System Folder Access...",
            exact=True, min_top=72, max_top=93, box=(214, 72, 397, 93), layout="7")
        for missing in actual_rows:
            original = actual_rows[missing]
            actual_rows[missing] = "System Folder"
            try:
                finder_access_menu(Path("witness.ppm"))
            except RuntimeError:
                pass
            else:
                raise AssertionError("wrong or obscured Special menu row accepted")
            finally:
                actual_rows[missing] = original

    def simulate(save_change, corrupt_control=False):
        calls = []
        displayed = 'About OSTen'
        committed = displayed
        typed = False
        def click_stub(x, y):
            nonlocal committed, displayed, typed
            calls.append(('click', x, y))
            if (x, y) == (800, 670):
                committed = displayed
            elif (x, y) == (76, 80):
                displayed = committed
                typed = False
        def key_stub(letter):
            nonlocal displayed, typed
            calls.append(('key', letter))
            if letter == 'alt-a':
                displayed = ''
                typed = True
            elif typed:
                displayed += letter
        def editor_stub(image, value):
            if displayed != value:
                raise RuntimeError('value mismatch')
            return ((100, 80), (800, 670))
        def status_stub(image, value, status):
            assert committed == value and status == 'Saved. Restart the edited app.'
            return editor_stub(image, value)
        def wait_stub(name, validate):
            nonlocal committed, displayed
            calls.append(('read', name))
            if corrupt_control and name == 'resedit-system-about-control-editor':
                committed = displayed = SYSTEM_ABOUT_PROBE
            return validate(name)
        with patch.dict(globals(), {
                'open_system_about_inspector': lambda *a: calls.append(('open', *a)),
                'owner_unlock': lambda: calls.append(('unlock',)),
                'resedit_stage': lambda *a: None,
                'move_pointer': lambda *a: None,
                'click': click_stub,
                'key': key_stub,
                'wait_for_recognized': wait_stub,
                'system_about_editor': editor_stub,
                'system_about_status': status_stub,
                'prepare_system_reopen_list': lambda image: None,
                'system_about_entry': lambda image: (200, 160),
                'double_click': lambda *a: calls.append(('double', *a)),
                'width': 1280, 'height': 800}):
            verify_unlocked_system_about(save_change)
        return calls, committed

    control, original = simulate(False)
    edited, replacement = simulate(True)
    assert original == 'About OSTen' and replacement == SYSTEM_ABOUT_PROBE
    assert ('click', 800, 670) not in control
    assert edited.count(('click', 800, 670)) == 1
    # Both paths must reach the same original inspector, unlock, type,
    # close and reopen via the stable entry; only the Save click differs.
    assert [c for c in control if c[0] != 'read'] == [
        c for c in edited if c[0] != 'read' and c != ('click', 800, 670)]
    assert ('read', 'resedit-system-about-control-editor') in control
    try:
        simulate(False, corrupt_control=True)
    except RuntimeError as error:
        assert str(error) == 'value mismatch'
    else:
        raise AssertionError('Control accepted an altered value')
    print('Paired System control input and unchanged readback fixtures passed')


SELF_TITLE_KEY = 'browser.types.title'
SELF_TITLE_ID = '38c50dad'
SELF_TITLE_ORIGINAL = 'OSTen ResEdit — Resource Types'
SELF_TITLE_PROBE = 'reseditprobe'


def self_browser_title(image):
    # Native stock Resource Types tab starts at x=84,y=53. Derive its
    # complete focused boundary, then exclude exactly the two right
    # controls (decorator button size/inset and title padding).
    with Image.open(image) as source:
        screen = source.convert('RGB')
        if screen.getpixel((83, 53)) == (0, 0, 0):
            raise RuntimeError('Unexpected Resource Types tab left edge')
        end = 84
        while end < 325 and screen.getpixel((end, 53)) == (0, 0, 0):
            end += 1
        if not 189 <= end <= 324:
            raise RuntimeError('Expected focused native Resource Types tab')
    # A non-truncated tab has centered text and two exposed grip strips.
    # On the actual System Resource Types frame, (113,56,end-48,72)
    # reads the complete title without OCR treating those grips as '='.
    title_box = (103, 56, 288, 72) if end == 324 else (113, 56, end - 48, 72)
    title = recognize(image, layout='7', box=title_box,
        resample=Image.Resampling.BICUBIC).strip()
    return title, end


def self_startup_browser(image, expected):
    title, end = self_browser_title(image)
    if expected == SELF_TITLE_ORIGINAL:
        # Stock text is deliberately truncated by the 240px decorator cap.
        # Full original text is verified separately in the inspector.
        if end != 324 or title != 'OSTen ResEdit — Resource T...':
            raise RuntimeError(f'Unexpected original Resource Types tab: {title!r}, {end}')
    elif expected == SELF_TITLE_PROBE:
        # A short title must be entirely visible, not a prefix at the cap.
        if end >= 324 or title != expected:
            raise RuntimeError(f'Unexpected persisted startup Resource Types tab: {title!r}, {end}')
    else:
        raise RuntimeError('Unknown ResEdit startup title fixture')
    for text, box in (
            ('File', (78, 0, 268, 25)),
            ('No file opened', (318, 94, 540, 119)),
            ('Double-click a resource type to browse its contents', (101, 123, 411, 147))):
        actual = normalized(recognize(image, box=box, layout='7'))
        if actual != normalized(text):
            raise RuntimeError(f'Expected untouched startup browser {text!r}: {actual}')
    with Image.open(image) as source:
        if source.convert('RGB').crop((200, 180, 550, 535)).getextrema() != ((255, 255),) * 3:
            raise RuntimeError('ResEdit startup browser is not empty; chooser or loaded list present')
    return image


def self_catalog_geometry(image):
    title, end = self_browser_title(image)
    expected = 'resourceeditorresourcetypes'
    raw = normalized(title)
    if raw != expected and not (end == 324
            and title.endswith(('...', '…'))
            and raw.startswith('resourceeditorresour')
            and expected.startswith(raw)):
        raise RuntimeError(f'Unexpected installed ResourceEditor tab: {title!r}')
    for text, box in (
            ('File', (78, 0, 268, 25)),
            ('ResourceEditor', (318, 94, 540, 119)),
            ('Double-click a resource type to browse its contents', (101, 123, 411, 147))):
        actual = normalized(recognize(image, box=box, layout='7'))
        if actual != normalized(text):
            raise RuntimeError(f'Expected installed ResourceEditor catalog {text!r}: {actual}')
    return 185, 64, (165, 150, 245, 570)


def locate_self_catalog_target(image, directory, target, sibling):
    x, y, rows = chooser_geometry(image)
    # Exact breadcrumb, with a wider crop for ResourceEditor.
    label = recognize(image, layout='7', box=(x - 9, y + 38, x + 110, y + 64))
    if normalized(label) != normalized(directory):
        raise RuntimeError(f'Expected Resource Editor chooser directory {directory}: {label!r}')
    if (directory, target, sibling) != ('ResourceEditor', 'Interface.ostr', 'ResourceIndex.osti'):
        return locate_chooser_row(image, rows, target, (sibling,))

    # On the actual native manifest chooser, whole-column nearest-neighbor
    # OCR confuses the capital I in ResourceIndex with a lowercase l.
    # Require the exact target row, then isolate the next native row's
    # filename (not icon, size, date, or title) and use single-line bicubic
    # OCR. Preserve both independent row and directory/header witnesses.
    target_xy = locate_chooser_row(image, rows, target, ())
    if not (y + 92 <= target_xy[1] <= y + 103):
        raise RuntimeError('Expected Interface.ostr in first manifest row')
    witness_box = (x - 6, y + 109, x + 114, y + 129)
    if not (rows[0] <= witness_box[0] < witness_box[2] <= rows[2]
            and rows[1] <= witness_box[1] < witness_box[3] <= rows[3]
            and target_xy[1] + 8 < witness_box[1]):
        raise RuntimeError('Manifest sibling row is outside native chooser or overlaps target')
    witness = recognize(image, layout='7', box=witness_box,
        resample=Image.Resampling.BICUBIC).strip()
    if witness != sibling:
        raise RuntimeError(f'Expected exact manifest sibling {sibling!r}, got {witness!r}')
    return target_xy


def choose_self_catalog(folder_xy):
    # Resource Editor is actually installed under Applications, NOT
    # System Folder (only Finder and System executables live there).
    # Navigate directly to the shipped manifest and verify its folder and
    # sibling index, avoiding an ambiguous similarly named app or catalog.
    double_click(*folder_xy)
    for directory, target, sibling, name in (
            ('System Folder', 'Resources', 'Fonts', 'resedit-self-system-folder'),
            ('Resources', 'ResourceEditor', 'Finder', 'resedit-self-resources-folder'),
            ('ResourceEditor', 'Interface.ostr', 'ResourceIndex.osti', 'resedit-self-manifest-folder')):
        def validate(image):
            return locate_self_catalog_target(image, directory, target, sibling)
        resedit_stage(f'locate {target} in native {directory} chooser')
        xy = wait_for_recognized(name, validate)
        double_click(*xy)
        move_pointer(width - 64, height // 2)


def find_self_text_type(image, kind="TEXT"):
    for step in range(12):
        x, y, column = self_catalog_geometry(image)
        try:
            return locate_text(image, kind, exact=True, box=column, layout='11')
        except RuntimeError:
            if step == 11:
                raise
        resedit_stage(f'scroll installed ResourceEditor Resource Types ({step + 1}/11)')
        wheel_down_at(x + 120, y + 190)
        name = f'resedit-self-types-scroll-{step + 1}'
        screenshot(name)
        image = output / f'{name}.ppm'


def self_list_header(image, kind="TEXT"):
    if normalized(recognize(image, box=(78, 0, 268, 25), layout='7')) != 'file':
        raise RuntimeError('ResEdit is not the active native application')
    # The real NUMB list from run 53330869597 reads NUME at nearest
    # neighbor scaling; bicubic reads the complete actual heading correctly.
    # Both paths require exact normalized heading equality, not a fuzzy
    # spelling match or acceptance of a different resource type.
    try:
        locate_text(image, f'{kind} Resources', min_top=0, exact=True,
            box=(150, 86, 270, 104), layout='7')
    except RuntimeError:
        heading = normalized(recognize(image, box=(150, 86, 270, 104),
            layout='7', resample=Image.Resampling.BICUBIC))
        if heading != normalized(kind + ' Resources'):
            raise RuntimeError(f'Wrong native resource list heading: {heading}')
    hint = normalized(recognize(image, box=(132, 114, 430, 140), layout='7'))
    if hint != 'doubleclickaresourcetoopenitseditor':
        raise RuntimeError(f'Expected native ResourceEditor {kind} entries list')


def self_visible_row(image, name, identifier, top=146, bottom=570, kind="TEXT", detail_prefix=None):
    # Locate the key by text, never by its ordinal index or mouse coordinate.
    # Validate its entire line and the separately drawn ID on the same row.
    try:
        x, y = locate_text(image, name, exact=True, min_top=top, max_top=bottom,
            box=(206, top, 555, min(bottom + 8, 586)), layout='11')
    except RuntimeError:
        # Sparse OCR omits the selected row on actual run 53145022636.
        # A selected row has the stock highlight across the blank right
        # strip. Locate its full 64-pixel span, then verify the complete
        # key and ID using isolated lines (never accept color alone).
        with Image.open(image) as source:
            frame = source.convert("RGB")
            spans = []
            start = None
            for row in range(top, min(bottom + 16, 586) + 1):
                selected = (row < min(bottom + 16, 586)
                    and frame.getpixel((560, row)) == (192, 217, 243)
                    and frame.getpixel((635, row)) == (192, 217, 243))
                if selected and start is None:
                    start = row
                elif not selected and start is not None:
                    if row - start == 64:
                        spans.append(start)
                    start = None
        if len(spans) != 1:
            raise RuntimeError(f"Expected one complete highlighted {kind} row")
        x, y = 240, spans[0] + 24
        if not top <= y < bottom:
            raise RuntimeError("Highlighted resource outside visible list")
    key_text = normalized(recognize(image, box=(206, y - 10, 555, y + 9),
        layout='7', resample=Image.Resampling.BICUBIC))
    if key_text != normalized(name):
        raise RuntimeError(f'Wrong complete ResourceEditor {kind} key: {key_text}')
    detail = normalized(recognize(image, box=(206, y + 10, 555, y + 31),
        layout='7', resample=Image.Resampling.BICUBIC))
    if detail != (detail_prefix or kind.lower() + 'resourceid') + identifier:
        raise RuntimeError(f'Wrong ResourceEditor {kind} ID for {name}: {detail}')
    return x, y


def self_title_entry(image):
    self_list_header(image)
    return self_visible_row(image, SELF_TITLE_KEY, SELF_TITLE_ID)


def find_self_title_entry(prefix):
    # Bounded scroll of the native TEXT list. Confirm exact header on
    # every frame and require an exact stable ID before opening an editor.
    for step in range(60):
        name = prefix + f'-scroll-{step:02d}'
        screenshot(name)
        image = output / f'{name}.ppm'
        self_list_header(image)
        try:
            return self_title_entry(image)
        except RuntimeError as error:
            failure = error
        before = chooser_viewport(image, (206, 146, 555, 586))
        wheel_down_at(440, 320)
        screenshot(name + '-after')
        if chooser_viewport(output / f'{name}-after.ppm', (206, 146, 555, 586)) == before:
            raise RuntimeError(f'ResourceEditor TEXT list stopped scrolling before exact key/ID: {failure}')
    raise RuntimeError(f'ResourceEditor startup title row not found: {failure}')


def self_title_editor(image, value):
    return finder_rename_editor(image, value, 'ResourceEditor', SELF_TITLE_KEY,
        value_resample=Image.Resampling.BICUBIC)


def self_title_status(image, value, expected):
    result = self_title_editor(image, value)
    status = normalized(recognize(image, box=(83, 654, 1013, 679), layout='7'))
    if status != normalized(expected):
        raise RuntimeError(f'Expected ResourceEditor inspector status {expected!r}: {status}')
    return result


def open_self_title_inspector(value, name):
    resedit_stage('verify installed ResourceEditor Resource Types and TEXT group')
    types = wait_for_recognized('resedit-self-types',
        lambda image: self_catalog_geometry(image) and image)
    double_click(*find_self_text_type(types))
    move_pointer(width - 64, height // 2)
    wait_for_recognized('resedit-self-text-entries', lambda image: self_list_header(image))
    resedit_stage('scroll installed ResourceEditor TEXT to browser.types.title stable ID 38c50dad')
    xy = find_self_title_entry(name + '-entry')
    double_click(*xy)
    move_pointer(width - 64, height // 2)
    return wait_for_recognized(name, lambda image: self_title_editor(image, value))


def type_self_title(value, name):
    click(600, 196)
    key('alt-a')
    for letter in value:
        key(letter)
    move_pointer(width - 64, height // 2)
    return wait_for_recognized(name, lambda image: self_title_editor(image, value))


def covered_self_text_list(image):
    if normalized(recognize(image, box=(83, 42, 173, 56), layout='7')) != 'systemfolder':
        raise RuntimeError('Expected Owner System Folder covering ResourceEditor TEXT list')
    with Image.open(image) as source:
        blank = source.convert('RGB').crop((608, 115, 633, 135))
        if blank.getextrema() != ((238, 238), (238, 238), (236, 236)):
            raise RuntimeError('ResourceEditor TEXT header is not safely exposed')
    # The list was already validated and scrolled to the target. Depending
    # on its row position, any of these exact neighboring self-specific
    # stable IDs in the unoccluded lower viewport is a safe identity witness.
    for name, identifier in (
            ('editor.undo_save', '7eb7df1b'), ('editor.undo_graphic', '2cae591a'),
            ('browser.types.window', '8609e121'), ('browser.entries.window', '2a939e12'),
            ('browser.pixel.window', 'b5fe928a'), ('browser.pixel.canvas', '9496e26a'),
            (SELF_TITLE_KEY, SELF_TITLE_ID), ('browser.types.title_suffix', '524cadf3'),
            ('browser.types.open', '68c4274d'), ('browser.types.refresh', 'c925ddf0'),
            ('browser.types.no_file', '34e4cc25'), ('browser.types.hint', 'dbe43184'),
            ('browser.entries.title_suffix', 'f7b1781c'), ('browser.entries.hint', '7ae7218b'),
            ('browser.entries.generic_icon', 'a07ab1d1')):
        try:
            self_visible_row(image, name, identifier, top=414, bottom=575)
            return 620, 124
        except RuntimeError:
            pass
    raise RuntimeError('No exact exposed ResourceEditor TEXT neighbor and stable ID')


def prepare_self_reopen_list(image):
    try:
        self_title_entry(image)
        return None
    except RuntimeError:
        return covered_self_text_list(image)


def reopen_self_title(title, value, prefix, may_be_covered=False):
    click(76, title[1])
    move_pointer(width - 64, height // 2)
    if may_be_covered:
        xy = wait_for_recognized(prefix + '-before-raise', prepare_self_reopen_list)
        if xy is not None:
            click(*xy)
            move_pointer(width - 64, height // 2)
    xy = wait_for_recognized(prefix + '-list', self_title_entry)
    double_click(*xy)
    move_pointer(width - 64, height // 2)
    return wait_for_recognized(prefix + '-editor', lambda image: self_title_editor(image, value))


def verify_self_title_write():
    open_self_title_inspector(SELF_TITLE_ORIGINAL, 'resedit-self-title-original')
    resedit_stage('type replacement in locked ResourceEditor startup-title inspector')
    _, save = type_self_title(SELF_TITLE_PROBE, 'resedit-self-title-locked-typed')
    click(*save)
    move_pointer(width - 64, height // 2)
    resedit_stage('verify ResourceEditor self-edit denied while System Folder locked')
    title, _ = wait_for_recognized('resedit-self-title-locked',
        lambda image: self_title_status(image, SELF_TITLE_PROBE,
            "Unlock the System Folder in Finder's Special menu first."))
    reopen_self_title(title, SELF_TITLE_ORIGINAL, 'resedit-self-title-unchanged')
    owner_unlock()
    resedit_stage('verify original ResourceEditor startup-title inspector after Owner unlock')
    wait_for_recognized('resedit-self-title-unlocked',
        lambda image: self_title_editor(image, SELF_TITLE_ORIGINAL))
    _, save = type_self_title(SELF_TITLE_PROBE, 'resedit-self-title-owner-typed')
    click(*save)
    move_pointer(width - 64, height // 2)
    resedit_stage('verify successful native ResourceEditor self-edit Save')
    title, _ = wait_for_recognized('resedit-self-title-saved',
        lambda image: self_title_status(image, SELF_TITLE_PROBE, 'Saved. Restart the edited app.'))
    resedit_stage('reopen ResourceEditor startup-title under original stable TEXT ID')
    reopen_self_title(title, SELF_TITLE_PROBE, 'resedit-self-title-saved-reopened',
        may_be_covered=True)
    resedit_stage('ResourceEditor startup-title unlocked save and same-boot reopen passed')


def native_system_about(image, expected):
    # Actual guest run 51642229367: about.frame=(145,80,725,639),
    # focused tab from x=139 through 297, y=58 through 77. The complete
    # expected title is between the left grip and the right grip/controls.
    # Require the measured tab boundary so a longer title cannot pass by
    # having its suffix cropped away. This probe is for the unchanged
    # stock decorator plus the specific persisted temporary System title.
    if expected != SYSTEM_ABOUT_PROBE:
        raise RuntimeError('Unexpected System About probe title')
    with Image.open(image) as source:
        tab = source.convert('RGB')
        if (tab.crop((139, 58, 298, 59)).getextrema() !=
                ((0, 0), (0, 0), (0, 0))
                or tab.getpixel((138, 58)) == (0, 0, 0)
                or tab.getpixel((298, 58)) == (0, 0, 0)):
            raise RuntimeError('Expected exact native About title-tab boundary')
    actual = recognize(image, box=(169, 61, 250, 76),
        layout='7', resample=Image.Resampling.BICUBIC).strip()
    if actual != expected:
        raise RuntimeError(f'Expected complete native About title {expected!r}: {actual!r}')
    # Never accept the editable field or unchanged System menu caption as
    # the native title; require two distinct exact body witnesses as well.
    for label, box in (
            ('Developer Preview', (430, 99, 690, 120)),
            ('Native OSTen desktop', (430, 139, 710, 160))):
        actual = normalized(recognize(image, box=box, layout='7'))
        if actual != normalized(label):
            raise RuntimeError(f'Expected native About body {label!r}: {actual}')
    return True


SYSTEM_COLOR_KEY = "about.color.paper"
SYSTEM_COLOR_ID = "19c13462"
SYSTEM_COLOR_DEFAULT = (242, 242, 238)
SYSTEM_COLOR_PROBE = (0, 242, 238)


def require_rgb_patch(image, box, expected):
    with Image.open(image) as source:
        actual = source.convert("RGB").crop(box).getextrema()
    if actual != tuple((channel, channel) for channel in expected):
        raise RuntimeError(f"Expected uniform RGB {expected} in {box}, got {actual}")


def system_color_editor_title(content, key=SYSTEM_COLOR_KEY):
    # Actual native tab in run 52813080955 shows "Color E..." rather
    # than the full caption. Require the entire stable resource key and
    # exact full or visibly truncated editor suffix, not a generic prefix.
    if normalized(content) == normalized(key + " Color Editor"):
        return True
    if key == SYSTEM_COLOR_KEY:
        return normalized(content) == normalized(key + " Color E...")
    # The longer self key can consume the tab width. Require the entire
    # key, a visibly truncated title, and a valid suffix prefix.
    return content.strip().endswith(("...", "…")) and normalized(content) in (
        normalized(key + " Color Editor"[:length])
        for length in range(len(" Color Editor")))


def color_editor(image, expected, saved=False, key=SYSTEM_COLOR_KEY):
    if normalized(recognize(image, box=(78, 0, 268, 25), layout="7")) != "file":
        raise RuntimeError("ResEdit is not the active native application")
    title = recognize(image, box=(204, 125, 386, 142), layout="7")
    if not system_color_editor_title(title, key):
        raise RuntimeError(f"Expected exact COLR editor title: {title!r}")
    hint = normalized(recognize(image, box=(208, 153, 666, 183), layout="7"))
    if hint != normalized("Move the sliders to change the selected RGB resource"):
        raise RuntimeError(f"Expected dedicated native RGB editor: {hint}")
    for label, y in (("Red", 193), ("Green", 257), ("Blue", 321)):
        locate_text(image, label, exact=True, box=(208, y, 340, y + 24), layout="7")
    require_rgb_patch(image, (580, 228, 653, 345), expected)
    status = normalized(recognize(image, box=(208, 452, 666, 487), layout="7"))
    witness = ("Saved. Restart the application to reload" if saved
        else "The preview reflects your selected values")
    if status != normalized(witness):
        raise RuntimeError(f"Expected color editor status {witness!r}: {status}")
    revert = locate_text(image, "Revert", exact=True, box=(450, 408, 548, 443), layout="7")
    save = locate_text(image, "Save", exact=True, box=(568, 408, 672, 443), layout="7")
    return revert, save


def find_system_color_row(prefix, key=SYSTEM_COLOR_KEY, identifier=SYSTEM_COLOR_ID, kind="COLR", detail_prefix=None):
    # Bound scrolling to the COLR viewport and require the exact key and
    # stable ID in the same row, not a similarly named palette entry.
    for step in range(24):
        name = prefix + f"-scroll-{step:02d}"
        screenshot(name)
        image = output / f"{name}.ppm"
        self_list_header(image, kind)
        try:
            return self_visible_row(image, key, identifier, kind=kind, detail_prefix=detail_prefix)
        except RuntimeError as error:
            failure = error
        before = chooser_viewport(image, (206, 146, 555, 586))
        wheel_down_at(440, 320)
        screenshot(name + "-after")
        if chooser_viewport(output / f"{name}-after.ppm", (206, 146, 555, 586)) == before:
            raise RuntimeError(f"{kind} list stopped before exact key/ID: {failure}")
    raise RuntimeError(f"{kind} row not found: {failure}")


def open_system_color_editor(expected, prefix):
    resedit_stage("open the installed System COLR resource group")
    types = wait_for_recognized(prefix + "-types",
        lambda image: finder_catalog_geometry(image, "System") and image)
    double_click(*find_finder_text_type(types, "System", "COLR"))
    move_pointer(width - 64, height // 2)
    wait_for_recognized(prefix + "-entries", lambda image: self_list_header(image, "COLR"))
    resedit_stage("locate about.color.paper with stable COLR ID 19c13462")
    double_click(*find_system_color_row(prefix))
    move_pointer(width - 64, height // 2)
    resedit_stage("verify dedicated about.color.paper RGB editor and expected preview")
    return wait_for_recognized(prefix + "-editor", lambda image: color_editor(image, expected))


def color_lock_alert(image, center=445):
    witness = "Unlock System Folder Access from Finder's Special menu first."
    matches = []
    # ColorEditorWindow creates this BAlert from its own looper. The
    # native editor frame spans x=184..706; the observed dialog is thus
    # centered on the parent (x=445), not the framebuffer midpoint.
    for left, top, right, bottom in native_alert_frames(image, center=center):
        body = normalized(recognize(image, box=(left + 62, top + 13,
            right - 18, bottom - 52), layout="6"))
        buttons = (left + 62, bottom - 39, right - 14, bottom - 20)
        if body != normalized(witness) or normalized(recognize(image, box=buttons,
                layout="7")) != "ok":
            continue
        matches.append(locate_text(image, "OK", exact=True, min_top=100,
            box=buttons, layout="7"))
    if len(matches) != 1:
        raise RuntimeError("Expected one native locked System Folder alert")
    return matches[0]


def set_color_red_minimum():
    # BSlider constrains a click at the left edge of its own frame to
    # the minimum position. Verify the exact resulting RGB before Save.
    click(210, 226)
    move_pointer(width - 64, height // 2)


def verify_color_write(open_editor, original, probe, key, prefix):
    open_editor(original, prefix + "-original")
    resedit_stage("attempt a dedicated COLR Save while locked")
    set_color_red_minimum()
    revert, save = wait_for_recognized(prefix + "-locked-typed",
        lambda image: color_editor(image, probe, key=key))
    click(*save)
    move_pointer(width - 64, height // 2)
    ok = wait_for_recognized(prefix + "-denied", color_lock_alert)
    click(*ok)
    move_pointer(width - 64, height // 2)
    # Revert performs _Load from the installed manifest, proving the
    # denial preserved the original RGB rather than just the preview.
    revert, _ = wait_for_recognized(prefix + "-denied-editor",
        lambda image: color_editor(image, probe, key=key))
    click(*revert)
    move_pointer(width - 64, height // 2)
    wait_for_recognized(prefix + "-unchanged",
        lambda image: color_editor(image, original, key=key))
    owner_unlock(raise_inspector=False)
    # Finder's unlocked folder is narrower than the color preview. Use
    # only its independently verified exposed noninteractive sample.
    frame = output / "resedit-finder-unlocked-folder.ppm"
    require_rgb_patch(frame, (580, 228, 653, 345), original)
    click(620, 285)
    move_pointer(width - 64, height // 2)
    wait_for_recognized(prefix + "-unlocked",
        lambda image: color_editor(image, original, key=key))
    resedit_stage("save distinctive native RGB through the native color editor")
    set_color_red_minimum()
    revert, save = wait_for_recognized(prefix + "-owner-typed",
        lambda image: color_editor(image, probe, key=key))
    click(*save)
    move_pointer(width - 64, height // 2)
    revert, _ = wait_for_recognized(prefix + "-saved",
        lambda image: color_editor(image, probe, saved=True, key=key))
    click(*revert)
    move_pointer(width - 64, height // 2)
    wait_for_recognized(prefix + "-readback",
        lambda image: color_editor(image, probe, key=key))
    resedit_stage("COLR saved and reloaded from installed manifest")


def verify_system_color_write():
    verify_color_write(open_system_color_editor, SYSTEM_COLOR_DEFAULT,
        SYSTEM_COLOR_PROBE, SYSTEM_COLOR_KEY, "resedit-system-color")


SELF_COLOR_KEY = "browser.types.background"
SELF_COLOR_ID = "3c959cc1"
SELF_COLOR_DEFAULT = (239, 239, 237)
SELF_COLOR_PROBE = (0, 239, 237)


def open_self_color_editor(expected, prefix):
    resedit_stage("open installed ResourceEditor COLR group")
    types = wait_for_recognized(prefix + "-types",
        lambda image: self_catalog_geometry(image) and image)
    double_click(*find_self_text_type(types, "COLR"))
    move_pointer(width - 64, height // 2)
    wait_for_recognized(prefix + "-entries",
        lambda image: self_list_header(image, "COLR"))
    resedit_stage("locate browser.types.background stable COLR ID 3c959cc1")
    double_click(*find_system_color_row(prefix, SELF_COLOR_KEY, SELF_COLOR_ID))
    move_pointer(width - 64, height // 2)
    return wait_for_recognized(prefix + "-editor",
        lambda image: color_editor(image, expected, key=SELF_COLOR_KEY))


def self_startup_color(image, expected):
    self_startup_browser(image, SELF_TITLE_ORIGINAL)
    for patch in ((540, 95, 605, 120), (110, 570, 580, 590), (90, 80, 99, 590)):
        require_rgb_patch(image, patch, expected)
    return image


def verify_self_color_write():
    verify_color_write(open_self_color_editor, SELF_COLOR_DEFAULT,
        SELF_COLOR_PROBE, SELF_COLOR_KEY, "resedit-self-color")



# Native Finder ICON entry: 48 x 48 RGBA asset, not a TEXT fallback.
FINDER_ICON_KEY = "trash-empty"
FINDER_ICON_ID = "6fc88f69"
ICON_RED = (220, 42, 47)
ICON_CELLS = tuple((x, y) for y in range(19, 24) for x in range(22, 27))
# Independently observed stock artwork pixels in run 53158794637. Interior
# patch stays inside the painted block even with Finder's 51x49 scaling.
ICON_DESKTOP_PATCH = (1222, 725, 1225, 728)
ICON_DESKTOP_STOCK = ((184,182,186),(175,174,178),(175,174,178),
    (191,189,193),(173,172,179),(173,172,179),
    (203,201,204),(172,171,179),(172,171,179))
ICON_UNCHANGED = (
    ((1216,714,1219,717), ((227,226,227),(226,226,226),(226,226,226),
        (184,182,184),(183,181,183),(182,180,182),
        (188,186,188),(188,187,188),(185,184,186))),
    ((1222,734,1225,737), ((197,197,200),(170,169,176),(170,169,176),
        (200,199,203),(172,171,177),(172,171,177),
        (203,201,204),(171,171,177),(171,171,177))),
)


def exact_pixel_block(image, box, expected):
    with Image.open(image) as source:
        actual = tuple(source.convert("RGB").crop(box).getdata())
    if actual != tuple(expected):
        raise RuntimeError(f"Unexpected artwork pixels at {box}: {actual[:9]}")


def native_finder_list_artwork(image):
    # Both independent Finder menu routes reach the same stock Applications
    # list. Require the document artwork at both row-relative placements,
    # including its exact border and the white margin before the label.
    ink, paper = (48,42,31), (255,255,255)
    with Image.open(image) as source:
        pixels = source.convert("RGB")
        for top in (115, 138):
            for x, y in ((114,top),(126,top),(114,top+16),(126,top+16)):
                if pixels.getpixel((x,y)) != ink:
                    raise RuntimeError("Native Finder list document border moved")
            for y in range(top-1,top+18):
                if pixels.getpixel((113,y)) != paper or pixels.getpixel((127,y)) != paper:
                    raise RuntimeError("Native Finder list document margin changed")
            for x in range(114,127):
                if (pixels.getpixel((x,top-1)) != paper
                        or pixels.getpixel((x,top+17)) != paper):
                    raise RuntimeError("Native Finder list document height changed")
    return True


def native_finder_fallback_document(image):
    # A genuine previous VM frame of Finder's Applications icon view.
    # Find the entire stock paper/fold/line silhouette, not just a color.
    fixture = Path(__file__).with_name("fixtures") / "native-finder-fallback-document.png"
    with Image.open(fixture) as source:
        reference = source.convert("RGB").crop((228,105,258,141)).tobytes()
    with Image.open(image) as source:
        rgb = source.convert("RGB")
        pixels = rgb.load()
        found = []
        # Search the foreground Applications folder's possible icon area;
        # the exact shape survives window movement, not custom artwork.
        for y in range(65, min(300, rgb.height-36)):
            for x in range(65, min(700, rgb.width-30)):
                if pixels[x,y] != (48,42,31) or pixels[x+29,y] != (48,42,31):
                    continue
                if rgb.crop((x,y,x+30,y+36)).tobytes() == reference:
                    found.append((x,y))
    if not found:
        raise RuntimeError("Stock Finder fallback document geometry not rendered")
    return found


def test_native_finder_fallback_frame():
    import tempfile
    fixture = Path(__file__).with_name("fixtures") / "native-finder-fallback-document.png"
    found = native_finder_fallback_document(fixture)
    assert (228,105) in found
    with tempfile.TemporaryDirectory() as directory, Image.open(fixture) as original:
        changed = original.convert("RGB")
        for x,y in found:
            changed.putpixel((x+10,y+12),(249,247,237))
        path = Path(directory) / "changed.png"
        changed.save(path)
        try:
            native_finder_fallback_document(path)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Altered document lines accepted as stock")
    print("Native Finder fallback document geometry replay: PASS")


if sys.argv[1:] == ["--test-native-finder-fallback-frame"]:
    test_native_finder_fallback_frame()
    raise SystemExit(0)


def native_finder_icon(image, changed):
    # Assert the real desktop label and unchanged surrounding artwork;
    # neither the pixel editor nor a red pixel anywhere else qualifies.
    locate_text(image, "Trash", exact=True, min_top=750,
        box=(1175, 753, 1265, 785), layout="7")
    for box, stock in ICON_UNCHANGED:
        exact_pixel_block(image, box, stock)
    exact_pixel_block(image, ICON_DESKTOP_PATCH,
        (ICON_RED,) * 9 if changed else ICON_DESKTOP_STOCK)
    return True


def icon_source():
    source = Path(__file__).resolve().parents[3] / "data/osten/resources/Finder/trash-empty.rgba"
    raw = source.read_bytes()
    if len(raw) != 48 * 48 * 4:
        raise RuntimeError("Unexpected stock icon dimensions")
    return Image.frombytes("RGBA", (48, 48), raw)


def icon_pixel_witness(image, changed):
    stock = icon_source()
    # Canvas begins at window (135,75) + composed frame (10,10);
    # 8px cells at paint origin (16,16), actual preview 2px per pixel.
    # Verify every edited pixel in both renderings, plus untouched opaque
    # source cells outside the block. Grid borders are excluded.
    for x, y in ICON_CELLS + ((24, 16), (24, 29), (20, 28)):
        r, g, b, a = stock.getpixel((x, y))
        if a != 255:
            raise RuntimeError("Expected opaque source pixel")
        rgb = ICON_RED if changed and (x,y) in ICON_CELLS else (r,g,b)
        left, top = 161 + x*8, 101 + y*8
        require_rgb_patch(image, (left+2, top+2, left+6, top+6), rgb)
        left, top = 690 + x*2, 322 + y*2
        require_rgb_patch(image, (left, top, left+2, top+2), rgb)


def finder_icon_editor(image, changed, status):
    if normalized(recognize(image, box=(78,0,268,25), layout="7")) != "file":
        raise RuntimeError("ResEdit is not active")
    title = recognize(image, box=(162,53,337,75), layout="7")
    if normalized(title) != normalized("trash-empty Pixel Editor"):
        raise RuntimeError(f"Wrong native pixel editor title: {title!r}")
    for label, box in (("Palette (click a color)", (687,87,896,116)),
            ("Actual pixels", (687,294,835,313))):
        locate_text(image, label, exact=True, min_top=0, box=box, layout="7")
    icon_pixel_witness(image, changed)
    require_rgb_patch(image, (798,131,811,144), ICON_RED)
    actual = normalized(recognize(image, box=(155,632,880,659), layout="7"))
    if actual != normalized(status):
        raise RuntimeError(f"Expected Pixel Editor status {status!r}: {actual}")
    revert = locate_text(image, "Revert", exact=True, min_top=0,
        box=(648,665,750,700), layout="7")
    save = locate_text(image, "Save", exact=True, min_top=0,
        box=(762,665,879,700), layout="7")
    return revert, save


def open_finder_icon_editor(changed, prefix):
    types = wait_for_finder_catalog()
    double_click(*find_finder_text_type(types, "Finder", "ICON"))
    move_pointer(width-64, height//2)
    wait_for_recognized(prefix+"-entries", lambda image: self_list_header(image, "ICON"))
    double_click(*find_system_color_row(prefix, FINDER_ICON_KEY, FINDER_ICON_ID,
        kind="ICON", detail_prefix="48x48rgbaartworkid"))
    move_pointer(width-64, height//2)
    return wait_for_recognized(prefix+"-editor", lambda image:
        finder_icon_editor(image, changed, "trash-empty | 48 x 48 RGBA | paint with mouse"))


def paint_finder_icon():
    # Palette swatch 3 is witnessed in the dedicated editor before input.
    click(803,137)
    for x,y in ICON_CELLS:
        click(161+x*8+4, 101+y*8+4)
    move_pointer(width-64,height//2)


def verify_finder_icon_write():
    prefix = "resedit-finder-icon"
    resedit_stage("open exact Finder ICON and stock artwork editor")
    open_finder_icon_editor(False, prefix+"-original")
    resedit_stage("paint and attempt native ICON Save while locked")
    paint_finder_icon()
    changed = "Pixel artwork changed — Save to write."
    reloaded = "Reloaded saved artwork."
    revert, save = wait_for_recognized(prefix+"-locked-typed",
        lambda image: finder_icon_editor(image, True, changed))
    click(*save)
    move_pointer(width-64,height//2)
    resedit_stage("verify locked ICON denial and original readback")
    ok = wait_for_recognized(prefix+"-denied",
        lambda image: color_lock_alert(image, center=520))
    click(*ok)
    move_pointer(width-64,height//2)
    revert, _ = wait_for_recognized(prefix+"-denied-editor",
        lambda image: finder_icon_editor(image, True, changed))
    click(*revert)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-unchanged",
        lambda image: finder_icon_editor(image, False, reloaded))
    owner_unlock(raise_inspector=False)
    # The owner folder obscures the left canvas; the exposed Save
    # button and palette swatch uniquely witness the underlying editor.
    frame = output / "resedit-finder-unlocked-folder.ppm"
    locate_text(frame, "Save", exact=True, min_top=0, box=(762,665,879,700), layout="7")
    require_rgb_patch(frame, (798,131,811,144), ICON_RED)
    click(850,600)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-unlocked",
        lambda image: finder_icon_editor(image, False, reloaded))
    resedit_stage("paint and Save native ICON after Owner unlock")
    paint_finder_icon()
    revert, save = wait_for_recognized(prefix+"-owner-typed",
        lambda image: finder_icon_editor(image, True, changed))
    click(*save)
    move_pointer(width-64,height//2)
    resedit_stage("verify saved artwork and Revert readback")
    revert, _ = wait_for_recognized(prefix+"-saved",
        lambda image: finder_icon_editor(image, True,
            "Artwork saved. Restart the edited application."))
    click(*revert)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-readback",
        lambda image: finder_icon_editor(image, True, reloaded))
    resedit_stage("Finder ICON artwork saved and reloaded")


FINDER_MENU_KEY = "menu.view"
FINDER_MENU_ID = "1e29e935"
FINDER_MENU_STOCK = ("view_icons", "view_list", "arrange_name", "arrange_kind", "clean_up")
FINDER_MENU_CHANGED = ("view_list", "view_icons", "arrange_name", "arrange_kind", "clean_up")


def native_finder_view_menu(image, changed):
    # Actual stock menu geometry observed in run 53173082564:
    # View dropdown begins at x162,y24; its first two rows have 20px pitch.
    labels = ("as List", "as Icons") if changed else ("as Icons", "as List")
    rows = tuple(zip(labels, ((170, 25, 289, 43), (170, 45, 289, 64))))
    rows += (("Arrange by Name", (170, 75, 291, 94)),
             ("Arrange by Kind", (170, 95, 291, 114)),
             ("Clean Up", (170, 115, 291, 133)))
    for name, box in rows:
        if normalized(recognize(image, box=box, layout="7")) != normalized(name):
            raise RuntimeError(f"Expected native View menu row: {name}")
    return locate_text(image, "as List", exact=True, min_top=0,
        box=rows[0 if changed else 1][1], layout="7")


def require_menu_label(image, expected, box):
    # Tight crops avoid decorations and button borders. Both resamplings
    # must still match the entire normalized text, not a partial token.
    witnesses = []
    for method in (Image.Resampling.BICUBIC, Image.Resampling.NEAREST):
        witness = normalized(recognize(image, box=box, layout="7", resample=method))
        witnesses.append(witness)
        if witness == normalized(expected):
            return
    raise RuntimeError(f"Expected menu label {expected!r}: {witnesses}")


MENU_DOWN_BOX = (695, 302, 731, 318)
MENU_REVERT_BOX = (580, 562, 624, 580)
MENU_SAVE_BOX = (695, 562, 732, 580)


def finder_menu_editor(image, changed, saved=False):
    if normalized(recognize(image, box=(78, 0, 268, 25), layout="7")) != "file":
        raise RuntimeError("ResEdit is not active")
    # Actual guest frame from run 53187790732. The title's right edge
    # precedes other windows/chrome, and the list uses a 21px row pitch.
    require_menu_label(image, "menu.view Menu Editor", (205, 91, 365, 107))
    tokens = FINDER_MENU_CHANGED if changed else FINDER_MENU_STOCK
    rows = tokens[:2] + ("separator",) + tokens[2:]
    for i, token in enumerate(rows):
        require_menu_label(image, token, (195, 150 + 21*i, 535, 171 + 21*i))
    # There are exactly six visual rows (including the separator); the
    # remaining list area must not contain additional command text.
    with Image.open(image) as source:
        blank = source.convert("RGB").crop((195, 279, 535, 537))
        if blank.getextrema() != ((255,255), (255,255), (255,255)):
            raise RuntimeError("Unexpected extra menu editor rows")
    expected = "Saved. Restart the application to reload" if saved else "Command IDs retain their actions"
    require_menu_label(image, expected, (193, 594, 760, 619))
    require_menu_label(image, "Down", MENU_DOWN_BOX)
    require_menu_label(image, "Revert", MENU_REVERT_BOX)
    require_menu_label(image, "Save", MENU_SAVE_BOX)
    return (227,160), (713,310), (602,570), (713,570)


def open_finder_menu_editor(changed, prefix):
    types = wait_for_finder_catalog()
    double_click(*find_finder_text_type(types, "Finder", "MENU"))
    move_pointer(width-64, height//2)
    wait_for_recognized(prefix+"-entries", lambda image: self_list_header(image, "MENU"))
    double_click(*find_system_color_row(prefix, FINDER_MENU_KEY, FINDER_MENU_ID, kind="MENU"))
    move_pointer(width-64, height//2)
    return wait_for_recognized(prefix+"-editor", lambda image: finder_menu_editor(image, changed))


def verify_finder_menu_write():
    prefix = "resedit-finder-menu"
    resedit_stage("open exact Finder View MENU and stable ID")
    first, down, revert, save = open_finder_menu_editor(False, prefix+"-original")
    resedit_stage("reorder native IDs and attempt Save while locked")
    click(*first)
    click(*down)
    move_pointer(width-64, height//2)
    _, _, _, save = wait_for_recognized(prefix+"-locked-typed", lambda image: finder_menu_editor(image, True))
    click(*save)
    move_pointer(width-64, height//2)
    ok = wait_for_recognized(prefix+"-denied", lambda image: color_lock_alert(image, center=480))
    click(*ok)
    move_pointer(width-64, height//2)
    _, _, revert, _ = wait_for_recognized(prefix+"-denied-editor", lambda image: finder_menu_editor(image, True))
    click(*revert)
    move_pointer(width-64, height//2)
    wait_for_recognized(prefix+"-unchanged", lambda image: finder_menu_editor(image, False))
    owner_unlock(raise_inspector=False)
    frame = output / "resedit-finder-unlocked-folder.ppm"
    # Only raise the editor when its own exposed controls establish it.
    require_menu_label(frame, "Down", MENU_DOWN_BOX)
    require_menu_label(frame, "Save", MENU_SAVE_BOX)
    click(740, 520)
    move_pointer(width-64, height//2)
    first, down, _, _ = wait_for_recognized(prefix+"-unlocked", lambda image: finder_menu_editor(image, False))
    click(*first)
    click(*down)
    move_pointer(width-64, height//2)
    _, _, _, save = wait_for_recognized(prefix+"-owner-typed", lambda image: finder_menu_editor(image, True))
    click(*save)
    move_pointer(width-64, height//2)
    _, _, revert, _ = wait_for_recognized(prefix+"-saved", lambda image: finder_menu_editor(image, True, saved=True))
    click(*revert)
    move_pointer(width-64, height//2)
    wait_for_recognized(prefix+"-readback", lambda image: finder_menu_editor(image, True))
    resedit_stage("Finder View menu order saved and reloaded, command identities retained")


def test_native_finder_menu_frame():
    import tempfile
    fixture = Path(__file__).resolve().parent / "fixtures/native-finder-view-menu.png"
    native_finder_view_menu(fixture, False)
    try:
        native_finder_view_menu(fixture, True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Stock order accepted as changed")
    # Lossless transplant of the two real native menu rows: replay exactly
    # the changed order, not a fabricated full guest success.
    with tempfile.TemporaryDirectory() as temporary, Image.open(fixture) as original:
        edited = original.copy()
        edited.paste(original.crop((170,45,289,64)), (170,25))
        edited.paste(original.crop((170,25,289,43)), (170,45))
        probe = Path(temporary) / "menu-reordered.png"
        edited.save(probe)
        native_finder_view_menu(probe, True)
        try:
            native_finder_view_menu(probe, False)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Changed order accepted as stock")
    editor = fixture.with_name("native-finder-menu-editor.png")
    finder_menu_editor(editor, False)
    try:
        finder_menu_editor(editor, True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Stock editor accepted as reordered")
    with tempfile.TemporaryDirectory() as temporary, Image.open(editor) as original:
        edited = original.copy()
        edited.paste(original.crop((195,171,535,192)), (195,150))
        edited.paste(original.crop((195,150,535,171)), (195,171))
        probe = Path(temporary) / "editor-reordered.png"
        edited.save(probe)
        finder_menu_editor(probe, True)
        try:
            finder_menu_editor(probe, False)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Reordered editor accepted as stock")
        # Preserve the six exact row witnesses and deliberately inject
        # a seventh row. Recognition must reject an extra command.
        edited.paste(original.crop((195,255,535,276)), (195,290))
        edited.save(probe)
        try:
            finder_menu_editor(probe, True)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Extra command row accepted")
    # Actual clean-boot frames from exact green run 53202449622 replace
    # reliance on the synthetic positives alone.
    actual_menu = fixture.with_name("native-finder-view-menu-changed.png")
    actual_editor = fixture.with_name("native-finder-menu-editor-changed.png")
    native_finder_view_menu(actual_menu, True)
    finder_menu_editor(actual_editor, True)
    for frame, verifier in ((actual_menu, native_finder_view_menu),
                            (actual_editor, finder_menu_editor)):
        try:
            verifier(frame, False)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Actual cold-boot changed menu accepted as stock")
    print("Native Finder View menu and editor order replay: PASS")


if sys.argv[1:] == ["--test-native-finder-menu-frame"]:
    test_native_finder_menu_frame()
    raise SystemExit(0)


def native_system_about_color(image, expected):
    # Verify the native unchanged About title and independent body
    # witnesses, then test uniform paper pixels in separated regions.
    locate_text(image, "About OSTen", min_top=0, exact=True,
        box=(162, 58, 300, 78), layout="7")
    for label, box in (
            ("Developer Preview", (430, 99, 690, 120)),
            ("Native OSTen desktop", (430, 139, 600, 160))):
        witnesses = [normalized(recognize(image, box=box, layout="7",
            resample=method)) for method in
            (Image.Resampling.BICUBIC, Image.Resampling.NEAREST)]
        if normalized(label) not in witnesses:
            raise RuntimeError(f"Expected native About body {label!r}: {witnesses}")
    for patch in ((650, 85, 710, 100), (650, 160, 710, 170), (150, 84, 162, 99)):
        require_rgb_patch(image, patch, expected)
    return True


SYSTEM_LAYOUT_KEY = "about.controls"
SYSTEM_LAYOUT_ID = "d6e04b19"
SYSTEM_LAYOUT_SHIFT = 12
LAYOUT_EDITOR_TITLE = "about.controls Dialog Layout Editor"
LAYOUT_EDITOR_READY = "Control frames loaded from the application's resources"
LAYOUT_EDITOR_SAVED = "Layout saved. Restart the application to reload"


def native_system_memory_meters(image, changed, memory_inset=1):
    # The ratios vary with live RAM and app use. Assert the stable stock
    # frame, interior inset, continuous fill, and exact row translation,
    # never a fixed amount of installed or resident memory.
    dx = SYSTEM_LAYOUT_SHIFT if changed else 0
    ink, accent, paper = (155,155,155), (74,113,167), (255,255,255)
    with Image.open(image) as source:
        pixels = source.convert("RGB")
        for l,t,r,b,inset in ((165,292,705,310,memory_inset),(506+dx,387,594+dx,398,1)):
            require_rgb_patch(image,(l,t,r+1,t+1),ink)
            require_rgb_patch(image,(l,b,r+1,b+1),ink)
            require_rgb_patch(image,(l,t+1,l+1,b),ink)
            require_rgb_patch(image,(r,t+1,r+1,b),ink)
            first = [pixels.getpixel((x,t+inset)) for x in range(l+1,r)]
            if accent not in first or any(c not in (accent,paper) for c in first):
                raise RuntimeError("Missing native memory meter fill")
            if first != sorted(first, key=lambda c: c == paper):
                raise RuntimeError("Non-contiguous native memory meter fill")
            for y in range(t+1,b):
                expected = first if t+inset <= y <= b-inset else [paper]*(r-l-1)
                if [pixels.getpixel((x,y)) for x in range(l+1,r)] != expected:
                    raise RuntimeError("Memory meter fill has changed vertical inset")
    return True


def native_system_about_layout(image, changed, memory_inset=1):
    # The source window remains stock. Its app list is moved +12px in
    # X only; check independently both left/right borders, the white
    # interior, old/new exterior, unchanged header and the actual list.
    native_system_about_color(image, SYSTEM_COLOR_DEFAULT)
    native_system_memory_meters(image, changed, memory_inset)
    require_menu_label(image, "Running Applications", (164, 344, 310, 364))
    dx = SYSTEM_LAYOUT_SHIFT if changed else 0
    for top in (399, 519, 568):
        require_rgb_patch(image, (162+dx, top, 163+dx, top+5), (200,200,200))
        require_rgb_patch(image, (163+dx, top, 164+dx, top+5), (152,152,152))
        require_rgb_patch(image, (165+dx, top, 171+dx, top+5), (255,255,255))
        require_rgb_patch(image, (702+dx, top, 703+dx, top+5), (152,152,152))
        require_rgb_patch(image, (704+dx, top, 707+dx, top+5), SYSTEM_COLOR_DEFAULT)
    require_rgb_patch(image, (163+dx, 375, 700+dx, 376), (152,152,152))
    require_rgb_patch(image, (164+dx, 578, 700+dx, 579), (152,152,152))
    if changed:
        require_rgb_patch(image, (162, 398, 170, 405), SYSTEM_COLOR_DEFAULT)
    else:
        require_rgb_patch(image, (710, 398, 718, 405), SYSTEM_COLOR_DEFAULT)
    # The list still contains its live native application rows, not a
    # rectangle of white paint. Finder is alphabetically sorted below
    # app_server, debug_server and Deskbar in all accepted stock boots.
    locate_text(image, "Finder", exact=True, min_top=0,
        box=(171+dx, 480, 270+dx, 506), layout="7")
    return True


def layout_editor_title(content):
    if normalized(content) == normalized(LAYOUT_EDITOR_TITLE):
        return True
    # Haiku title tabs may end in an actual ellipsis when clipped. Require
    # the complete key and a literal prefix of the dedicated editor suffix.
    return content.strip().endswith(("...", "…")) and normalized(content) in (
        normalized(SYSTEM_LAYOUT_KEY + " Dialog Layout Editor"[:length])
        for length in range(1, len(" Dialog Layout Editor")))


def system_layout_editor(image, changed, selected=False, saved=False):
    if normalized(recognize(image, box=(78,0,268,25), layout="7")) != "file":
        raise RuntimeError("ResEdit is not active")
    # Actual editor frame in run 53216102047. Complete key and visible
    # truncated suffix occupy x134..318 (excluding the title icons).
    titles = []
    for title_box in ((134,50,318,66), (132,49,320,67)):
        for method in (Image.Resampling.BICUBIC, Image.Resampling.NEAREST):
            title = recognize(image, box=title_box, layout="7", resample=method)
            titles.append(title.strip())
            if layout_editor_title(title):
                break
        if layout_editor_title(title):
            break
    else:
        raise RuntimeError(f"Wrong Dialog Layout Editor title: {titles!r}")
    require_menu_label(image, "Drag a control to move it; drag its lower-right handle to resize",
        (136,80,853,108))
    require_menu_label(image, "Control ID", (881, 124, 979, 159))
    require_menu_label(image, "Window frame", (881,472,980,507))
    # BWindow origin 120,70; canvas at 14,42; preview origin 20,20.
    # apps frame 19,296,542,497. Bottom is clipped by the canvas,
    # but both vertical borders and the top edge are visible.
    dx = SYSTEM_LAYOUT_SHIFT if changed else 0
    left, right, top = 173+dx, 696+dx, 428
    outline=(80,90,103)
    fill=(191,220,250) if selected else (234,234,232)
    require_rgb_patch(image, (left,top+30,left+1,top+85), outline)
    require_rgb_patch(image, (right,top+30,right+1,top+85), outline)
    require_rgb_patch(image, (left+25,top,right-25,top+1), outline)
    require_rgb_patch(image, (left+25,top+31,left+85,top+60), fill)
    require_rgb_patch(image, (left-7,top+30,left-4,top+70), (252,252,251))
    require_menu_label(image,"apps",(left+4,top+4,left+75,top+23))
    status = "apps" if selected else (LAYOUT_EDITOR_SAVED if saved else LAYOUT_EDITOR_READY)
    require_menu_label(image, status, (136,570,598,614))
    require_menu_label(image,"Revert",(648,580,694,598))
    require_menu_label(image,"Save",(777,580,814,598))
    return (670,589),(794,589)


def system_layout_navigation_controls(image):
    # Actual expanded dialog in run 53228983846. Both new viewport
    # controls and both selection controls are visible and native.
    for label, box in (
            ("Control frame", (881,517,979,552)),
            ("Fit Layout", (917,568,1009,589)),
            ("Actual Size", (1091,568,1184,589)),
            ("Previous Control", (907,611,1018,632)),
            ("Next Control", (1091,612,1184,631))):
        require_menu_label(image,label,box)


def system_layout_logical_frame(image, expected):
    # Read the complete comma-separated numbers, not merely normalized
    # digits: distinct boundaries can yield the same digit sequence.
    observed = []
    for method in (Image.Resampling.BICUBIC, Image.Resampling.NEAREST):
        value = recognize(image, box=(985,518,1218,541), layout="7",
            resample=method).strip()
        observed.append(value)
        if value == expected:
            return
    raise RuntimeError(f"Expected exact logical frame {expected!r}: {observed!r}")


def system_layout_finder_activation(image, changed=False):
    # The expanded editor obscures the top-right disk icon at (1224,75).
    # Click a witnessed bare desktop patch outside its window, the Trash
    # hit area (bottom-98..bottom-20), and the Desktop FolderView child.
    # DesktopView::MouseDown explicitly activates Finder. The actual menu
    # and subsequently unlocked System Folder must still be witnessed.
    system_layout_editor(image,changed)
    system_layout_navigation_controls(image)
    require_rgb_patch(image,(1251,785,1270,798),(54,104,150))
    return (1260,790)


def require_near_line(image, expected, candidates):
    verified=[]
    for box in candidates:
        try:
            require_rgb_patch(image, box, expected)
            verified.append(box)
        except RuntimeError:
            pass
    if len(verified) != 1:
        raise RuntimeError(f"Expected one fitted outline line from {candidates}, got {verified}")


def system_layout_fitted_editor(image, selected=False, moved=False):
    # Actual stock canvas origin 134,112 + 20 margin; fit scale 411/559.
    # About window height 559 no longer clips its bottom outline. The apps
    # frame was previously moved +12 logical pixels through native drag.
    require_menu_label(image,"Fit Layout",(925,569,1000,588))
    require_menu_label(image,"Actual Size",(1095,569,1181,588))
    require_menu_label(image,"Next Control",(1091,612,1184,631))
    require_rgb_patch(image,(190,132,550,133),(42,68,99))
    require_near_line(image,(42,68,99),[(200,y,530,y+1) for y in (542,543,544)])
    require_near_line(image,(42,68,99),[(x,180,x+1,520) for x in (579,580,581)])
    require_rgb_patch(image,(733,430,740,450),(252,252,251))
    dx = 9 if moved else 0
    require_near_line(image,(80,90,103),[(x+dx,390,x+dx+1,470)
        for x in (176,177,178)])
    require_near_line(image,(80,90,103),[(200,y,520,y+1) for y in (496,497,498)])
    if moved:
        # Old outline has returned to the window paper; the scaled
        # nine-pixel movement is not a nine-logical-pixel edit.
        require_rgb_patch(image,(176,390,180,410),(252,252,251))
    require_rgb_patch(image,(205,470,250,485),
        (191,220,250) if selected else (234,234,232))
    require_menu_label(image,"Control frame",(881,517,979,552))
    if selected:
        require_menu_label(image,"apps",(986,126,1080,148))
        system_layout_logical_frame(image,
            "43,296,566,497" if moved else "31,296,554,497")
    return True


def verify_system_layout_viewport_after_boot():
    # Run only AFTER persisted native drag and stable-ID reopen; the fit
    # feature never changes the resource or depends on a synthetic frame.
    prefix="resedit-system-layout"
    frame=output/(prefix+"-after-boot-editor.ppm")
    require_menu_label(frame,"Fit Layout",(925,569,1000,588))
    click(963,579)
    move_pointer(width-64,height//2)
    resedit_stage("verify fitted layout exposes previously clipped window and control bottom")
    wait_for_recognized(prefix+"-fit",lambda image:system_layout_fitted_editor(image))
    click(1137,621)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-fit-selected",lambda image:system_layout_fitted_editor(image,True))
    # At 411/559 scale, 9 physical pixels must move exactly 12
    # logical pixels. Test a real pointer drag and discard it afterwards.
    resedit_stage("verify fitted drag converts physical pixels into logical geometry")
    move_pointer(300,470)
    command('input-send-event', {'events':[
        {'type':'btn','data':{'down':True,'button':'left'}}]})
    time.sleep(.3)
    move_pointer(309,470)
    time.sleep(.4)
    command('input-send-event', {'events':[
        {'type':'btn','data':{'down':False,'button':'left'}}]})
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-fit-dragged",
        lambda image:system_layout_fitted_editor(image,True,moved=True))
    click(670,589)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-fit-reverted",system_layout_fitted_editor)
    click(1137,621)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-fit-reselected",
        lambda image:system_layout_fitted_editor(image,True))
    click(1137,579)
    move_pointer(width-64,height//2)
    frame=output/(prefix+"-actual-selected.ppm")
    wait_for_recognized(prefix+"-actual-selected",
        lambda image:system_layout_editor(image,True,selected=True))
    system_layout_logical_frame(frame,"31,296,554,497")
    resedit_stage("Native fitted viewport and selection cycle verified without changing saved DLOG geometry")


def drag_layout_control():
    # Press within the validated control fill, away from its resize handle.
    # Use real QMP motion with the button held rather than typing a raw
    # manifest replacement. The preview must exhibit the exact translated
    # edges before Save is clicked.
    move_pointer(300,470)
    command('input-send-event', {'events':[
        {'type':'btn','data':{'down':True,'button':'left'}}]})
    time.sleep(.3)
    move_pointer(300+SYSTEM_LAYOUT_SHIFT,470)
    time.sleep(.4)
    command('input-send-event', {'events':[
        {'type':'btn','data':{'down':False,'button':'left'}}]})
    move_pointer(width-64,height//2)
    time.sleep(.6)


def open_system_layout_editor(changed,prefix):
    types=wait_for_recognized(prefix+"-types",
        lambda image: finder_catalog_geometry(image,"System") and image)
    double_click(*find_finder_text_type(types,"System","DLOG"))
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-entries",lambda image:self_list_header(image,"DLOG"))
    double_click(*find_system_color_row(prefix,SYSTEM_LAYOUT_KEY,SYSTEM_LAYOUT_ID,kind="DLOG"))
    move_pointer(width-64,height//2)
    resedit_stage("verify native About layout editor and exact apps control frame")
    return wait_for_recognized(prefix+"-editor",lambda image:system_layout_editor(image,changed))


SYSTEM_NUMBER_KEY = "about.memory_bar.fill_inset_y"
SYSTEM_NUMBER_ID = "82d29693"
SYSTEM_NUMBER_DEFAULT = "1"
SYSTEM_NUMBER_CHANGED = "5"


def system_number_editor(image, value, status=None):
    # The property inspector is the same as INFO/TEXT, but the selected
    # entry came from the exact NUMB list and stable identifier.
    errors = []
    for resample in (Image.Resampling.BICUBIC, Image.Resampling.NEAREST):
        try:
            result = finder_rename_editor(image, value, "System",
                SYSTEM_NUMBER_KEY, value_resample=resample, exact_value=True,
                key_resample=resample)
            break
        except RuntimeError as error:
            errors.append(str(error))
    else:
        raise RuntimeError("; ".join(errors))
    if status is not None:
        actual = normalized(recognize(image, box=(83,654,1013,679), layout="7"))
        if actual != normalized(status):
            raise RuntimeError(f"Unexpected native numeric inspector status: {actual}")
    return result


def open_system_number_inspector(value, prefix):
    types = wait_for_recognized(prefix+"-types",
        lambda image: finder_catalog_geometry(image,"System") and image)
    double_click(*find_finder_text_type(types,"System","NUMB"))
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-entries",lambda image:self_list_header(image,"NUMB"))
    double_click(*find_system_color_row(prefix,SYSTEM_NUMBER_KEY,SYSTEM_NUMBER_ID,kind="NUMB"))
    move_pointer(width-64,height//2)
    return wait_for_recognized(prefix+"-editor",lambda image:system_number_editor(image,value))


def type_system_number(value, prefix):
    click(600,196)
    key("alt-a")
    for digit in value:
        key(digit)
    move_pointer(width-64,height//2)
    return wait_for_recognized(prefix,lambda image:system_number_editor(image,value))


def verify_system_number_write():
    prefix="resedit-system-number"
    resedit_stage("open native physical memory inset NUMB")
    open_system_number_inspector(SYSTEM_NUMBER_DEFAULT,prefix+"-original")
    _,save=type_system_number(SYSTEM_NUMBER_CHANGED,prefix+"-locked-typed")
    click(*save)
    move_pointer(width-64,height//2)
    title,_=wait_for_recognized(prefix+"-denied",lambda image:system_number_editor(
        image,SYSTEM_NUMBER_CHANGED,"Unlock the System Folder in Finder's Special menu first."))
    # Close the unsaved inspector and reopen the exact row before unlocking.
    click(76,title[1])
    move_pointer(width-64,height//2)
    def number_row(image):
        self_list_header(image,"NUMB")
        return self_visible_row(image,SYSTEM_NUMBER_KEY,SYSTEM_NUMBER_ID,kind="NUMB")
    xy=wait_for_recognized(prefix+"-unchanged-list",number_row)
    double_click(*xy)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-unchanged",lambda image:
        system_number_editor(image,SYSTEM_NUMBER_DEFAULT))
    owner_unlock()
    wait_for_recognized(prefix+"-unlocked",lambda image:
        system_number_editor(image,SYSTEM_NUMBER_DEFAULT))
    _,save=type_system_number(SYSTEM_NUMBER_CHANGED,prefix+"-owner-typed")
    click(*save)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-saved",lambda image:system_number_editor(
        image,SYSTEM_NUMBER_CHANGED,"Saved. Restart the edited app."))
    resedit_stage("native System NUMB saved; require cold boot readback")


def test_native_system_number_frame():
    # The real stock About frame provides all unchanged geometry. Transplant
    # only the expected paper bands (not a claimed guest-edited frame).
    import tempfile
    fixture=Path(__file__).with_name("fixtures")/"system-color-stock-53145022636.png"
    native_system_about_layout(fixture,False,1)
    actual_list = fixture.with_name("system-number-list-53330869597.png")
    self_list_header(actual_list,"NUMB")
    for wrong_kind in ("COLR","DLOG"):
        try:
            self_list_header(actual_list,wrong_kind)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Wrong resource type passed")
    with tempfile.TemporaryDirectory() as directory, Image.open(fixture) as original:
        changed=original.convert("RGB")
        for y in list(range(293,297))+list(range(306,310)):
            for x in range(166,705):
                changed.putpixel((x,y),(255,255,255))
        path=Path(directory)/"number.png"
        changed.save(path)
        native_system_about_layout(path,False,5)
        for frame,inset in ((fixture,5),(path,1)):
            try:
                native_system_about_layout(frame,False,inset)
            except RuntimeError:
                pass
            else:
                raise AssertionError("Wrong physical meter inset passed")
        changed.putpixel((167,293),(74,113,167))
        changed.save(path)
        try:
            native_system_about_layout(path,False,5)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Out-of-band fill passed")
    print("Native System NUMB meter replay: PASS")


if sys.argv[1:]==["--test-native-system-number-frame"]:
    test_native_system_number_frame()
    raise SystemExit(0)


def verify_system_layout_write():
    prefix="resedit-system-layout"
    open_system_layout_editor(False,prefix+"-original")
    resedit_stage("drag native apps list and attempt Save while locked")
    drag_layout_control()
    _,save=wait_for_recognized(prefix+"-locked-typed",
        lambda image:system_layout_editor(image,True,selected=True))
    frame=output/(prefix+"-locked-typed.ppm")
    system_layout_navigation_controls(frame)
    system_layout_logical_frame(frame,"31,296,554,497")
    click(*save)
    move_pointer(width-64,height//2)
    ok=wait_for_recognized(prefix+"-denied",lambda image:color_lock_alert(image,center=692))
    click(*ok)
    move_pointer(width-64,height//2)
    revert,_=wait_for_recognized(prefix+"-denied-editor",
        lambda image:system_layout_editor(image,True,selected=True))
    click(*revert)
    move_pointer(width-64,height//2)
    activation=wait_for_recognized(prefix+"-unchanged",system_layout_finder_activation)
    owner_unlock(raise_inspector=False,finder_activation=activation)
    frame=output/"resedit-finder-unlocked-folder.ppm"
    require_menu_label(frame,"Save",(777,580,814,598))
    require_menu_label(frame,"Revert",(648,580,694,598))
    click(1180,540)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-unlocked",lambda image:system_layout_editor(image,False))
    resedit_stage("move native apps control and publish after intentional Owner unlock")
    drag_layout_control()
    _,save=wait_for_recognized(prefix+"-owner-typed",
        lambda image:system_layout_editor(image,True,selected=True))
    click(*save)
    move_pointer(width-64,height//2)
    revert,_=wait_for_recognized(prefix+"-saved",
        lambda image:system_layout_editor(image,True,saved=True))
    click(*revert)
    move_pointer(width-64,height//2)
    wait_for_recognized(prefix+"-readback",lambda image:system_layout_editor(image,True))
    resedit_stage("DLOG changed apps geometry persisted in installed manifest")


def test_native_system_layout_frame():
    import tempfile
    fixture=Path(__file__).resolve().parent/"fixtures/system-color-stock-53145022636.png"
    native_system_about_layout(fixture,False)
    try:
        native_system_about_layout(fixture,True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Stock geometry accepted as changed")
    # Replay a translation of only the real list's rectangle. This is a
    # recognition test and is not a native GUI or persisted change claim.
    with tempfile.TemporaryDirectory() as d,Image.open(fixture) as original:
        malformed=original.copy()
        # One altered row's top fill pixel must not pass as stock.
        malformed.putpixel((507,388),(255,255,255))
        negative=Path(d)/"meter-gap.png"
        malformed.save(negative)
        try:
            native_system_memory_meters(negative,False)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Altered meter inset accepted as stock")
        probe=Path(d)/"layout-shift.png"
        shifted=original.copy()
        shifted.paste(SYSTEM_COLOR_DEFAULT,(162,374,704,580))
        shifted.paste(original.crop((162,374,704,580)),(162+SYSTEM_LAYOUT_SHIFT,374))
        shifted.save(probe)
        native_system_about_layout(probe,True)
        try:
            native_system_about_layout(probe,False)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Shifted app list accepted as stock")
    editor = fixture.with_name("native-system-layout-editor.png")
    system_layout_editor(editor,False)
    try:
        system_layout_editor(editor,True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Stock native layout editor accepted as translated")
    # Actual native drag/revert from the expanded editor. The selected
    # logical frame and precise activation patch were captured, not drawn.
    reverted=fixture.with_name("native-system-layout-owner-reverted.png")
    dragged=fixture.with_name("native-system-layout-locked-drag.png")
    readback=fixture.with_name("native-system-layout-owner-readback.png")
    assert system_layout_finder_activation(reverted)==(1260,790)
    assert system_layout_finder_activation(readback,True)==(1260,790)
    system_layout_editor(dragged,True,selected=True)
    system_layout_navigation_controls(dragged)
    system_layout_logical_frame(dragged,"31,296,554,497")
    for image, validator in ((dragged,system_layout_finder_activation),
            (reverted,lambda f:system_layout_finder_activation(f,True)),
            (readback,system_layout_finder_activation),
            (dragged,lambda f:system_layout_logical_frame(f,"3,1296,554,497"))):
        try:
            validator(image)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Wrong editor activation/frame accepted")
    with tempfile.TemporaryDirectory() as d,Image.open(reverted) as source:
        covered=Path(d)/"covered-desktop.png"
        source.paste((239,239,236),(1251,785,1270,798))
        source.save(covered)
        try:
            system_layout_finder_activation(covered)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Covered desktop accepted for Finder activation")
    # Independent actual cold boot from exact successful attempt of
    # 53254249364; no synthetic translation or fitted rendering.
    actual_about=fixture.with_name("native-system-layout-shifted-about.png")
    fitted=fixture.with_name("native-system-layout-fit.png")
    fitted_selected=fixture.with_name("native-system-layout-fit-selected.png")
    actual_selected=fixture.with_name("native-system-layout-actual-selected.png")
    native_system_about_layout(actual_about,True)
    system_layout_fitted_editor(fitted)
    system_layout_fitted_editor(fitted_selected,True)
    system_layout_editor(actual_selected,True,selected=True)
    system_layout_logical_frame(actual_selected,"31,296,554,497")
    for image,validator in (
            (actual_about,lambda f:native_system_about_layout(f,False)),
            (fitted,lambda f:system_layout_fitted_editor(f,True)),
            (fitted_selected,system_layout_fitted_editor),
            (actual_selected,lambda f:system_layout_fitted_editor(f,True)),
            (fitted_selected,lambda f:system_layout_fitted_editor(f,True,moved=True))):
        try:
            validator(image)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Wrong actual viewport or geometry accepted")
    print("Native About layout geometry, expanded editor activation and fitted viewport replay: PASS")


if sys.argv[1:]==["--test-native-system-layout-frame"]:
    test_native_system_layout_frame()
    raise SystemExit(0)


SYSTEM_MENU_ROWS = (
    ("About OSTen...", (5, 25, 115, 45)),
    ("Restart...", (5, 53, 115, 74)),
    ("Shut Down...", (5, 74, 115, 93)),
)


def native_system_menu_command(image, requested):
    # The menu is only 118 pixels wide. Whole-window OCR can merge menu
    # labels with the background Finder title and omit About or Restart.
    # Require all three exact menu rows, then locate only the requested
    # command in its own row. Never accept background text or blind clicks.
    target = None
    for label, box in SYSTEM_MENU_ROWS:
        observed = recognize(image, box=box, layout="7")
        if normalized(observed) != normalized(label):
            raise RuntimeError(f"Expected native System menu row {label!r}: {observed.strip()!r}")
        if label == requested:
            target = box
    if target is None:
        raise RuntimeError(f"Unknown native System command {requested!r}")
    return locate_text(image, requested, exact=True, min_top=target[1],
        max_top=target[3], box=target, layout="7")


def verify_native_system_about_after_boot(color_expected=None, layout_changed=None, numeric_changed=None):
    resedit_stage('open System About command after independent boot')
    wait_for_recognized('resedit-system-after-boot-root', finder_special)
    click(43, 12)
    xy = wait_for_recognized('resedit-system-about-menu-after-boot',
        lambda image: native_system_menu_command(image, "About OSTen..."))
    click(*xy)
    move_pointer(width - 64, height // 2)
    if numeric_changed is not None:
        resedit_stage("verify actual native About physical memory inset, unchanged app meter")
        wait_for_recognized("resedit-system-number-native-"+("after-boot" if numeric_changed else "before-write"),
            lambda image:native_system_about_layout(image,False,5 if numeric_changed else 1))
    elif layout_changed is not None:
        resedit_stage("verify actual native About list geometry and unchanged neighboring labels")
        wait_for_recognized("resedit-system-layout-native-" + ("after-boot" if layout_changed else "before-write"),
            lambda image: native_system_about_layout(image,layout_changed))
    elif color_expected is None:
        resedit_stage('verify actual native About window uses persisted title')
        wait_for_recognized('resedit-system-about-native-after-boot',
            lambda image: native_system_about(image, SYSTEM_ABOUT_PROBE))
    else:
        resedit_stage("verify native About paper RGB and unchanged title")
        wait_for_recognized("resedit-system-color-native-after-boot",
            lambda image: native_system_about_color(image, color_expected))
    # Use the witnessed window tab's close box, then re-activate Finder.
    click(149, 68)
    double_click(width - 56, 75)
    move_pointer(width - 64, height // 2)
    wait_for_recognized('resedit-system-boot-applications', boot_volume_applications)
    resedit_stage('native System About title verified; reopen installed resource')


def verify_finder_context_label(expected, prefix, root=None):
    # Open the existing Applications folder's *selection* menu, not the
    # background menu or the separately-resourced main File menu.
    if root is None:
        root = output / 'finder.ppm'
    finder_special(root)
    xy = locate_text(root, 'Applications', exact=True,
        min_top=55, max_top=400, box=(55, 60, 520, 402))
    click(*xy, button='right')
    move_pointer(width - 64, height // 2)
    def context_menu(image):
        area = (max(0, xy[0] - 8), max(25, xy[1] - 8),
            min(width, xy[0] + 250), min(height, xy[1] + 175))
        text = normalized(recognize(image, box=area))
        for label in ('Open', expected, 'Get Info', 'Move to Trash'):
            if normalized(label) not in text:
                raise RuntimeError(f'Expected selection menu {label!r}: {text}')
        locate_text(image, expected, exact=True, box=area, min_top=25)
        opposite = FINDER_RENAME_PROBE if expected == 'Rename...' else 'Rename...'
        try:
            locate_text(image, opposite, exact=True, box=area, min_top=25)
        except RuntimeError:
            return True
        raise RuntimeError(f'Unexpected opposite label still visible: {opposite}')
    wait_for_recognized(prefix, context_menu)
    key('esc')


def shutdown_after_save(layout_changed=False):
    # Native System menu shutdown, not QMP quit, so the guest unmounts the
    # writable image. Require QEMU's guest-generated shutdown event.
    resedit_stage('request clean native shutdown of disposable VM')
    # The expanded DLOG editor covers the disk icon. Reuse the actual
    # witnessed bare desktop activation that already unlocked Finder,
    # now requiring the saved translated rectangle after Revert.
    if layout_changed:
        activation = wait_for_recognized("resedit-system-layout-before-shutdown",
            lambda image: system_layout_finder_activation(image,True))
        click(*activation)
    else:
        double_click(width - 56, 75)
    move_pointer(width - 64, height // 2)
    wait_for_recognized('resedit-finder-before-shutdown', finder_special)
    click(43, 12)
    xy = wait_for_recognized('resedit-system-power-menu',
        lambda image: native_system_menu_command(image, "Shut Down..."))
    click(*xy)
    xy = wait_for_recognized('resedit-system-shutdown-dialog',
        shutdown_confirmation)
    click(*xy)
    deadline = time.monotonic() + 120
    connection.settimeout(120)
    while time.monotonic() < deadline:
        for event in qmp_events:
            if event.get('event') == 'SHUTDOWN':
                data = event.get('data', {})
                if data.get('guest') is True and data.get('reason') == 'guest-shutdown':
                    (output / 'resedit-guest-shutdown.json').write_text(
                        json.dumps(event) + '\n')
                    resedit_stage('native guest shutdown confirmed by QEMU')
                    return
                raise RuntimeError(f'Unexpected shutdown event: {data}')
        line = stream.readline()
        if not line:
            break
        event = json.loads(line)
        if 'event' in event:
            qmp_events.append(event)
    raise RuntimeError('No guest-generated shutdown event observed')


def wait_for_chooser_target(name, target, required=()):
    # The Open button can be directly under the next window's title tab.
    # Moving the cursor preserves focus and exposes the entire title.
    move_pointer(width - 64, height // 2)
    time.sleep(0.5)
    image = output / f'{name}.ppm'
    for _ in range(6):
        screenshot(name)
        try:
            return locate_chooser_target(image, target, required)
        except RuntimeError as error:
            failure = str(error)
            time.sleep(2)
    recognized = recognize(image)
    (output / f'{name}.txt').write_text(recognized)
    raise RuntimeError(f'{failure}; OCR: {" ".join(recognized.split())[:210]}')


def boot_volume_applications(image):
    # The selected boot-volume icon uses light text on a dark highlight.
    # Sparse full-screen OCR can omit it after the context menu closes.
    finder_special(image)
    if any(native_alert_frames(image)):
        raise RuntimeError("Boot-volume icons are behind a native alert")
    try:
        shutdown_confirmation(image)
    except RuntimeError:
        pass
    else:
        raise RuntimeError('Boot-volume icons are behind the shutdown dialog')
    applications_box = (77, 115, 164, 140)
    for expected, box in (('Applications', applications_box),
            ('System Folder', (172, 115, 255, 140))):
        actual = normalized(recognize(image, box=box, layout='7'))
        if actual != normalized(expected):
            raise RuntimeError(f'Expected boot-volume {expected!r}: {actual}')
    return locate_text(image, 'Applications', exact=True, min_top=115,
        max_top=140, box=applications_box, layout='7')


def open_folder_named(name, source_image):
    x, y = locate_text(source_image, name)
    double_click(x, y)
    return x, y


if sys.argv[1:] == ["--test-color-pixel-witness"]:
    import tempfile
    # Actual truncated title observed on the native editor; keep exact
    # key and suffix checks independent of the RGB/label/status witnesses.
    assert system_color_editor_title("about.color.paper — Color E...")
    assert system_color_editor_title("about.color.paper — Color Editor")
    for rejected_title in ("about.color.ink — Color E...",
            "about.color.paper", "COLR — Resources", "Color Editor",
            "about.color.paper — Color Picker", ""):
        assert not system_color_editor_title(rejected_title)
    with tempfile.TemporaryDirectory() as directory:
        sample = Path(directory) / "sample.png"
        canvas = Image.new("RGB", (1280, 800), SYSTEM_COLOR_PROBE)
        canvas.save(sample)
        require_rgb_patch(sample, (650, 85, 710, 100), SYSTEM_COLOR_PROBE)
        try:
            require_rgb_patch(sample, (650, 85, 710, 100), SYSTEM_COLOR_DEFAULT)
        except RuntimeError:
            pass
        else:
            raise AssertionError("default color accepted as changed")
        canvas.putpixel((680, 90), SYSTEM_COLOR_DEFAULT)
        canvas.save(sample)
        try:
            require_rgb_patch(sample, (650, 85, 710, 100), SYSTEM_COLOR_PROBE)
        except RuntimeError:
            pass
        else:
            raise AssertionError("partial patch accepted as exact RGB")
        # Native alert perimeter extracted from the witnessed window-relative
        # geometry. The same detector still defaults to screen-center alerts.
        from PIL import ImageDraw
        for center in (445, 640):
            alert = Image.new("RGB", (1280, 800), (51, 99, 143))
            draw = ImageDraw.Draw(alert)
            frame = (center - 175, 200, center + 175, 302)
            draw.rectangle(frame, fill=(216, 216, 216), outline=(0, 0, 0))
            alert.putpixel((frame[0] + 1, frame[1] + 1), (255, 255, 255))
            alert.save(sample)
            assert list(native_alert_frames(sample, center=center)) == [frame]
            assert list(native_alert_frames(sample)) == ([frame] if center == 640 else [])
            alert.putpixel((frame[0], 250), (216, 216, 216))
            alert.save(sample)
            assert not list(native_alert_frames(sample, center=center))
    print("Exact System color title, RGB and alert geometry witnesses passed")
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-self-title':
    print(*self_title_entry(Path(sys.argv[2])))
    raise SystemExit(0)


if len(sys.argv) >= 4 and sys.argv[1] == '--probe-resedit-chooser':
    image = Path(sys.argv[2])
    with Image.open(image) as screen:
        width, height = screen.size
    print(*locate_chooser_target(image, sys.argv[3], sys.argv[4:]))
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-finder-catalog':
    image = Path(sys.argv[2])
    with Image.open(image) as screen:
        width, height = screen.size
    x, y, column = finder_catalog_geometry(image)
    print(x, y, *column)
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-system-info-type':
    image = Path(sys.argv[2])
    _, _, column = finder_catalog_geometry(image, 'System')
    print(*locate_text(image, 'INFO', exact=True, box=column, layout='11'))
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-system-saved':
    image = Path(sys.argv[2])
    system_about_status(image, SYSTEM_ABOUT_PROBE, 'Saved. Restart the edited app.')
    print('Verified exact System target, key, saved value and native status')
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-native-system-about':
    image = Path(sys.argv[2])
    native_system_about(image, SYSTEM_ABOUT_PROBE)
    print('Verified native System About title and body')
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-system-about':
    image = Path(sys.argv[2])
    print(*system_about_entry(image))
    raise SystemExit(0)


if len(sys.argv) == 6 and sys.argv[1] == '--probe-resedit-alert':
    image = Path(sys.argv[2])
    print(*alert_buttons(image, sys.argv[3], sys.argv[4], sys.argv[5]))
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-unlocked-folder':
    image = Path(sys.argv[2])
    finder_unlocked_folder(image)
    print('Verified foreground Finder System Folder title and installed objects')
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-finder-rename':
    image = Path(sys.argv[2])
    print(*finder_rename_entry(image))
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-reopen-list':
    result = prepare_finder_reopen_list(Path(sys.argv[2]))
    print('Finder TEXT list already exposed' if result is None
        else f'Finder TEXT list safe raise: {result}')
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-boot-applications':
    print(*boot_volume_applications(Path(sys.argv[2])))
    raise SystemExit(0)


if len(sys.argv) == 3 and sys.argv[1] == '--probe-resedit-shutdown':
    print(*shutdown_confirmation(Path(sys.argv[2])))
    raise SystemExit(0)


def test_native_chooser_frames():
    """Replay real guest screenshots, never count this as a fresh VM run."""
    import tempfile
    from PIL import ImageDraw
    from unittest.mock import patch
    fixtures = Path(__file__).parent / 'fixtures'
    launch = fixtures / 'chooser-launch-53119267446.png'
    reopened = fixtures / 'chooser-reopened-52634784217.png'
    system = fixtures / 'chooser-system-folder-52634784217.png'
    manifest = fixtures / 'chooser-self-manifest-52634784217.png'
    with patch.dict(globals(), {"width": 1280, "height": 800}):
        assert verify_launch_chooser(launch) == launch
        x, y = locate_chooser_target(reopened, 'System Folder', ('Applications',))
        assert 150 <= x <= 250 and 250 <= y <= 320
        _, _, rows = chooser_geometry(system, 'System Folder')
        x, y = locate_chooser_row(system, rows, 'Resources', ('Fonts',))
        assert 150 <= x <= 250 and 270 <= y <= 300
        x, y = locate_self_catalog_target(manifest, 'ResourceEditor',
            'Interface.ostr', 'ResourceIndex.osti')
        assert 150 <= x <= 270 and 190 <= y <= 220
        with tempfile.TemporaryDirectory() as directory:
            rejected = Path(directory) / 'obscured.png'
            for box in ((447, 175, 473, 188), (701, 175, 744, 188),
                    (419, 92, 558, 110)):
                with Image.open(launch) as source:
                    frame = source.convert('RGB')
                ImageDraw.Draw(frame).rectangle(box, fill=(216, 216, 216))
                frame.save(rejected)
                try:
                    verify_launch_chooser(rejected)
                except RuntimeError:
                    pass
                else:
                    raise AssertionError(f'Obscured chooser accepted: {box}')
    print('Native chooser screenshot replay and negative witnesses passed')


def test_native_color_and_power_frames():
    """Replay exact saved/readback evidence and system menu from run 53131264888."""
    import tempfile
    from PIL import ImageDraw
    fixtures = Path(__file__).parent / 'fixtures'
    menu = fixtures / 'system-color-power-53131264888.png'
    saved = fixtures / 'system-color-saved-53131264888.png'
    readback = fixtures / 'system-color-readback-53131264888.png'
    untouched = fixtures / 'system-color-locked-53131264888.png'
    about = fixtures / "system-color-stock-53145022636.png"
    selected = fixtures / "self-title-selected-53145022636.png"
    startup = fixtures / "self-color-stock-53145022636.png"
    covered = fixtures / "self-title-covered-53158794637.png"
    assert covered_self_text_list(covered) == (620, 124)
    native_finder_icon(covered, False)
    try:
        native_finder_icon(covered, True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Stock Trash accepted as edited artwork")
    native_system_about_color(about, SYSTEM_COLOR_DEFAULT)
    self_startup_color(startup, SELF_COLOR_DEFAULT)
    assert 420 <= self_title_entry(selected)[1] <= 432
    for bad_id in ("38c50dae", "524cadf3"):
        try:
            self_visible_row(selected, SELF_TITLE_KEY, bad_id)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Selected row accepted wrong stable ID")
    try:
        native_system_about_color(about, SYSTEM_COLOR_PROBE)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Stock paper passed changed RGB witness")
    try:
        self_startup_color(startup, SELF_COLOR_PROBE)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Stock browser passed changed RGB witness")
    # Actual retained RGB from successful owner Save/Revert vs locked Revert.
    color_editor(saved, SYSTEM_COLOR_PROBE, saved=True)
    color_editor(readback, SYSTEM_COLOR_PROBE)
    color_editor(untouched, SYSTEM_COLOR_DEFAULT)
    for image, expected, saved_state in (
            (readback, SYSTEM_COLOR_DEFAULT, False),
            (untouched, SYSTEM_COLOR_PROBE, False),
            (readback, SYSTEM_COLOR_PROBE, True)):
        try:
            color_editor(image, expected, saved=saved_state)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Wrong color or save witness accepted")
    for requested, (_, box) in zip(
            ("About OSTen...", "Restart...", "Shut Down..."), SYSTEM_MENU_ROWS):
        x, y = native_system_menu_command(menu, requested)
        assert box[0] <= x < box[2] and box[1] <= y < box[3]
    with tempfile.TemporaryDirectory() as directory:
        bad = Path(directory) / 'obscured.png'
        with Image.open(covered) as source:
            frame = source.convert("RGB")
        ImageDraw.Draw(frame).rectangle((206,414,555,584), fill=(252,252,252))
        frame.save(bad)
        try:
            covered_self_text_list(bad)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Obscured self list accepted")
        for _, box in SYSTEM_MENU_ROWS:
            with Image.open(menu) as source:
                frame = source.convert('RGB')
            ImageDraw.Draw(frame).rectangle(box, fill=(216, 216, 216))
            frame.save(bad)
            try:
                native_system_menu_command(bad, "Shut Down...")
            except RuntimeError:
                pass
            else:
                raise AssertionError(f"Obscured native menu accepted: {box}")
    print("Native saved/locked RGB and exact System power menu screenshot witnesses passed")


if sys.argv[1:] == ['--test-native-color-and-power-frames']:
    test_native_color_and_power_frames()
    raise SystemExit(0)


if sys.argv[1:] == ['--test-native-chooser-frames']:
    test_native_chooser_frames()
    raise SystemExit(0)


if sys.argv[1:] == ['--test-system-control']:
    test_system_control_route()
    raise SystemExit(0)

monitor, output = sys.argv[1:3]
mode = sys.argv[3] if len(sys.argv) > 3 else 'test'
output = Path(output)
width, height = Image.open(output / 'screenshot.ppm').size
connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
connection.settimeout(15)
connection.connect(monitor)
stream = connection.makefile('rwb', buffering=0)
json.loads(stream.readline())  # QMP greeting


command('qmp_capabilities')


# Open the desktop volume directly. Command-O depends on the floating menu bar
# having keyboard focus, which the boot sequence does not guarantee.
# Restart acceptance must distinguish a failed native boot from a failed edit.
if mode in ('--resedit-restarted', '--resedit-system-restarted',
        '--resedit-system-control-restarted', '--resedit-self-restarted',
        '--resedit-system-color-restarted', '--resedit-system-layout-restarted', '--resedit-system-number-restarted', '--resedit-self-color-restarted',
        '--resedit-finder-icon-restarted', '--resedit-finder-menu-restarted'):
    try:
        await_restart_desktop()
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        (output / 'resedit-error.txt').write_text(
            ' '.join(str(error).split())[:350] + '\n')
        connection.close()
        raise
double_click(width - 56, 75)
screenshot('finder')
if mode == '--open-only':
    connection.close()
    raise SystemExit(0)
if mode in ('--resedit-open', '--resedit-restarted', '--resedit-system-about',
        '--resedit-system-write', '--resedit-system-restarted',
        '--resedit-self-write', '--resedit-self-restarted',
        '--resedit-system-control', '--resedit-system-control-restarted',
        '--resedit-system-color-write', '--resedit-system-color-restarted',
        '--resedit-system-layout-write', '--resedit-system-layout-restarted',
        '--resedit-system-number-write', '--resedit-system-number-restarted',
        '--resedit-self-color-write', '--resedit-self-color-restarted',
        '--resedit-finder-icon-write', '--resedit-finder-icon-restarted',
        '--resedit-finder-menu-write', '--resedit-finder-menu-restarted'):
    try:
        if mode == '--resedit-system-about':
            if os.environ.get('OSTEN_WRITABLE_OVERLAY'):
                raise RuntimeError('System locked-save probe must use the isolated snapshot')
        elif not os.environ.get('OSTEN_WRITABLE_OVERLAY'):
            raise RuntimeError('ResEdit write acceptance requires a disposable overlay')
        if mode in ("--resedit-finder-icon-write", "--resedit-finder-icon-restarted"):
            changed = mode.endswith("restarted")
            resedit_stage("verify actual Finder desktop Trash artwork")
            wait_for_recognized("resedit-finder-icon-native-"+("after-boot" if changed else "before-write"),
                lambda image: native_finder_icon(image, changed))
        if mode == '--resedit-restarted':
            resedit_stage('verify changed Finder selection menu after cold boot')
            verify_finder_context_label(FINDER_RENAME_PROBE, 'resedit-finder-context-label')
        if mode == '--resedit-system-restarted':
            verify_native_system_about_after_boot()
        if mode in ('--resedit-system-layout-write', '--resedit-system-layout-restarted'):
            verify_native_system_about_after_boot(layout_changed=mode.endswith('restarted'))
        if mode in ('--resedit-system-number-write','--resedit-system-number-restarted'):
            verify_native_system_about_after_boot(numeric_changed=mode.endswith('restarted'))
        if mode == '--resedit-system-color-restarted':
            verify_native_system_about_after_boot(SYSTEM_COLOR_PROBE)
        if mode == '--resedit-system-color-write':
            verify_native_system_about_after_boot(SYSTEM_COLOR_DEFAULT)
            (output / "resedit-system-color-native-before-write.ppm").write_bytes(
                (output / "resedit-system-color-native-after-boot.ppm").read_bytes())
        resedit_stage('locate Applications on the boot volume')
        if mode in ('--resedit-restarted', '--resedit-system-restarted',
                '--resedit-system-control-restarted', '--resedit-self-restarted',
                '--resedit-system-color-write', '--resedit-system-color-restarted',
                '--resedit-system-layout-write', '--resedit-system-layout-restarted',
                '--resedit-system-number-write', '--resedit-system-number-restarted',
                '--resedit-self-color-restarted', '--resedit-finder-icon-restarted', '--resedit-finder-menu-restarted'):
            xy = wait_for_recognized('resedit-boot-applications',
                boot_volume_applications)
            double_click(*xy)
        else:
            open_folder_named('Applications', output / 'finder.ppm')
        resedit_stage('open the active Finder View menu')
        applications = wait_for_screen('resedit-applications',
            lambda content: 'applications' in normalized(content))
        if mode == '--resedit-finder-icon-write':
            # Before switching to List, witness the real fallback icon
            # in the unmodified native Finder Applications window.
            wait_for_recognized('resedit-finder-fallback-document-stock',
                native_finder_fallback_document)
        view_x, view_y = locate_text(applications, 'View', min_top=0,
            max_top=35, exact=True)
        click(view_x, view_y)

        resedit_stage('switch Applications to List view')
        menu = wait_for_screen('resedit-view-menu', lambda content:
            'aslist' in normalized(content))
        if mode in ("--resedit-finder-menu-write", "--resedit-finder-menu-restarted"):
            changed = mode.endswith("restarted")
            resedit_stage("verify native Finder View menu order and choose as List")
            list_x, list_y = wait_for_recognized("resedit-finder-menu-native-" +
                ("after-boot" if changed else "before-write"),
                lambda image: native_finder_view_menu(image, changed))
        else:
            try:
                list_x, list_y = locate_text(menu, 'as List', min_top=18,
                    max_top=160, exact=True)
            except RuntimeError:
                # OCR may split the menu item's two words into separate regions.
                # The opened menu's full item text was checked above.
                list_x, list_y = locate_text(menu, 'List', min_top=18,
                    max_top=160, exact=True)
        click(list_x, list_y)
        resedit_stage('verify Finder list headers and locate Resource Editor')
        apps = wait_for_screen('resedit-applications-list', lambda content:
            'name' in normalized(content) and (
                'datemodified' in normalized(content)
                or 'sizekind' in normalized(content)))
        if mode in ("--resedit-finder-menu-write", "--resedit-finder-menu-restarted"):
            native_finder_list_artwork(apps)
        # Unlike the two-line icon label, this row has the full title on
        # one baseline. Never open a partial label such as "Editor".
        x, y = locate_text(apps, 'Resource Editor', exact=True)
        click(x, y)
        screenshot('resedit-selected')
        with Image.open(output / 'resedit-selected.ppm') as selected:
            row = selected.convert('RGB').crop(
                (max(0, x - 10), max(0, y - 6),
                 min(width, x + 42), min(height, y + 7)))
            blue = sum(red <= 10 and green <= 10 and 100 <= b <= 150
                for red, green, b in row.getdata())
        if blue < 60:
            raise RuntimeError('Resource Editor did not become the selected list row')
        key('alt-o')
        resedit_stage('wait for the native Open chooser')
        move_pointer(width - 64, height // 2)
        wait_for_recognized('resedit-file-panel', verify_launch_chooser)
        resedit_stage('dismiss the native Open chooser with Escape')
        # The native BFilePanel handles Escape as Cancel. Its Cancel label
        # isn't always recognized by Tesseract and isn't needed here.
        key('esc')
        resedit_stage('verify the no-file Resource Types browser')
        if mode in ('--resedit-self-color-write', '--resedit-self-color-restarted'):
            move_pointer(width - 64, height // 2)
            expected = SELF_COLOR_PROBE if mode.endswith("restarted") else SELF_COLOR_DEFAULT
            browser = wait_for_recognized("resedit-browser",
                lambda image: self_startup_color(image, expected))
            witness = "after-boot" if mode.endswith("restarted") else "before-write"
            (output / f"resedit-self-color-native-{witness}.ppm").write_bytes(browser.read_bytes())
        elif mode in ('--resedit-self-write', '--resedit-self-restarted'):
            move_pointer(width - 64, height // 2)
            expected = SELF_TITLE_PROBE if mode == '--resedit-self-restarted' else SELF_TITLE_ORIGINAL
            browser = wait_for_recognized('resedit-browser',
                lambda image: self_startup_browser(image, expected))
            if mode == '--resedit-self-restarted':
                resedit_stage('persisted native ResourceEditor startup title and empty browser verified')
                (output / 'resedit-self-title-native-after-boot.ppm').write_bytes(browser.read_bytes())
        else:
            browser = wait_for_screen('resedit-browser', resedit_browser)
        resedit_stage('reopen native chooser using the Resource Types Open button')
        # This is the shipped geometry. Require OCR confirmation within the
        # actual button, not another "Open" on an obscured window.
        open_x, open_y = locate_text(browser, 'Open', exact=True,
            box=(103, 86, 206, 117), layout='7')
        click(open_x, open_y)
        folder_xy = wait_for_chooser_target(
            'resedit-reopened-panel', 'System Folder', ('Applications',))
        resedit_stage('open System Folder in the native chooser')
        if mode in ('--resedit-self-color-write', '--resedit-self-color-restarted'):
            choose_self_catalog(folder_xy)
            if mode.endswith("write"):
                verify_self_color_write()
                shutdown_after_save()
            else:
                open_self_color_editor(SELF_COLOR_PROBE, "resedit-self-color-after-boot")
                resedit_stage("native ResourceEditor browser color and stable COLR ID verified after clean boot")
            raise SystemExit(0)
        if mode in ('--resedit-self-write', '--resedit-self-restarted'):
            choose_self_catalog(folder_xy)
            if mode == '--resedit-self-write':
                verify_self_title_write()
                shutdown_after_save()
            else:
                open_self_title_inspector(SELF_TITLE_PROBE,
                    'resedit-self-title-after-boot-editor')
                resedit_stage('native ResourceEditor startup title and stable TEXT ID verified after clean boot')
            raise SystemExit(0)
        double_click(*folder_xy)
        target = 'System' if mode in ('--resedit-system-about',
            '--resedit-system-write', '--resedit-system-restarted',
            '--resedit-system-control', '--resedit-system-control-restarted',
            '--resedit-system-color-write', '--resedit-system-color-restarted',
            '--resedit-system-layout-write', '--resedit-system-layout-restarted',
            '--resedit-system-number-write', '--resedit-system-number-restarted') else 'Finder'
        target_xy = find_in_system_chooser(target)
        resedit_stage(f'select installed {target} in the native chooser')
        double_click(*target_xy)
        if mode == '--resedit-system-number-write':
            verify_system_number_write()
            shutdown_after_save()
            raise SystemExit(0)
        if mode == '--resedit-system-number-restarted':
            open_system_number_inspector(SYSTEM_NUMBER_CHANGED,"resedit-system-number-after-boot")
            resedit_stage("Native physical meter inset and stable NUMB ID verified after cold boot")
            raise SystemExit(0)
        if mode == '--resedit-system-layout-write':
            verify_system_layout_write()
            shutdown_after_save(layout_changed=True)
            raise SystemExit(0)
        if mode == '--resedit-system-layout-restarted':
            open_system_layout_editor(True,"resedit-system-layout-after-boot")
            resedit_stage("Native System About list geometry and stable DLOG ID verified after clean boot")
            verify_system_layout_viewport_after_boot()
            raise SystemExit(0)
        if mode == '--resedit-system-color-write':
            verify_system_color_write()
            shutdown_after_save()
            raise SystemExit(0)
        if mode == '--resedit-system-color-restarted':
            open_system_color_editor(SYSTEM_COLOR_PROBE, "resedit-system-color-after-boot")
            resedit_stage("Native System COLR and stable ID verified after clean boot")
            raise SystemExit(0)
        if mode == '--resedit-system-about':
            verify_system_about_locked()
            raise SystemExit(0)
        if mode in ('--resedit-system-write', '--resedit-system-control'):
            verify_unlocked_system_about(save_change=mode == '--resedit-system-write')
            shutdown_after_save()
            raise SystemExit(0)
        if mode == '--resedit-system-control-restarted':
            open_system_about_inspector('About OSTen',
                'resedit-system-about-control-after-boot-editor')
            resedit_stage('control: native desktop and unchanged stable INFO ID verified after clean boot')
            raise SystemExit(0)
        if mode == '--resedit-system-restarted':
            open_system_about_inspector(SYSTEM_ABOUT_PROBE,
                'resedit-system-about-after-boot-editor')
            resedit_stage('native System About title and stable INFO ID verified after clean boot')
            raise SystemExit(0)
        if mode == "--resedit-finder-menu-write":
            verify_finder_menu_write()
            shutdown_after_save()
            raise SystemExit(0)
        if mode == "--resedit-finder-menu-restarted":
            open_finder_menu_editor(True, "resedit-finder-menu-after-boot")
            resedit_stage("Native Finder View reordered and dispatched as List; stable MENU ID verified after clean boot")
            raise SystemExit(0)
        if mode == "--resedit-finder-icon-write":
            verify_finder_icon_write()
            shutdown_after_save()
            raise SystemExit(0)
        if mode == "--resedit-finder-icon-restarted":
            open_finder_icon_editor(True, "resedit-finder-icon-after-boot")
            resedit_stage("Native desktop Trash changed and stable ICON ID verified after clean boot")
            raise SystemExit(0)
        resedit_stage('verify Finder’s installed resource types')
        types = wait_for_finder_catalog()
        text_xy = find_finder_text_type(types)
        resedit_stage('open the installed Finder TEXT resource list')
        double_click(*text_xy)
        move_pointer(width - 64, height // 2)
        resedit_stage('verify the installed Finder TEXT resource list')
        entries = wait_for_screen('resedit-finder-text-entries', finder_text_entries)
        if mode == '--resedit-restarted':
            resedit_stage('verify persisted Finder Rename resource and stable ID after boot')
            double_click(*finder_rename_entry(entries))
            move_pointer(width - 64, height // 2)
            wait_for_recognized('resedit-finder-rename-after-boot',
                lambda image: finder_rename_editor(image, FINDER_RENAME_PROBE))
            resedit_stage('Finder changed context menu and original resource ID verified after clean boot')
        else:
            verify_locked_finder_rename(entries)
            verify_unlocked_finder_rename()
            shutdown_after_save()
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        reason = ' '.join(str(error).split())[:350]
        (output / 'resedit-error.txt').write_text(reason + '\n')
        raise
    finally:
        connection.close()
    raise SystemExit(0)
if mode != 'test':
    raise RuntimeError(f'Unknown smoke mode: {mode}')


# Exercise the root folder context menu, then shortcuts in Applications.
click(350, 320, 'right')
screenshot('context-menu')
key('esc')
applications_icon = open_folder_named('Applications', output / 'finder.ppm')
screenshot('applications')

key('alt-n')
screenshot('new-folder-shortcut')
image = Image.open(output / 'new-folder-shortcut.ppm').convert('RGB')
folder_area = image.crop((56, 57, min(562, width), min(438, height)))
blue_pixels = sum(
    red < 190 and green > 110 and blue > 170 and blue > red + 35
    for red, green, blue in folder_area.getdata()
)
if blue_pixels < 200:
    raise RuntimeError('Command-N did not create a blue folder in the focused window')

# Verify that the selected folder can be renamed in place with the keyboard.
# Compare the text editor before and after a typed replacement, so a visible
# but non-editable filename (the regression reported in Run 46) fails here.
key('ret')
screenshot('rename-editor')
key('alt-a')
key('r')
key('e')
key('n')
key('a')
key('m')
key('e')
screenshot('rename-typed')
before = Image.open(output / 'rename-editor.ppm').convert('RGB')
after = Image.open(output / 'rename-typed.ppm').convert('RGB')
area = (100, 50, min(410, width), min(180, height))
changed = sum(left != right for left, right in zip(
    before.crop(area).getdata(), after.crop(area).getdata()))
if changed < 180:
    raise RuntimeError('Inline Rename did not visibly accept keyboard input')
key('ret')
screenshot('rename-committed')

key('alt-a')
screenshot('select-all-shortcut')
image = Image.open(output / 'select-all-shortcut.ppm').convert('RGB')
folder_area = image.crop((56, 57, min(562, width), min(438, height)))
selected_pixels = sum(
    red <= 10 and green <= 10 and 100 <= blue <= 150
    for red, green, blue in folder_area.getdata()
)
if selected_pixels < 300:
    raise RuntimeError('Command-A did not select the focused window contents')

key('alt-w')
time.sleep(2)
screenshot('close-shortcut')
closed = Image.open(output / 'close-shortcut.ppm').convert('RGB')
opened = Image.open(output / 'applications.ppm').convert('RGB')
white_pixels = lambda image: sum(
    red >= 235 and green >= 235 and blue >= 235
    for red, green, blue in image.getdata()
)
if white_pixels(closed) > white_pixels(opened) + 10000:
    raise RuntimeError('Command-W did not close the focused Finder window')

screenshot('root-after-close')
# Command-W returns to the parent folder. Double-click the exact
# Applications label position that we successfully opened above. This
# stays valid even when hidden folders shift the icon layout.
double_click(*applications_icon)
screenshot('applications-reopened')
# Make sure we really reopened Applications rather than System Folder.
# The native test application label begins with 'Finder' and may have
# its ' - Tests' suffix split into separate words by text recognition.
x, y = locate_text(output / 'applications-reopened.ppm', 'Finder')
click(x, y)
key('alt-o')
for attempt in range(30):
    log = (output / 'serial.log').read_text(errors='replace')
    if 'OSTEN_TRANSFER_TESTS_PASS 21' in log or 'OSTEN_TRANSFER_TESTS_FAIL' in log:
        break
    time.sleep(1)
screenshot('transfer-tests')
if 'OSTEN_TRANSFER_TESTS_PASS 21' not in log:
    raise RuntimeError('Native transfer tests did not pass:\n' + log[-8000:])
connection.close()
