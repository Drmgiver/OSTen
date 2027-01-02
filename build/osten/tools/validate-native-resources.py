#!/usr/bin/env python3
"""Fast, dependency-free native OSTen resource-index conformance checks.

Run before downloading/building the cross-compiler. Tests documented native
catalogs and their references, not yet full runtime/GUI compliance.
"""
from __future__ import annotations

import collections
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
APPS = ("Finder", "System", "ResourceEditor")
BASE = ROOT / "data" / "osten" / "resources"
errors: list[str] = []


def check(cond: bool, message: str) -> None:
    if not cond:
        errors.append(message)


def parse_manifest(path: pathlib.Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith(("#", ";")):
            continue
        check("=" in line, f"{path}:{number}: invalid key/value")
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        check(bool(re.fullmatch(r"[A-Za-z0-9._-]+", key)),
              f"{path}:{number}: invalid resource key")
        check(key not in result, f"{path}:{number}: duplicate resource {key}")
        result[key] = value
    return result


def parse_index(path: pathlib.Path) -> dict[str, tuple[int, str, str, int, int]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    check(bool(lines) and lines[0] == "OSTEN-RESOURCE-INDEX/1",
          f"{path}: wrong schema version/header")
    output: dict[str, tuple[int, str, str, int, int]] = {}
    ids: set[int] = set()
    for number, row in enumerate(lines[1:], 2):
        if not row or row.startswith("#"):
            continue
        fields = row.split("|")
        check(len(fields) == 6, f"{path}:{number}: expected 6 columns")
        if len(fields) != 6:
            continue
        identifier, kind, key, label, raw_width, raw_height = fields
        try:
            id_value = int(identifier, 0)
            width = int(raw_width)
            height = int(raw_height)
        except ValueError:
            errors.append(f"{path}:{number}: invalid ID/dimensions")
            continue
        check(0 <= id_value <= 0xFFFFFFFF, f"{path}:{number}: ID out of range")
        check(id_value not in ids, f"{path}:{number}: duplicate stable ID")
        ids.add(id_value)
        check(key not in output, f"{path}:{number}: duplicate key {key}")
        check(bool(re.fullmatch("[A-Za-z0-9._-]+", key)),
              f"{path}:{number}: bad key {key}")
        check(bool(re.fullmatch("[A-Z][A-Z0-9]{1,7}", kind)),
              f"{path}:{number}: unrecognized type syntax {kind}")
        check(bool(label) and "|" not in label, f"{path}:{number}: bad label")
        check(0 <= width <= 2048 and 0 <= height <= 2048,
              f"{path}:{number}: bad image dimensions")
        check((width == height == 0) or
              (kind in ("ICON", "IMAG") and width > 0 and height > 0),
              f"{path}:{number}: dimensions are only valid for RGBA art")
        output[key] = (id_value, kind, label, width, height)
    return output


def validate_app(app: str) -> None:
    directory = BASE / app
    values = parse_manifest(directory / "Interface.ostr")
    entries = parse_index(directory / "ResourceIndex.osti")
    artwork = {p.stem for p in directory.glob("*.rgba")}
    catalogued = set(values) | artwork
    check(set(entries) == catalogued,
          f"{app}: index coverage mismatch: missing={sorted(catalogued - set(entries))}; "
          f"unbound={sorted(set(entries) - catalogued)}")
    for name in artwork:
        if name not in entries:
            continue
        _, kind, _, width, height = entries[name]
        check(kind in ("ICON", "IMAG"), f"{app}/{name}: bad artwork type")
        check(width > 0 and height > 0,
              f"{app}/{name}: raw image size not indexed")
        check((directory / (name + ".rgba")).stat().st_size == width * height * 4,
              f"{app}/{name}: indexed image dimensions do not match file")
    for name, (identifier, _, _, width, height) in entries.items():
        if name not in artwork:
            check(width == height == 0,
                  f"{app}/{name}: nonimage has image dimensions")
    print(f"{app}: {len(entries)} typed resources, "
          f"{len(artwork)} artworks, {len(values)} editable manifest keys")


def check_native_catalog_bindings() -> None:
    """A source-level fallback must not be the only way to supply a resource."""
    accessors = {
        "Finder": ("finder", "OSTenFinderResources"),
        "System": ("system", "OSTenSystemResources"),
        "ResourceEditor": ("resedit", "EditorResources|BrowserUI"),
    }
    for app, (folder, names) in accessors.items():
        pattern = re.compile(
            rf'(?:{names})\(\)\s*\.\s*(String|Rect|Color|Number|Point|Font)'
            r'\(\s*"([A-Za-z0-9._-]+)"')
        values = parse_manifest(BASE / app / "Interface.ostr")
        entries = parse_index(BASE / app / "ResourceIndex.osti")
        keys = set()
        for file in (ROOT / "src" / "apps" / "osten" / folder).glob("*.cpp"):
            for method, key in pattern.findall(file.read_text(encoding="utf-8")):
                if method == "Font":
                    keys.update(f"{key}.{part}"
                                for part in ("family", "style", "size"))
                else:
                    keys.add(key)
        missing = sorted(keys - (set(values) & set(entries)))
        check(not missing, f"{app}: uneditable literal catalog bindings: {missing}")
        print(f"{app}: {len(keys)} literal UI catalog bindings checked")


def check_typed_resource_consumers() -> None:
    """Accessor meaning must agree with the declared discoverable type.

    Unlike a string-format heuristic this keeps numeric-looking text valid.
    Include catalog aliases (ui.Color etc.), the System decorator, and
    explicit dynamic/composed fields whose keys aren't literal C++ calls.
    """
    sources = {
        "Finder": list((ROOT / "src/apps/osten/finder").glob("*.cpp")),
        "System": list((ROOT / "src/apps/osten/system").glob("*.cpp"))
            + list((ROOT / "src/add-ons/decorators/OSTenClassicDecorator").glob("*.cpp")),
        "ResourceEditor": list((ROOT / "src/apps/osten/resedit").glob("*.cpp")),
    }
    containers = {
        "Color": {"COLR"},
        "Rect": {"WLAY", "DLOG", "INFO", "NTFY", "RECT"},
        "Point": {"WLAY", "DLOG", "INFO", "NTFY"},
        # Some numeric layout/font/control-strip members are deliberately
        # grouped with the native structured resource they describe.
        "Number": {"NUMB", "WLAY", "DLOG", "INFO", "NTFY", "FONT", "CTRL"},
    }
    manifests = {app: parse_manifest(BASE / app / "Interface.ostr") for app in APPS}
    indexes = {app: parse_index(BASE / app / "ResourceIndex.osti") for app in APPS}
    uses: dict[str, set[tuple[str, str]]] = {app: set() for app in APPS}
    pattern = re.compile(r'(?:\.|->)\s*(Rect|Color|Number|Point|Font)\(\s*"([A-Za-z0-9._-]+)"')
    # Finder uses System's global bar height rather than a separate local
    # resource. Keep this explicit; do not silently accept wrong ownership.
    shared = {("Finder", "layout.bar.height"): "System"}
    for owner, paths in sources.items():
        for path in paths:
            for method, key in pattern.findall(path.read_text(encoding="utf-8")):
                app = shared.get((owner, key), owner)
                if method == "Font":
                    for field in ("family", "style", "size"):
                        font_key = f"{key}.{field}"
                        entry = indexes[app].get(font_key)
                        check(entry is not None and entry[1] == "FONT"
                              and font_key in manifests[app],
                              f"{app}: Font consumer {font_key} missing or mistyped")
                        # Empty font overrides intentionally inherit the
                        # native font. Check only nonempty sizes.
                        if field == "size" and manifests[app].get(font_key):
                            uses[app].add(("Number", font_key))
                else:
                    uses[app].add((method, key))
    uses["ResourceEditor"].update(("Color", f"browser.palette.{n:02d}") for n in range(1, 16))
    # The shared composer resolves frame_key aliases and text-control
    # divider fields through Rect/Number using keys assembled at runtime.
    for app, values in manifests.items():
        for key, value in values.items():
            if key.endswith(".frame_key") and ".control." in key:
                uses[app].add(("Rect", value))
            if ".control." in key and key.rsplit(".", 1)[-1] in (
                    "divider", "default", "checked", "minimum", "maximum",
                    "value", "hash_marks", "hash_count"):
                uses[app].add(("Number", key))
            if ".control." in key and key.endswith(".background"):
                uses[app].add(("Color", key))
            if ".control." in key and key.endswith(".type"):
                base = key[:-4]
                # Resource composer defaults must be editable too, even
                # when the original value matches its native fallback.
                required = {
                    "text": ("divider",), "button": ("default",),
                    "text_area": ("background",), "checkbox": ("checked",),
                    "slider": ("minimum", "maximum", "hash_marks", "hash_count"),
                    "list": ("background",),
                }
                for field in required.get(value, ()):
                    uses[app].add(("Color" if field == "background" else "Number",
                        base + field))
            if ".control." in key and key.endswith(".frame"):
                uses[app].add(("Rect", key))
    check('snprintf(key, sizeof(key), "browser.palette.%02d", slot)' in
          (ROOT / "src/apps/osten/resedit/ResourceBrowser.cpp").read_text(encoding="utf-8"),
          "ResourceEditor: palette dynamic key contract changed")
    # The decorator previously fell back to these stock light UI defaults.
    # Prevent accidental visual changes when exposing explicit RGB overrides.
    interface_defs = (ROOT / "src/kits/interface/InterfaceDefs.cpp").read_text(encoding="utf-8")
    for symbol, key in (("B_WINDOW_TEXT_COLOR", "decorator.focus_text"),
                        ("B_WINDOW_INACTIVE_TEXT_COLOR", "decorator.inactive_text")):
        light = re.search(r"\{(\d+), (\d+), (\d+), 255\},\s*// " + symbol + r"\b",
                          interface_defs)
        check(light is not None and manifests["System"].get(key) == ",".join(light.groups()),
              f"System: {key} must preserve stock light theme text color")
    for app in APPS:
        for method, key in sorted(uses[app]):
            entry = indexes[app].get(key)
            check(entry is not None and entry[1] in containers[method],
                  f"{app}: {method} consumer {key} is missing or incorrectly "
                  f"typed as {entry[1] if entry else '(missing)'}")
            value = manifests[app].get(key, "")
            try:
                if method == "Color":
                    channels = [int(v) for v in value.split(",")]
                    valid = len(channels) == 3 and all(0 <= v <= 255 for v in channels)
                else:
                    numbers = [float(v) for v in value.split(",")]
                    valid = len(numbers) == {"Rect": 4, "Point": 2, "Number": 1}[method] and all(
                        math.isfinite(v) for v in numbers)
            except ValueError:
                valid = False
            check(valid, f"{app}: {method} consumer {key} has invalid default {value!r}")
        print(f"{app}: {len(uses[app])} typed numeric/color/geometry consumers checked")


def check_file_panel_resources() -> None:
    """Check each ResEdit chooser connects to a packaged, typed role."""
    root = ROOT / "src" / "apps" / "osten" / "resedit"
    calls = re.compile(
        r'OSTenPrepareResourceFilePanel\(\*\w+, (?:BrowserUI|EditorResources)'
        r'\(\), "(\w+)"\);')
    roles = []
    expected = {"open", "asset", "target", "artwork"}
    for name in ("ResourceBrowser.cpp", "ResourceEditor.cpp"):
        source = (root / name).read_text(encoding="utf-8")
        found = calls.findall(source)
        check(len(found) == source.count("new BFilePanel"),
              f"ResourceEditor: unbound file panel in {name}")
        roles.extend(found)
    check(len(roles) == len(expected) and set(roles) == expected,
          f"ResourceEditor: unexpected file panel roles {roles}")
    values = parse_manifest(BASE / "ResourceEditor" / "Interface.ostr")
    entries = parse_index(BASE / "ResourceEditor" / "ResourceIndex.osti")
    for role in expected:
        for field, kind in (("accept", "TEXT"), ("cancel", "TEXT"),
                            ("title", "TEXT"), ("width", "NUMB"),
                            ("height", "NUMB")):
            key = f"file_panel.{role}.{field}"
            check(key in values and key in entries and entries[key][1] == kind,
                  f"ResourceEditor: file panel resource {key} missing or mistyped")
    print("ResourceEditor: editable settings for four file panels checked")


def check_editor_bindings() -> None:
    manifest = parse_manifest(BASE / "ResourceEditor" / "Interface.ostr")
    source = (
        ROOT / "src/apps/osten/resedit/ResourceBrowser.cpp"
    ).read_text(encoding="utf-8")
    accessed = set(re.findall(
        r'BrowserUI\(\)\.(?:String|Rect|Color|Number)\("([^"]+)"', source))
    used = {key for key in accessed if key.startswith("browser.")}
    missing = sorted(used - set(manifest))
    check(not missing, f"ResourceEditor: browser references absent from manifest: {missing}")
    print(f"ResourceEditor: {len(used)} literal browser resource references checked")


def validate_composed_dialog(app: str, prefix: str) -> None:
    """Validate packaged default UI schemas; owners may change them at runtime."""
    values = parse_manifest(BASE / app / "Interface.ostr")
    index = parse_index(BASE / app / "ResourceIndex.osti")
    order = values.get(prefix + ".controls", "").split(",")
    available_types = {"text", "label", "button", "list", "text_area",
                       "checkbox", "slider"}
    if app == "ResourceEditor":
        sources = (
            ROOT / "src/apps/osten/resedit/ResourceEditor.cpp",
            ROOT / "src/apps/osten/resedit/ResourceBrowser.cpp",
        )
        for path in sources:
            source = path.read_text(encoding="utf-8")
            available_types.update(re.findall(
                r'factories\["([A-Za-z0-9._-]+)"\]', source))
    check(bool(order) and all(order),
          f"{app}/{prefix}: missing or empty declared controls")
    check(len(order) == len(set(order)),
          f"{app}/{prefix}: duplicate control IDs")
    for ident in order:
        stem = f"{prefix}.control.{ident}."
        kind = values.get(stem + "type")
        check(kind in available_types,
              f"{app}/{prefix}/{ident}: unsupported declared control {kind}")
        frameField = values.get(stem + "frame_key") or (stem + "frame")
        frame = values.get(frameField, "")
        pieces = frame.split(",")
        try:
            coords = tuple(float(value) for value in pieces)
            check(len(coords) == 4 and coords[0] < coords[2]
                  and coords[1] < coords[3],
                  f"{app}/{prefix}/{ident}: bad frame {frame}")
        except ValueError:
            errors.append(f"{app}/{prefix}/{ident}: non-numeric frame {frame}")
        check(stem + "type" in index,
              f"{app}/{prefix}/{ident}: no indexed type resource")
        check(frameField in index,
              f"{app}/{prefix}/{ident}: no indexed frame resource")
        if values.get(stem + "frame_key"):
            check(stem + "frame_key" in index,
                  f"{app}/{prefix}/{ident}: unindexed frame alias")
        captionKey = values.get(stem + "caption_key", "")
        if captionKey:
            check(captionKey in values,
                  f"{app}/{prefix}/{ident}: caption key absent {captionKey}")
        action = values.get(stem + "action", "")
        if action:
            check(bool(re.fullmatch(r"[A-Za-z0-9._-]+", action)),
                  f"{app}/{prefix}/{ident}: invalid action identity {action}")
    print(f"{app}: {prefix} — {len(order)} structured controls verified")


def validate_global_menu(app: str, supported_actions: set[str]) -> None:
    """Check built-in menu models have stable, dispatched action identities."""
    values = parse_manifest(BASE / app / "Interface.ostr")
    index = parse_index(BASE / app / "ResourceIndex.osti")
    order = values.get("menu.order", "").split(",")
    check(bool(order) and all(order),
          f"{app}: native menu publisher has no ordered menu sections")
    check(len(order) == len(set(order)),
          f"{app}: repeated top-level menu section")
    for section in order:
        check(bool(re.fullmatch("[A-Za-z0-9._-]+", section)),
              f"{app}: invalid section {section}")
        for key in ("menu." + section, "menu.title." + section):
            check(key in values and key in index,
                  f"{app}: missing indexed menu resource {key}")
        actions = values.get("menu." + section, "").split(",")
        seen = set()
        for action in actions:
            if action == "separator":
                continue
            check(bool(re.fullmatch("[A-Za-z0-9._-]+", action)),
                  f"{app}: invalid menu action {action}")
            check(action not in seen,
                  f"{app}/{section}: duplicate action {action}")
            seen.add(action)
            check(action in supported_actions,
                  f"{app}: published action has no implemented dispatch: {action}")
            key = "menu.item." + action
            check(key in values and key in index,
                  f"{app}: missing indexed label for {action}")
    shortcuts: dict[str, str] = {}
    for key, value in values.items():
        if not key.startswith("shortcut."):
            continue
        check(len(value) <= 1,
              f"{app}/{key}: shortcuts must be single characters")
        if value:
            previous = shortcuts.setdefault(value.upper(), key)
            check(previous == key,
                  f"{app}: shortcut collision {previous} and {key}")
    print(f"{app}: {len(order)} globally published native menu sections checked")


def validate_strip_order() -> None:
    values = parse_manifest(BASE / "System" / "Interface.ostr")
    modules = values.get("strip.module.order", "").split(",")
    for module in modules:
        if not module:
            continue
        check(bool(re.fullmatch(r"[A-Za-z0-9._-]{1,128}", module)),
              f"System: invalid Control Strip resource ID {module}")
    # Deliberately allow empty/subset/repeated modules. The Owner controls
    # their visibility, even when the entire row is removed.
    print("System: Owner-controlled Control Strip module order checked")


def check_editor_status_resources() -> None:
    """ResEdit warning/error/status strings are required editable resources."""
    values = parse_manifest(BASE / "ResourceEditor" / "Interface.ostr")
    index = parse_index(BASE / "ResourceEditor" / "ResourceIndex.osti")
    source = (
        ROOT / "src/apps/osten/resedit/ResourceEditor.cpp"
    ).read_text(encoding="utf-8")
    refs = set(re.findall(
        r'EditorResources\(\)\.String\("(editor\.(?:status|alert)\.[^"]+)"',
        source))
    missing = sorted(name for name in refs
                     if name not in values or name not in index)
    check(not missing,
          f"ResourceEditor: missing owner-editable message resources {missing}")
    print(f"ResourceEditor: {len(refs)} status/alert strings indexed")



def validate_osten_classic_decorator() -> None:
    """The image, runtime default and built add-on must agree on one name."""
    name = "OSTenClassicDecorator"
    directory = ROOT / "src" / "add-ons" / "decorators" / name
    for filename in ("Jamfile", name + ".cpp", name + ".h", "resources.rdef"):
        check((directory / filename).is_file(),
              f"Decorator: missing OSTen Classic source {filename}")
    references = (
        ("src/add-ons/decorators/Jamfile",
         "SubInclude HAIKU_TOP src add-ons decorators " + name + " ;"),
        ("build/jam/images/definitions/common-tail", ": " + name + " ;"),
        ("src/servers/app/decorator/DecorManager.cpp",
         'path.Append("' + name + '")'),
    )
    for relative, expected in references:
        body = (ROOT / relative).read_text(encoding="utf-8")
        check(expected in body,
              f"Decorator: build/runtime identity missing from {relative}")
    if (directory / "resources.rdef").is_file():
        metadata = (directory / "resources.rdef").read_text(encoding="utf-8")
        check('"OSTen Classic"' in metadata, "Decorator: wrong public name")
    print("System: OSTen Classic decorator identity checked")



def validate_pixel_canvas_defaults() -> None:
    """Check shipped Pixel Canvas values, not Owner-selected runtime edits."""
    path = BASE / "ResourceEditor" / "Interface.ostr"
    values = parse_manifest(path)
    index = parse_index(BASE / "ResourceEditor" / "ResourceIndex.osti")
    source = (
        ROOT / "src/apps/osten/resedit/ResourceBrowser.cpp"
    ).read_text(encoding="utf-8")
    prefix = "browser.pixel."
    color_fields = (
        "paint_border", "checker_light", "checker_dark",
        "grid_color", "label_color", "selected_border", "swatch_border",
        "eraser_stroke", "footer_color",
    )
    point_fields = (
        "paint_origin", "palette_origin", "palette_hint_point",
        "preview_origin", "actual_hint_point", "transparent_hint_point",
    )
    number_fields = (
        "paint_max_width", "paint_max_height", "paint_max_scale",
        "checker_size", "grid_min_scale", "palette_columns",
        "palette_spacing", "palette_swatch_size",
        "selected_border_width", "swatch_border_width", "eraser_inset",
        "preview_max_width", "preview_max_height", "preview_max_scale",
    )
    for name in color_fields:
        key = prefix + name
        check(key in index and index[key][1] == "COLR",
              f"Pixel Canvas: missing indexed RGB resource {key}")
        values_list = values.get(key, "").split(",")
        try:
            channels = [int(value) for value in values_list]
            valid = len(channels) == 3 and all(0 <= x <= 255 for x in channels)
        except ValueError:
            valid = False
        check(valid, f"Pixel Canvas: invalid default RGB {key}")
    for name in point_fields:
        key = prefix + name
        check(key in index and index[key][1] == "WLAY",
              f"Pixel Canvas: missing indexed point resource {key}")
        try:
            coords = [float(value) for value in values.get(key, "").split(",")]
            valid = len(coords) == 2 and all(abs(x) <= 8192 for x in coords)
        except ValueError:
            valid = False
        check(valid, f"Pixel Canvas: invalid default point {key}")
    for name in number_fields:
        key = prefix + name
        check(key in index and index[key][1] == "NUMB",
              f"Pixel Canvas: missing indexed number resource {key}")
        try:
            valid = float(values.get(key, "")) >= 0
        except ValueError:
            valid = False
        check(valid, f"Pixel Canvas: invalid default number {key}")
    check("_SwatchRect(i).Contains(where)" in source
          and "const BRect swatch = _SwatchRect(i)" in source,
          "Pixel Canvas: painting and palette hit-testing must share geometry")
    check('BrowserUI().Point(\n            "browser.pixel.paint_origin"' in source,
          "Pixel Canvas: painting must honor the editable paint origin")
    print("ResourceEditor: 29 indexed Pixel Canvas appearance/layout defaults checked")



def validate_layout_canvas_defaults() -> None:
    """Verify indexed drawing and interaction settings for the layout canvas."""
    values = parse_manifest(BASE / "ResourceEditor" / "Interface.ostr")
    index = parse_index(BASE / "ResourceEditor" / "ResourceIndex.osti")
    source = (ROOT / "src/apps/osten/resedit/ResourceBrowser.cpp"
              ).read_text(encoding="utf-8")
    point_fields = ("preview_origin", "control_label_offset")
    color_fields = ("window_handle_fill", "control_label_color",
                    "control_handle_fill")
    number_fields = ("window_title_height", "window_handle_size",
                     "window_handle_hit_inner", "window_handle_hit_outer",
                     "control_handle_size", "control_handle_hit_padding",
                     "min_window_width", "min_window_height",
                     "min_control_width", "min_control_height")
    for name in point_fields:
        key = "browser.layout." + name
        check(key in index and index[key][1] == "WLAY",
              f"Layout Canvas: missing indexed point {key}")
        try:
            coords = [float(part) for part in values.get(key, "").split(",")]
            valid = len(coords) == 2 and all(-8192 <= x <= 8192 for x in coords)
        except ValueError:
            valid = False
        check(valid, f"Layout Canvas: invalid point {key}")
    for name in color_fields:
        key = "browser.layout." + name
        check(key in index and index[key][1] == "COLR",
              f"Layout Canvas: missing indexed color {key}")
        try:
            channels = [int(part) for part in values.get(key, "").split(",")]
            valid = len(channels) == 3 and all(0 <= x <= 255 for x in channels)
        except ValueError:
            valid = False
        check(valid, f"Layout Canvas: invalid RGB {key}")
    for name in number_fields:
        key = "browser.layout." + name
        check(key in index and index[key][1] == "NUMB",
              f"Layout Canvas: missing indexed number {key}")
        try:
            value = float(values.get(key, ""))
            valid = 0 <= value <= 8192
        except ValueError:
            valid = False
        check(valid, f"Layout Canvas: invalid number {key}")
    check(source.count("const BRect window = _WindowRect();") >= 2,
          "Layout Canvas: window rendering and selection must share geometry")
    check(source.count("const BRect rect = _ControlRect(") >= 2,
          "Layout Canvas: control rendering and selection must share geometry")
    check(source.count("_WindowResizeHandle(window)") >= 2,
          "Layout Canvas: window resize handle/hit area must share geometry")
    check(source.count("_ControlResizeHandle(rect)") >= 2,
          "Layout Canvas: control resize handle/hit area must share geometry")
    print("ResourceEditor: 15 indexed Layout Canvas defaults checked")


def validate_rectangle_preview_defaults() -> None:
    values = parse_manifest(BASE / "ResourceEditor" / "Interface.ostr")
    index = parse_index(BASE / "ResourceEditor" / "ResourceIndex.osti")
    root = ROOT / "src/apps/osten/resedit"
    editor = (root / "ResourceEditor.cpp").read_text(encoding="utf-8")
    browser = (root / "ResourceBrowser.cpp").read_text(encoding="utf-8")
    numbers = {
        "editor.preview.border_inset": (0, 64),
        "editor.preview.margin_x": (0, 4096),
        "editor.preview.margin_y": (0, 4096),
        "editor.preview.min_width": (1, 8192),
        "editor.preview.min_height": (1, 8192),
        "editor.preview.outline_width": (1, 32),
        "browser.pixel.initial_palette_slot": (0, 15),
    }
    for key, (low, high) in numbers.items():
        check(key in index and index[key][1] == "NUMB", f"Missing number {key}")
        check(low <= float(values[key]) <= high, f"Out of range default {key}")
    for key, count in (("browser.layout.new_control_frame", 4),
                       ("browser.layout.new_control_offset", 2)):
        check(key in index and index[key][1] == "WLAY", f"Missing layout {key}")
        coords = [float(part) for part in values[key].split(",")]
        check(len(coords) == count and all(-8192 <= x <= 8192 for x in coords),
              f"Invalid geometry {key}")
        if count == 4:
            check(coords[2] > coords[0] and coords[3] > coords[1],
                  f"Nonpositive new control {key}")
    check("OSTenFitRectanglePreview(" in editor and
          "fViewport.LogicalDelta(difference.x)" in editor and
          "fProjectionValid" in editor and "if (fRect == fDragStart)" in editor,
          "Inspector must share projected drawing and bounded drag, and ignore unchanged motion")
    check(browser.count("OSTenBoundedLayoutOffset(item.frame.") == 2,
          "New control offset must retain dimensions within manifest bounds")
    print("ResourceEditor: 9 indexed rectangle preview and creation defaults checked")


def validate_finder_list_defaults() -> None:
    """Disclosure geometry is routed through a helper, not literal accessors."""
    values = parse_manifest(BASE / "Finder" / "Interface.ostr")
    index = parse_index(BASE / "Finder" / "ResourceIndex.osti")
    source = (ROOT / "src/apps/osten/finder/Finder.cpp").read_text(encoding="utf-8")
    for state in ("open", "closed"):
        for vertex in ("a", "b", "c"):
            key = f"layout.list.disclosure.{state}.{vertex}"
            check(key in index and index[key][1] == "WLAY",
                  f"Finder list: missing indexed vertex {key}")
            try:
                x, y = map(float, values.get(key, "").split(","))
                valid = 0 <= x <= float(values["layout.list.arrow_hit_width"]) and (
                    0 <= y < float(values["layout.list.row_height"]))
            except (KeyError, ValueError):
                valid = False
            check(valid, f"Finder list: vertex outside stock hit strip or row: {key}")
            check(f'FinderDisclosurePoint("{key}"' in source,
                  f"Finder list: vertex has no drawing consumer: {key}")
    key = "layout.list.icon_frame"
    check(key in index and index[key][1] == "WLAY", "Finder list: icon frame not indexed")
    try:
        l, t, r, b = map(float, values.get(key, "").split(","))
        valid = 0 <= l < r <= 8192 and 0 <= t < b < float(values["layout.list.row_height"])
    except (KeyError, ValueError):
        valid = False
    check(valid, "Finder list: invalid icon frame")
    check(len(re.findall(r'Number\(\s*"layout\.list\.arrow_hit_width",\s*17,\s*1,\s*64\)', source)) == 2,
          "Finder list: disclosure drawing and hit strip must share the index key")
    print("Finder: indexed disclosure vertices, icon frame and shared hit geometry checked")


def validate_switcher_defaults() -> None:
    values = parse_manifest(BASE / "System" / "Interface.ostr")
    index = parse_index(BASE / "System" / "ResourceIndex.osti")
    source = (ROOT / "src/apps/osten/system/SystemExtras.cpp").read_text(
        encoding="utf-8")
    fields = (
        ("TEXT", "label.finder", "Finder"), ("TEXT", "label.unnamed", "Application"),
        ("NUMB", "row.label_inset", "24"), ("NUMB", "row.min_height", "18"),
        ("WLAY", "row.icon_frame", "1,0,17,16"),
        ("WLAY", "row.fallback_frame", "2,2,15,14"),
        ("WLAY", "divider.start", "0,5"), ("WLAY", "divider.end", "0,21"),
        ("WLAY", "fallback_frame", "6,4,23,20"),
        ("WLAY", "fallback_line.start", "7,8"),
        ("WLAY", "fallback_line.end", "22,8"),
        ("WLAY", "arrow.left", "29,11"), ("WLAY", "arrow.tip", "33,15"),
        ("WLAY", "arrow.right", "37,11"),
    )
    for kind, relative, default in fields:
        key = "switcher." + relative
        check(key in index and index[key][1] == kind,
              f"System switcher: missing {kind} index binding {key}")
        check(values.get(key) == default,
              f"System switcher: changed shipped default for {key}")
    check('apps[i].name == "Finder"' not in source and
          source.count("apps[i].finder") == 2,
          "System switcher: icon lookup must not use an editable caption")
    print("System: 14 indexed switcher defaults and caption-independent icon checked")



def validate_display_templates() -> None:
    # Dynamic consumers delegate to a literal substitution helper. Check
    # the shipped key/type/default even when the generic String() scan
    # cannot follow those indirect calls.
    groups = (
        ("System", "system/System.cpp", (
            ("TEXT", "diagnostics.tray.point_format", "{x}, {y}"),
            ("TEXT", "diagnostics.tray.size_format", "{width}x{height}"),
            ("TEXT", "diagnostics.tray.window_format", "{position}{size_label}{size}"),
            ("TEXT", "diagnostics.tray.frame_format", "{position} {size}"),
            ("TEXT", "diagnostics.tray.result_format", "{result})"),
        )),
        ("System", "system/AboutComputer.cpp", (
            ("INFO", "about.memory_format.gb", "{value} GB"),
            ("INFO", "about.memory_format.mb", "{value} MB"),
            ("INFO", "about.memory_format.kb", "{value} KB"),
        )),
        ("ResourceEditor", "resedit/ResourceBrowser.cpp", (
            ("TEXT", "browser.entries.dimensions", "{width} x {height}"),
            ("TEXT", "browser.asset.details_format", "{type}  |  {filename}  |  {bytes} bytes"),
            ("TEXT", "browser.pixel.heading", "{label}  |  {width} x {height} RGBA  |  paint with mouse"),
        )),
    )
    for app, relative, fields in groups:
        values = parse_manifest(BASE / app / "Interface.ostr")
        index = parse_index(BASE / app / "ResourceIndex.osti")
        source = (ROOT / "src/apps/osten" / relative).read_text(encoding="utf-8")
        for kind, key, default in fields:
            check(key in index and index[key][1] == kind,
                  f"{app}: missing indexed display template {key}")
            check(values.get(key) == default,
                  f"{app}: changed shipped display template {key}")
            check(f'"{key}"' in source and f'"{default}"' in source
                  and "OSTenRenderPresentationText(" in source,
                  f"{app}: missing runtime display template consumer {key}")
    print("11 indexed display template bindings checked")


def main() -> int:
    validate_osten_classic_decorator()
    for app in APPS:
        validate_app(app)
    check_native_catalog_bindings()
    check_typed_resource_consumers()
    check_file_panel_resources()
    check_editor_bindings()
    validate_pixel_canvas_defaults()
    validate_layout_canvas_defaults()
    validate_rectangle_preview_defaults()
    validate_finder_list_defaults()
    check_editor_status_resources()
    validate_composed_dialog("Finder", "dialog.rename")
    validate_composed_dialog("Finder", "dialog.info")
    validate_composed_dialog("System", "notification.center")
    validate_composed_dialog("System", "about")
    validate_composed_dialog("ResourceEditor", "browser.types")
    validate_composed_dialog("ResourceEditor", "browser.entries")
    validate_composed_dialog("ResourceEditor", "browser.menu")
    validate_composed_dialog("ResourceEditor", "browser.color")
    validate_composed_dialog("ResourceEditor", "browser.pixel")
    validate_composed_dialog("ResourceEditor", "browser.layout")
    validate_composed_dialog("ResourceEditor", "browser.asset")
    validate_composed_dialog("ResourceEditor", "editor.inspector")
    validate_global_menu("Finder", {
        "new_folder", "open", "rename", "get_info", "close",
        "select_all", "view_icons", "view_list", "arrange_name",
        "arrange_kind", "clean_up", "empty_trash", "toggle_popup",
        "system_folder_access",
    })
    validate_global_menu("ResourceEditor", {
        "open", "refresh", "quit",
    })
    validate_strip_order()
    validate_switcher_defaults()
    validate_display_templates()
    if errors:
        print("\nFAILED", file=sys.stderr)
        for error in errors:
            print("  " + error, file=sys.stderr)
        return 1
    print("\nIndex schemas and catalog bindings: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
