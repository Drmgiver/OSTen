# OSTen Native Application Compliance Audit
**Code inspection: October 21, 2026 | Target: OSTen Software Standard draft 0.2**

This is a **source-level audit**, not a certification. ResEdit, Finder and
System are **not yet fully compliant**. The last passing preview build (#39686115116) validates the earlier
resource-externalization fixes, not the additional typed index and
specialized editors staged for the next build. Only an updated
build and hands-on testing can establish their runtime behavior.

## Scope and evidence

- Standard: `docs/osten/SoftwareStandard.md`
- Native resource API: `src/apps/osten/OSTenResources.h`
- ResEdit: `src/apps/osten/resedit/ResourceEditor.cpp`,
  `ResourceBrowser.cpp`, `data/osten/resources/ResourceEditor/Interface.ostr`
- Finder: `src/apps/osten/finder/Finder.cpp`, `FinderActions.cpp`,
  `FileOperations.cpp`, `data/osten/resources/Finder/Interface.ostr`
- System: `src/apps/osten/system/System.cpp`, `SystemExtras.cpp`,
  `ControlStrip.cpp`, `AboutComputer.cpp`, plus window decoration code
  and `data/osten/resources/System/Interface.ostr`

## Section-by-section findings

| Requirement | Resource Editor | Finder | System |
| --- | --- | --- | --- |
| 1. User ownership and manageability | **Partial** — self-editing catalog, but incomplete UI exposure | **Partial** — visible resource catalog, code-defined components remain | **Partial** — catalog covers many elements, not the whole OS |
| 2. Universal, extensible editable resources | **Partial** — stable typed IDs now present; widget schemas and many graphical editors absent | **Fail** — icons and many keys editable, not all dialogs, controls or metadata | **Fail** — missing complete menus/notifications/decorator structures |
| 3. Self-contained visible application structure | **Partial** — executable in Applications; resource catalog in System Folder, not an application folder | **Partial** — system component by design, resources separately staged | **Partial** — OS component identifiable, resources separately staged |
| 4. Native interface conventions | **Partial** — native BWindow/BFilePanel but no per-app global-menu integration | **Partial** — Finder conventions work, shortcut collision validation incomplete | **Partial** — global menu targets Finder commands, no general active-app negotiation |
| 5. Owner control and transparent changes | **Partial** — Owner check, source-data edits, optional backups enabled by explicit setting | **Partial** — Owner lock applies, some operations still code-defined | **Partial** — menu/strip edits supported, some controls aren't exposed |
| 6. Legacy Haiku compatibility boundary | **Pass in scope** — unsupported binaries rejected rather than treated as native | **Pass in scope** — native Finder, compatibility not conflated | **Pass in scope** — system component, Haiku compatibility distinct |
| 7. Public formats and future extensibility | **Partial** — versioned typed index exists; field schemas and many editors absent | **Fail** — relies on application-specific keys and fixed asset dimensions | **Fail** — application-specific keys and partially hardcoded controls |

## Corrections included in the accompanying source change

1. **Resource Editor:** Migrate its new type browser, resource-list and
   pixel-editor window bounds, principal captions, backgrounds, selection
   colors and editable paint swatches into its own visible `Interface.ostr`
   catalog. Pixel swatch 00 remains an eraser; RGB swatches 01-15 are
   owner-editable.
2. **Resource Editor:** The interim property inspector exposes additional
   previously fixed labels. System and non-system documents continue to
   honor filesystem permissions and the Finder Owner workflow.
3. **Finder:** Move more error text, item metadata labels, folder naming,
   Trash confirmation text and window titles to `Interface.ostr`.
   The folder-name number suffix is constructed with a fixed printf format
   so edited labels cannot be interpreted as format directives.
4. **System:** Move notification failure and shutdown error text and
   titles into the System catalog.
5. **Shared resource reader:** Interpret documented `\\n`, `\\t` and
   `\\\\` escapes so editable one-line manifest values can represent
   multi-line dialog text without changing its display.
6. **Owner control:** Saving manifests, importing RGBA and pixel painting
   no longer *require* creating backups. Resource keys
   `editor.keep_backup` and `browser.pixel.keep_backup` default to
   `0`. Owners may set them to `1` for optional backup-on-save;
   failure to create a backup does not veto an otherwise permitted edit.
   Existing Undo/restore tools remain available when a `.bak` exists.

These changes are **necessary but insufficient** for compliance.

## Unresolved blocking work

### Resource Editor
- Typed resource IDs and a public, versioned index have now been added.
  Field-level schemas, a universal runtime registry and a complete
  application-facing API are still absent.
- All painted UI details, browser glyphs, pixel-canvas geometry, strings,
  fonts, icons, menu structures, file-panel settings, dialogs, notification
  and window behaviors are **not** resource-defined yet.
- Dedicated MENU sequence editing and RGB color editing now exist.
  Dialogs, layout controls, sounds, fonts, vector/HVIF, metadata and
  unknown typed resources still require specialized editors.
- Standard global menu integration is not implemented for ResEdit.
- The executable remains a single file under Applications, with
  its own resource catalog staged under System Folder. The shared
  reader now additionally supports self-contained third-party apps.

### Finder
- Unexposed user-facing dialog strings and some controls still exist in
  `Finder.cpp` and `FinderActions.cpp`. Resource support is not complete.
- Menus, shortcuts, and layouts have resources but require active-app
  consistency checks and full shortcut conflict validation.
- Not all Finder artwork and states are independent resources. Several
  visual fallbacks and window arrangements remain directly defined in code.

### System
- The global menu bar is Finder-command-oriented. Native applications
  cannot yet publish a complete active-app menu model through the Standard.
- SystemExtras, AboutComputer, ControlStrip, notifications, and the
  OSTenClassicDecorator retain non-resource-defined drawing and behavior.
- The resource catalog and API do not yet define fully editable menu,
  widget, sound and notification *structures* with stable IDs.

## Acceptance tests before certifying compliance

- Boot the resulting image; visually compare System, Finder, and ResEdit
  against the approved default desktop. No default artwork may change.
- Open ResEdit immediately, browse types and ICON assets, edit Trash,
  save without automatic backups, and verify Finder reloads edited pixels.
- Edit ResEdit's own type-browser title, caption, background, geometry
  and paint-palette colors; relaunch and verify the changes appear.
- Edit Finder dialogs, a folder's default name, and a shared shortcut;
  verify System and Finder show and use the same command mapping.
- Edit System notification text and an About/dialog resource;
  restart the affected component and confirm changes appear.
- Attempt to edit locked System Folder resources; verify Finder's existing
  Owner access rule. Verify an intentionally invalid but permitted
  appearance change is **not** blocked solely to protect the Owner.
- Install a third-party native OSTen application as a visible folder,
  browse all its types without editing ResEdit's source, and verify
  system-wide menu/window/shortcut integration.
- Verify stable resource IDs, public versioned schemas, full editor
  coverage, runtime error handling and cross-application conformance.

**Integration gate:** neither a green compile nor a working ICON editor
constitutes OSTen-native compliance. Keep draft PR #1 unmerged until
the Owner approves the implementation and the required tests pass.

## Additional progress in current draft

- The `ResourceIndex.osti` format and portable reader have been added;
  type, stable ID, display label and image dimensions are now indexed
  for all existing manifest keys and Finder artwork.
- The resource browser consumes these indexes rather than relying on
  hardcoded asset dimensions for OSTen's indexed resources.
- Resource Editor now has purpose-built `MENU` and `COLR` windows.
  Their visible labels and frames are Resource Editor resources, so
  basic self-customization extends to the new windows.
- A documented application-local catalog path and indexed-resource
  preflight test support future third-party native applications.
- **This does not close the audit.** Full resource schemas, dialog
  construction and editing, system-wide active-app menus, sound/HVIF
  editing, packaging and comprehensive OS resource coverage still block
  compliance.

## Resource-composed dialogs milestone (October 31, 2026)

**Implemented on the draft branch; not yet a full compliance signoff.**

- Introduced a single publicly documented \`OSTenDialogLayout.h\`
  runtime builder for resource-declared text controls, labels, buttons,
  and list views. Actions remain explicit stable IDs bound by the app.
- Converted Finder's Rename window and System's Notification Center to
  the **same runtime builder**, removing their source-defined layouts
  and visible control lists.
- Implemented a graphical editor in ResEdit for structured \`DLOG\` and
  \`NTFY\` \`.controls\` resources, with selection, dragging, resizing,
  Revert, and an atomic grouped Save preserving the target's permissions.
- Added a pre-build test that checks control ordering, types, frames,
  captions, stable index declarations, and associated action IDs.
- **Remaining compliance failures**: many Finder windows and dialogs,
  System accessories, Control Strip, global menu active-app integration,
  OS window decorator, Resource Editor's own remaining interface elements,
  complex controls, fonts, sounds, cursors/HVIF and full app packaging.
  A green CI build verifies the included test gates, not exhaustive
  conformance or hands-on GUI behavior.

Do not merge until the Owner approves and remaining standard requirements
have been independently verified.

### ResEdit self-composition extension

Resource Editor now constructs its type-browser and resource-list
windows through the shared native control factory as well.
Their controls have owner-editable type, ordering, caption reference,
action binding and frame alias metadata. The graphical layout editor
supports \`frame_key\` references to existing geometry values, avoiding
duplicate resources. This is a concrete self-editing milestone; other
ResEdit windows, advanced controls and the global menu still require
conversion.

## Active-app global menu milestone (October 31, 2026)

- System now queries the foreground application's native menu model
  using the public \`OSTenGlobalMenu.h\` protocol. It displays the
  application's own File/Edit/View/etc. sections beside the OSTen
  system menu and dispatches selected stable command IDs back to
  the publishing application.
- Finder and ResEdit publish their owner-editable menu model through
  the same API. Labels, section and item order, and shortcuts live
  in each application's \`Interface.ostr\` and \`ResourceIndex.osti\`.
- The System Control Strip now accepts owner-selected subsets and
  reordered/duplicated module IDs rather than automatically forcing
  all seven modules to reappear. No safety-mode limitation is imposed.
- New pre-build tests verify published menu models, indexed commands,
  one-character shortcut uniqueness within each native application,
  and the Control Strip's chosen module IDs.

**These changes do not certify compliance.** Dynamic menu presentation,
keyboard routing and focus transitions require interactive boot tests.
Further complete resource conversion, advanced resource editors,
self-contained native app packaging, and extensibility tests remain.

## Finder Get Info conversion (October 31, 2026)

Finder's Get Info interface has been converted from a fixed Haiku
\`BAlert\` to a native, resource-composed window with a selectable
scrolling information pane and a Close button. The dialog's window,
controls, labels, layout and colors are editable resources. The same
ResEdit graphical layout editor handles its \`dialog.info.controls\`
entry. This closes a particular Finder violation but **not** the
remaining hardcoded folder, desktop, file-operation and contextual UI,
nor the incomplete System/ResEdit coverage.

## Native artwork coverage milestone (October 31, 2026)

- ResEdit's legacy graphic importer now enumerates `ICON` and
  `IMAG` entries from any native app's standard resource index,
  instead of relying on a hardcoded nine-asset System/Finder table.
- Owner permission queries now use the actual artwork file path.
  Modifying a standalone app's resources does not incorrectly require
  the System Folder unlock.
- The three compiled OSTen System graphics were decoded byte-for-byte
  into indexed, installed, editable `.rgba` assets. No source art
  was redrawn, recolored or substituted.
- More full application resource coverage remains outstanding:
  cursors, advanced vector graphics, additional dialogs and native
  window chrome, sound formats, and extensible non-built-in modules.

This work improves standards compliance but does **not** certify the
three applications as fully compliant.

## ResEdit strings and permission-preserving saves

The legacy property editor's principal alert, status and diagnostic
strings now have explicit indexed resource entries. CI verifies that
literal `EditorResources().String("editor.status.*")` and
`editor.alert.*` references correspond to bundled editable keys.

Resource Editor's legacy manifest and image importer, and its graphical
pixel editor, now preserve the original file permission bits when
performing atomic save replacements. This preserves Owner-selected file
access settings rather than silently imposing temporary-file modes.

**Not a complete Resource Editor compliance signoff.** The remaining
custom canvas, inspector controls, advanced resource editors and
unconverted windows still need the universal runtime resource system.

## Composed dialog authoring milestone (November 1, 2026)

The graphical layout editor can now add, remove, reorder and edit
the type/caption/action of controls in resource-composed dialogs in
addition to drag/resize. Additions receive typed stable IDs in the
public resource index. The common loader accepts checkboxes, sliders,
and registered application-specific factories. Finder Rename/Get Info
and ResEdit's browser use declared types when casting returned
controls, so intentionally changing the control type doesn't cause an
unsafe C++ downcast.

**Not yet complete:** Many native windows still use direct C++ view
construction. There is no cross-file transaction for adding manifest
and index entries, nor full GUI integration tests for all edit flows.
Native System window decorations, Control Strip internals, additional
Finder controls and several special resource types remain outside the
universal composed-control path. Full-standard compliance still fails.

## Control Strip resource module IDs (November 1, 2026)

System's Control Strip no longer enforces a compiled seven-slot module
table. `strip.module.order` accepts named, repeatable resource IDs, and
the descriptor for each module is read from editable keys
`strip.module.<id>.name`, `.label`, and `.summary`. The Settings
module identity comes from `strip.module.settings_id`; it no longer
depends on its position in a fixed array. Missing descriptors display
the Owner-supplied ID and a configurable fallback summary.

This makes module presentation extensible without modifying System C++.
**It is not yet a native executable Control Strip module plugin
protocol**; dynamic module code loading, permission contracts and
lifecycle APIs still need to be implemented.

## Composed window-frame editing (November 1, 2026)

ResEdit's graphical layout canvas now outlines the selected dialog's
resource-defined **outer window frame**. Dragging the title region
repositions it; dragging the lower-right handle resizes it.
The side inspector also accepts direct left, top, right, bottom
coordinates. Edits save to the actual frame resource key for Finder's
Rename/Get Info and Resource Editor's own browser windows. For System
notifications an explicit `notification.center.window_frame_key` alias
binds the window's existing `notification.window_frame` resource.

Edits remain Owner-controlled, while the loader consumes saved geometry
on application restart. Large windows may extend beyond the current
preview canvas; scrolling and whole-window live preview are still
future improvements. Full conformance requires conversion of all
remaining native C++-defined windows.

## Legacy Resource Editor inspector composition and cross-component text (November 12, 2026)

The older Resource Editor property inspector is now instantiated through
`OSTenCreateDialogControls` rather than a fixed constructor full of
BButton/BStringView/BTextControl view layouts. Its 19 visible controls are
declared in `editor.inspector.controls` with stable resource identifiers,
types, frames, captions and action bindings. The existing artwork menu
and rectangle-preview canvas are registered custom widget factories,
available to the same loader that powers native Finder dialogs.

The Owner can now open `editor.inspector.controls` in ResEdit's layout
designer and remove, reorder, resize or replace its controls without
recompiling the inspector. Expected types are verified before casts.
If a required widget is intentionally absent, the modified window still
appears but editing operations are disabled rather than dereferencing
the missing widget. This is an implementation reliability constraint,
not a developer-enforced prohibition on changes.

Additional Finder System Folder access/error messages and inline rename
diagnostics now load from Finder resources. System's notification detail
strings, list formatting and 22 native tray diagnostics fields now
load from System resources. The catalog indexes cover these additions.
ResEdit preview instruction colors and positions are also Owner-editable.

**Remaining blockers:** universal conversion of Finder windows, System
About/Control Strip rendering and menus, ResEdit's pixel/menu/color
editors and painter internals; format-specific vector/audio/cursor
editing; cross-file atomicity between manifest/index when adding keys;
and actual interaction testing after boot. Compilation alone never
certifies the standard.

## About This Computer native control composition (November 12, 2026)

System's running-application list in About This Computer is now declared
through `about.controls` with a typed `list`, a frame-key alias to
`about.app_list_frame`, and a resource-defined background. The
`AboutComputerWindow` requests the view from the universal native
control loader instead of constructing a list and its scroll view
directly in C++. It checks the declared type before casting; removing
or retyping the list leaves the rest of the About view usable rather
than crashing.

The native-resource preflight now validates the About control schema.
The overview's custom-drawn statistics, memory visualization and
wordmark still require complete independent resource composition and
graphics editing to meet every aspect of the standard.

## Menu and RGB editing window composition (November 12, 2026)

Resource Editor's native Menu Editor and RGB Color Editor now request
their visible controls from the universal `OSTenCreateDialogControls`
loader. Their ordered control IDs, types, frames, captions and commands are
editable and indexed in Resource Editor's own public resource catalog.
The color preview uses a registered native `color_sample` factory;
RGB sliders expose their range and hash-mark styling as resource fields.
Changes to these `.controls` sequences can be made in the graphical
dialog layout designer without editing C++.

If the Owner intentionally removes or retypes a required data-entry
control, the editor's operations are disabled instead of making an unsafe
downcast. The Owner's edit itself is not prohibited or reversed.
Catalog/index preflight validates both new default dialog schemas.

**Still not full compliance:** Pixel Editor's canvas/palette drawing,
resource-type specific editors (audio, cursors, vectors, metadata), remaining
System/Finder custom UI, native executable Control Strip modules,
cross-file manifest/index transactions and live post-boot GUI tests remain.
No merge or certification before Owner approval and verification.

## OSTen Classic decorator naming (November 12, 2026)

The OSTen-native window decorator, its C++ classes, add-on path, build
target, installed image target and app_server default lookup are now named
`OSTenClassicDecorator`. The publicly displayed style is **OSTen Classic**.
Window chrome, colors and drawing behavior are unchanged. The preflight
checks that all core identity bindings agree. This rename does not confer
full standards compliance or settle any separate intellectual property issue.

## Pixel Editor native control composition (November 12, 2026)

Resource Editor's pixel-artwork window now instantiates the artwork
canvas, status line, and Save/Revert/Undo buttons from the public
`browser.pixel.controls` resource sequence. Its five controls have
indexed stable identifiers, editable types, frames and action bindings.
The `pixel_canvas` custom factory receives its current artwork data
through explicit per-composition context instead of a process-global
singleton. The same context API is available to future specialized
native resource widgets.

Owners may edit or remove any declared control. Missing/retyped canvas
or status controls disable the affected editing operations without
silently reinstating them. The graphical dialog editor also exposes
this window's outer frame through `browser.pixel.window_frame_key`.
The resource preflight validates the newly composed Pixel Editor.

**Remaining:** pixel canvas internal palette/checker geometry and line
colors, remaining custom-drawn resource types, System/Finder coverage,
application module protocols, and real booted GUI interaction testing.
This is not complete OSTen Software Standard compliance.

## Pixel Canvas palette, checker and positioning coverage (November 12, 2026)

Resource Editor's pixel-artwork painter now reads its paint origin, paint
scale limits, checkerboard colors/size, grid threshold/color, canvas border,
label positions/colors, sixteen-swatch palette origin/columns/spacing/size,
selected/normal outlines, eraser diagonal, and 1:1 preview position/scale
limits from 29 indexed owner-editable resources. The shipped defaults retain
the approved appearance. Painting, swatch highlighting and mouse selection
share resource-derived rectangles rather than having different hardcoded hit
areas, including after an Owner moves the palette. The native preflight
validates the default types, RGB triples, points, and numeric values.

These data changes do not alter image file formats or force backup/recovery.
Remaining gaps include complete import/export for other asset formats,
font/audio/cursor/vector editors, cross-file resource transactions,
additional Finder/System native UI, and booted interaction tests.

## Graphical dialog designer self-composition (November 18, 2026)

The Resource Editor's graphical layout designer now builds all 15
controls through the common `OSTenCreateDialogControls` API.
Its preview canvas is a registered `layout_canvas` factory receiving
the editor's live handle collection and outer frame as context.
The seven operation buttons, text inspector fields, hint and status
are declared in indexed, owner-editable `browser.layout.controls`
records. The five text-field dividers are editable numeric resources.
The outer window frame uses `browser.layout.window_frame_key`.

A missing or retyped essential field prevents the editor operations
from dereferencing an invalid pointer; it is not forcibly restored.
The native catalog validator checks the default composed control set.

This removes an important Resource Editor self-editing blocker,
but full-standard compliance still requires additional resource formats,
System and Finder coverage, multi-file resource consistency and
interactive testing after boot.

## Native indexed binary-asset editing (November 18, 2026)

Resource Editor now discovers file-backed native `SOUN`, `CURS`,
`VECT`, and `FONT` resource types from public resource-index IDs.
Supported file suffixes include WAV/AIFF/OGG/FLAC, CUR/CURSOR,
HVIF/SVG, and TTF/OTF respectively. The binary file is stored beside
the app's `ResourceIndex.osti`, with the filename stem matching its
indexed key and its indexed image dimensions set to zero.
The editor displays the asset type/name/size and allows direct
replacement using a native file picker, a streaming bounded copy,
atomic destination rename and original permission-bit preservation.
System Folder edits still require the Owner's Finder unlock.
No compulsory backup is created and executable files are never patched.

The replacement window is resource-composed, with editable fields,
captions, positions and action ID. Unknown extensions/types remain
opaque and use the generic property inspector. Native consumers of these
files are responsible for decoding them, and this milestone does not
implement in-app sound playback or font/vector drawing. Full-standard
signoff still requires all native application resources, complete
versioned schemas, application packaging and interactive verification.

## Self-editable native resource browser list items (November 18, 2026)

The native type and entry browser rows now render their frame geometry,
row heights, text positions, selection highlights, glyph backgrounds
and foreground colors from 27 indexed owner-editable resources.
Default values preserve their original appearance. Type counts and
resource ID descriptions are assembled with static numeric formats and
editable text fragments, preventing owner-supplied captions from
being treated as printf directives. This extends self-customization
beyond the Resource Editor windows to the browser content itself.
The complete standard still requires other native UI, resource
transactions, application module protocols and GUI interaction tests.

## Strict typed-resource index parsing (November 18, 2026)

The public header-only typed index reader no longer silently skips bad
records. It rejects truncated or oversized lines, duplicate resource IDs
or keys, invalid type/key syntax, bad dimensions and missing labels.
A failed parse does not replace a previously loaded complete catalog.
Portable host regression tests now exercise these failure cases before
the cross-compiler build. This improves reader correctness but does not
resolve multi-file manifest/index atomicity or full native GUI compliance.

## Resource-defined graphical layout-preview geometry (November 18, 2026)

The layout designer's custom canvas now derives the preview origin,
window title divider, resize-handle sizes, hit padding, control labels,
minimum resize dimensions and handle/label colors from 15 indexed
owner-editable resources. Rendering and mouse selection share
`_WindowRect`, `_ControlRect`, `_WindowResizeHandle` and
`_ControlResizeHandle` helpers, so changing the appearance or position
does not silently strand its corresponding input target.

Shipped defaults reproduce the previous geometry and appearance, and
the resource preflight validates typed default values and that
drawing/selection reference the same helper paths. These changes
address the Resource Editor's own designer canvas, not the remaining
System, Finder or cross-file transaction compliance gaps.

## Cross-component catalog coverage and live acceptance

The catalog preflight now fails if a literal Finder, System, or ResEdit
UI resource lookup lacks a packaged editable entry. This includes the
family, style, and size keys for named fonts. Empty font overrides keep
the original host defaults. System's expanded clock format is indexed,
and five ResEdit browser alerts now use its indexed shared OK caption.

This is a source-level guard, not proof of complete resource exposure:
dynamic keys, native controls constructed outside the resource composer,
and format-specific editor behavior still need separate coverage.

For each candidate build, use a disposable writable OSTen VM and open the
installed Finder, System, and Resource Editor through ResEdit's normal
Open dialog. For each, browse its types, change a text resource and a
non-text resource with the appropriate editor, save, and relaunch the
owning component (or reboot for System). Confirm the changed UI and that
ResEdit reopens the same values under the original IDs. Exercise a Finder
icon or dialog, a System clock or notification, and ResEdit's own window
or alert. Include a locked System Folder refusal, an Owner-unlocked
save, and a clean default-image check. Record the image SHA, test steps
and screenshots. Do not substitute index/boot CI for this interaction.

### Finder list header and guest launch verification

Finder's list-header text inset and baseline, column divider inset, and sort
mark dimensions and positions are indexed layout resources. Existing defaults
retain the stock appearance. The guest ResEdit launch check uses Finder's
native View > as List command to avoid OCR on wrapped icon labels; it verifies
the selected Resource Editor row before invoking Open. Launch verification is
still separate from saving, reopening, and relaunching edited resources.

### System application-switcher resources and chooser-transition test

System's switcher exposes its built-in Finder and unnamed-app captions, menu
row measurements, icon/fallback frames, divider, and disclosure arrow as
indexed text, number, and layout resources. Finder identity is determined by
application signature, not the editable caption. Factory values retain the
existing appearance; the label inset controls both sizing and drawing.

The guest launch smoke recognizes the native Open title with file-list
evidence, dismisses it using the system Escape shortcut, and requires the
chooser title to disappear while the Resource Types browser is visible.
The OCR regression is checked using actual launch output. This verifies only
the chooser-to-browser transition; it does not verify a resource write.

### Installed catalog guest smoke

The preview now follows the verified Resource Types window through its own
Open control, into the installed System Folder, and selects the installed
Finder rather than a fixture file. It expects Finder's Resource Types window
and opens the TEXT group. Each transition preserves its guest screenshot and
OCR, including a distinct stage for an unsupported or missing catalog.
This is a read-only guest test, not an edit/save/relaunch acceptance result.

## December 30 resource-editability acceptance matrix

The Owner's current acceptance is narrower than the complete Software Standard:
all non-executable user-facing Finder, System and Resource Editor resources
must be indexed, discoverable, editable by ResEdit and consumed after save
and restart. Active-app menu latency, third-party packaging, bundled Haiku
application conversion and executable plugin protocols are separate work.
This does not remove menu/shortcut **resource editability** from the scope.

Exact draft run [52634784217](https://github.com/Drmgiver/OSTen/actions/runs/52634784217)
(head 52080a4) verified three independent native resource round trips:
Finder TEXT `label.context.rename` (214012b4), System INFO
`about.title` (cbf9fad7), and Resource Editor TEXT
`browser.types.title` (38c50dad). The latter's actual cold-boot browser
title was `reseditprobe`, and its reopened inspector retained that value.
System's no-Save control also retained `About OSTen` after cold boot.
These are representative resource edits, not evidence that every type or
all UI literals have been covered.

The installed typed indexes currently contain 221 Finder, 309 System and
652 Resource Editor entries (1,182 total). Their per-owner coverage is:

| Type | Finder | System | ResEdit | Verified interaction / next representative test |
| --- | ---: | ---: | ---: | --- |
| TEXT | 21 | 52 | 364 | Finder context and ResEdit startup titles verified; sample additional dialog captions |
| INFO | 0 | 33 | 0 | System About title verified; numeric metadata and formatting remain |
| COLR | 46 | 40 | 34 | Dedicated editor; System About paper round trip staged below, other owners pending |
| ICON | 6 | 1 | 0 | Pixel editor; Finder Trash state and System icon persistence pending |
| IMAG | 0 | 2 | 0 | Pixel editor; System wordmark persistence pending |
| MENU | 25 | 30 | 6 | Sequence editor and property inspector; native order, label and exact dispatch pending |
| KEYS | 5 | 0 | 3 | Property inspector; native command mapping and conflict behavior pending |
| DLOG | 68 | 24 | 31 | Layout editor for .controls, inspector for fields; actual dialog relocation pending |
| NTFY | 0 | 10 | 0 | Layout editor for .controls, inspector for fields; native notification pending |
| WLAY | 37 | 41 | 155 | Layout editor for .controls, inspector for other fields; native geometry pending |
| FONT | 6 | 27 | 0 | Property inspector; font family/style/size runtime effect pending |
| CTRL | 0 | 32 | 0 | Property inspector; Control Strip presentation pending |
| NUMB | 7 | 17 | 59 | Property inspector; numeric geometry and appearance consumption pending |

The new independent System COLR route is deliberately **not** marked
verified until its guest succeeds. It opens the native About window and
checks the original paper RGB (242,242,238), uses the installed System
COLR browser to locate `about.color.paper` (19c13462), checks the color
editor's preview, attempts a locked Save and reloads the unchanged value,
then explicitly unlocks through Finder. It saves (0,242,238) using the
native red slider, reloads the manifest via Revert, shuts down through
System and reboots the same disposable overlay. It must observe the
unchanged About title and native body plus exact changed RGB in three
separate paper regions, then reopen the same stable COLR entry and verify
the RGB preview. No product resource or default appearance is changed.

Source audit remains open: literal-binding preflight covers known indexed
lookups, but dynamically generated keys, direct view/draw construction,
fallback art, window controls and runtime behavior still need examination.
A type count or green representative test cannot establish all-resource
coverage; record further source gaps and actual owner-consumption tests.

December 31: run 52813080955 passed the preceding text, lock and cold-boot
tests. The new COLR test reached the correct native editor and original
RGB preview, but stopped before any edit because its title tab displays
`about.color.paper — Color E...`. The recognizer now requires the exact key
and full or observed truncated title in the tab itself. All independent
RGB labels, hint, status, buttons, uniform pixels, locked Save, unlocked
Save, reload and cold-boot native consumption checks remain required.
The corrected recognition is replay-tested against the actual guest frame;
a fresh guest run is still required for the new COLR acceptance.

The subsequent run 53014536737 advanced through the exact dedicated
editor preview at RGB (0,242,238). The actual guest screenshot shows the
native locked Save denial, centered on the Color Editor window rather
than the screen. The acceptance recognizer now uses the witnessed
parent center for this alert only, retaining its full native perimeter,
exact lock message and single OK button. Other centered alerts keep
their original checks. Revert/readback, Owner save, and cold-boot
consumption remain unverified until the fresh guest route completes.

January 1: run 53054142805 confirmed the actual native locked COLR
Save denial, dismissed it, then used Revert to reload the original RGB
(242,242,238) from the installed manifest. The next stop was Finder Owner
unlock selection: the Special menu was visibly open, but the wide OCR
region included the underlying System Folder icon and missed the access
command. The recognizer now requires all three exact isolated menu rows
and locates the access command solely within its row. Replayed on all
five actual Finder unlock menu frames from this run, including the failed
color path. The complete unlocked Save, readback and reboot remain pending.

Run 53106591145 rebuilt and booted successfully, but stopped in the
Finder acceptance route before any edit: whole-screen OCR of the initial
Open chooser contained the exact Resource Editor: Open title and Modified,
Size and Kind, but omitted the Name heading. Initial launch now uses the
same title-anchored, isolated Name and Modified heading checks already
used for navigating the native chooser. Host tests require both headings
and the exact title, not just partial whole-frame text. The run's
diagnostic download was unavailable; the exact failure annotation was
retrieved, but fresh guest evidence is required.

To avoid a single recognition failure preventing all other acceptance
routes, the preview workflow builds once and distributes that exact image
to seven independent VM jobs, each with its own disk/overlay. Each verifies
the source SHA, build flags, and raw image digest before exercising its
unchanged native boot or edit route. The aggregate retains the previous
required status and diagnostic artifact name, requires every matrix job
to pass and checks every route's provenance, matching image digest, screenshots and
serial evidence. Failed runs preserve per-route diagnostics and report
native failure-stage annotations. This is a CI acceleration, not a
relaxation of any user-facing compliance requirement.

Run 53119267446 verified the parallel image distribution and evidence
aggregation: seven routes received the same raw digest and the boot route
passed. The aggregate correctly rejected six failed edit routes. All six
stopped before any edits at the initial Open chooser; SHA-verified combined
artifact 18395045549 shows the Name and Modified headings on screen.
Whole-frame OCR located the title at (416,104) because it included the
title handle, shifting the old narrow heading crops to the left. The actual
headers were (461,182) and (722,182). The recognizer now locates the two
exact column words within a title-relative header strip, verifies spacing
and baseline, and derives the navigation anchor from the actual headings.
It does not accept approximate labels or fall back to blind input.

Four lossless, real guest screenshot fixtures cover the failed centered
launch panel and the previously successful reopened, System Folder and
ResEdit self-manifest choosers. CI now replays these before the expensive
build, including rejection of obscured title or column labels. The new
recognizer was also replayed against the six failed launch panels and
previous successful navigation frames. These are host screenshot replays,
not fresh VM acceptance; the unlocked COLR Save and reboot still require
new guest evidence.

### Typed consumer audit and first native System COLR save

Run 53131264888 passed six of seven isolated boot/edit routes, including
Finder, System, and ResourceEditor text persistence and the paired no-save
control. The seventh reached the exact `about.color.paper` ID 19c13462,
changed it to (0,242,238), correctly refused locked Save, reloaded the
original value, then saved and reloaded the changed RGB after Owner unlock.
The SHA-verified evidence archive 18398704399 shows all these actual
screens. The test stopped at clean shutdown, not the save: the menu was
open with its three correct rows, but broad OCR included the background
Finder title. No cold-boot color claim yet. Native System menu verification
now recognizes the exact About, Restart and Shut Down rows independently
and locates the requested command only inside its row. Replayed all seven
captured power/About menu images and rejected closed/background frames.
Four further lossless real screenshot fixtures now validate locked and
saved RGB readback and the precise System menu before a new build.

Catalog audit: 57 previously TEXT-indexed nontext resources now appear in
the proper type groups, without changing any existing resource ID, key,
label or value. System has six decorator RGB resources and 12 decorator/
clock layout values retyped; ResourceEditor has 30 colors (including all
15 editable palette slots), seven layout values and two numeric backup
preferences retyped. COLR entries now reach the dedicated native RGB
editor instead of the text-property path. Window bounds, canvas frame
and inspector dividers are discoverable as WLAY; backup preferences as
NUMB. Added the two formerly unindexed decorator tab text colors as
COLR, with new stable IDs 066cd9e5 and 76555c10 and the stock light UI
defaults (0,0,0) and (80,80,80); older catalogs without these overrides
still inherit the existing native fallback colors. This keeps the shipped
classic appearance while allowing intentional changes.

The source check now tests the semantic type and value of literal numeric,
RGB and geometry consumers, including catalog aliases and the System
decorator, plus the dynamic palette keys, composed control frame aliases,
inline frames, dividers and font fields. It explicitly resolves Finder's
System-owned global bar height. This validates 91 Finder, 136 System, and
200 ResourceEditor numeric/color/geometry bindings, alongside the separate
font checks. Missing or mistyped bindings fail before the expensive build.
The total is now 1184 indexed resources (221 Finder, 311 System, 652
ResourceEditor). This source-level conformance check does not prove each
individual resource's guest write, reload, or native visual effect.

### January 1: composed control defaults and ResourceEditor RGB self-edit gate

Run 53145022636 rebuilt the typed catalogs and passed five isolated routes
(Finder text round trip, boot, System locked INFO, System no-save control,
and System INFO write/cold boot). All seven provenance records name the
same image digest. The combined archive 18405860850 was SHA-verified.
The self-title route stopped on the highlighted row after the locked
attempt: the exact key and ID are visible but sparse OCR omitted the
selected row. The System color route stopped at the *initial stock About*
body OCR, before any edit, not a persistence regression. Its screenshot
shows the unmodified title, body and all three original paper patches.
The preceding run's actual System RGB Save/Revert remains verified.

The selected-row locator now recognizes the full stock highlight span,
then requires independent exact key and ID line witnesses; highlight alone
is insufficient. The native About body check uses narrower single-line
regions and two interpolation methods, retaining exact text and separate
uniform RGB checks. Three actual lossless screenshot fixtures exercise
the failed frames and untouched ResourceEditor startup, with wrong ID
and wrong RGB negative checks before the build.

Added an eighth independent acceptance route, ResourceEditor COLR
`browser.types.background` (3c959cc1). It witnesses the unchanged startup
title and blank list with the original background in three independent
patches, locates its exact stable indexed key, exercises locked denial,
Revert, Owner unlock, Save to (0,239,237) and Revert/readback through
the actual native Color Editor. After clean shutdown and a cold boot
on the same disposable overlay it must observe the changed native
startup background and reopen the exact stable COLR entry. It is staged,
not yet verified in a guest.

The shared dialog composer previously used unindexed fallback defaults
for 35 existing button default states and four list backgrounds.
These 39 controls now carry explicit NUMB or COLR resources preserving
the exact existing false/white defaults. Added the Color Editor preview
border as COLR (c69922cc), preserving the original (40,40,40).
The typed-consumer gate checks every displayed composed control's
implicit numeric and RGB properties as well as existing frame aliases.
All existing index entries, IDs, labels and manifest values remain
unchanged. The new total is 1224 (222 Finder, 313 System, 689 ResEdit).
No change to the Owner permission model or mandatory backup behavior.

### January 1 — native color persistence, artwork acceptance and safe writes

Exact draft 2427bf533fc3d9a3d7f9b27b09f4c5288a78e96f, PR run
53158794637 (verification commit a57e10bc2c458ea213e528bb1541d98adcb46330,
raw SHA-256 ea16152bd7f5cd29b1e8ffa8e74fbe97a5598512c8d961796b1b1c944062ce25):
seven of eight separate guest routes passed, including native System About
paper and ResourceEditor browser background COLR edits. Both proved locked
denial, saved/readback after intentional Owner unlock, successful clean
shutdown, exact new RGB in the actual owner UI on an independent boot, and
the same stable resource ID in the native editor on that boot. The remaining
self-title route saved but stopped in screenshot recognition before reopening.
Its actual selected TEXT row and adjacent stable IDs were present; the crop
cut through the first/last visible row. Full exposed row replay now passes
with exact key and ID recognition, not merely a selected highlight.

A ninth independent Finder ICON smoke is staged: open installed Finder ICON
trash-empty (6fc88f69), verify the 48x48 RGBA editor and stock pixel witness,
paint a small distinctive opaque red block in the native pixel editor,
attempt locked Save and Revert, unlock intentionally, paint/save/reload,
clean shutdown, verify the actual desktop Trash icon has the distinctive
pixels and untouched surrounding artwork, then reopen the same stable ID.
This route uses a new isolated writable overlay, never the existing user's
image. The stock desktop witnesses replay on actual guest frames; the
new native pixel-edit route still needs a fresh VM run.

Pixel Save now stages complete binary bytes with original permissions and
atomically replaces the resource, never renaming the original out of the
way. Optional backups copy the prior bytes; no backup is generated by
default. Save declines an outdated editor snapshot and keeps the unsaved
canvas intact so the Owner can choose Revert. The new conflict message is
itself indexed TEXT. Host tests cover stale snapshot, wrong dimensions,
default no-backup, explicit backup, and injected failures before either
rename. This is a process-local save serialization, not an OS-wide lock
against arbitrary external writers. Further work remains: Undo behavior,
other graphics, menu/geometry and remaining resource types. Current native
catalog count: 1,225 (222 Finder, 313 System, 690 ResourceEditor).

### January 1 — native ICON verified; safer property/Undo and MENU coverage

Exact draft `7b7096896e8e6f1d868d7af7b9199f191d9b2a26`, PR run
53173082564, verification commit a901b15d32282ce87f0dcfeeff27e08f6c5317e4,
raw SHA-256 f94534f101eb249454c510c1ef910f4b9ff244394e6bde3e4b39bc8b67239e53:
eight of nine distinct guest routes passed. Finder's installed Trash ICON
was changed in the native editor, denied while locked, saved and reverted
after Owner unlock, verified as changed pixels in the actual Finder desktop
after a clean boot, and reopened by unchanged stable ID. ResEdit self-TEXT
also completed its native cold-boot check. System INFO and COLR, Finder TEXT,
boot, and the paired unchanged System control passed. Self-COLR saved and
reloaded on its first boot, but its independent QEMU process remained at the
native boot splash: 30 readiness observations over 150 seconds recorded
unchanged IDE read and write counters. This is a boot failure, not evidence
of a successful color round trip; the preceding exact build's self-COLR
round trip passed. No screenshot acceptance condition has been relaxed.

The draft now shares one process-local publication lock, compares an exact
loaded manifest snapshot before writing, and retains a stale editor's draft
so the Owner can reload or discard it. TEXT/INFO property saves on indexed
catalogs use grouped value/index publication; keys already in an indexed
catalog retain stable identities, and a new field receives its stable ID.
The legacy unindexed inspector still supports complete document editing.
MENU, COLR and DLOG saves check the same loaded document snapshot; edits to
another field may require a deliberate Revert rather than silently
overwriting a later revision. This is deliberately conservative and is
not an operating-system-wide lock against unrelated external processes.
New known menu, layout, dialog-control and numeric fields receive the
corresponding type rather than all becoming TEXT.

Optional backup copies do not remove the live file, and backup failure
does not prevent an otherwise permitted write. Pixel/manifest Undo explicitly
stages both versions, keeps the live path present, and rolls back the first
replacement if the second fails; in a double-failure it retains the other
version at an identified recovery path instead of silently deleting it.
Artwork imports preserve original mode and verify expected dimensions.
Host failure-injection tests cover missing/malformed artwork backups,
stale snapshots, both swap replacements, rollback failure with a retained
recovery file, and repeated explicit Undo. A manifest backup may contain
fewer keys than the present index; the unused stable IDs are retained.
These are ordinary filesystem failure guarantees, not a power-loss
transaction across two files.

A tenth separate guest route is staged for Finder MENU `menu.view`
(ID 1e29e935): reorder View's first two command IDs using the native menu
editor, prove locked denial and unchanged Revert, intentionally unlock and
Save/Revert, then cold boot and verify the actual global View menu's new
order and dispatch `as List` to a real Finder window before reopening the
unchanged stable resource ID. The new stock menu OCR gate is replayed on
a lossless actual guest frame and a two-row transplant with negative order
checks; the new guest editor route itself still needs a native run. The
current packaged catalog contains 1,229 typed resources (222 Finder,
313 System, 694 ResourceEditor). Remaining work includes specialized
geometry and dialog editing acceptance, comprehensive default/resource
audit, remaining asset types and whole-scope verification.

## Jan 1, 2027 — Display-template resources and DLOG witness follow-up

The direct formatting audit found two presentation-only gaps: System's
About memory labels contained hardcoded GB/MB/KB suffixes and the
ResEdit pixel editor contained a hardcoded status/painting instruction.
These now use four stable indexed entries (three INFO, one TEXT).
The default strings and numeric precision remain unchanged; the owner
can edit the visible unit formatting and painting instructions without
recompiling. The supported tokens are `{value}` in memory templates
and `{label}`, `{width}`, `{height}` in the pixel title template.
They are replaced once, as literal data, not executable printf strings;
unknown tokens remain text and over-limit output falls back to the
stock template. Host tests cover token boundaries, reordering, repeated
tokens, percent signs, non-recursive substitution, and atomic refusal of
oversize output. The native Finder ICON route already checks the
default complete paint instruction. Native changed-template behavior is
not yet verified.

There are now 1,271 indexed entries: Finder 222, System 316, ResourceEditor
733. This count is the inventory of discovered resources, not a measured
percentage of every hardcoded interface path or native round trip.
The separate explicit DLOG guest evidence and remaining work are
recorded in NativeLayoutAcceptance.md.

### January 1 late — ResEdit asset and artwork presentation

Two more indexed TEXT resources expose the artwork dimensions
`browser.entries.dimensions` and binary asset detail
`browser.asset.details_format`. Defaults preserve the original display;
the former retains the owner's separate artwork suffix and stable-ID
format, while the latter uses identical formatting for initial load
and successful replacement. The tokens are literal width/height,
type/filename/bytes; a filename containing token-like characters is
not expanded again. These are display resources, not editable numeric
metadata, file names, or underlying resource identities. Native
changed-template behavior remains to be verified. The catalog now
contains 1,273 entries (Finder 222, System 316, ResourceEditor 735).

### January 2 — System tray diagnostics display templates

Five additional indexed TEXT resources make numeric tray diagnostics
display formatting editable, including signed point coordinates, size,
window and ordinary frames, and the result-code suffix. The prior
editable labels and their stable IDs remain intact. Defaults preserve
the same report, including its spaces and punctuation. Named literal
tokens remain display-only; reply fields and diagnostic status values
are unchanged. Host tests cover signed values and reordered frame fields.
The current catalog contains 1,278 entries (Finder 222, System 321,
ResourceEditor 735). Native edited-template behavior still requires
a guest witness.

### January 2 — Shared Finder icon and inline rename geometry

Thirteen indexed NUMB entries expose the icon artwork position and
dimensions, label baseline and padding, text truncation and inline
rename hit/editor extents. The label, delayed rename hit zone and
editor use the same logical baseline rather than independent hardcoded
offsets. The baseline is clamped inside a short customized cell, and
text width is bounded. Existing grid and icon-top resources retain
their stable IDs and defaults; stock geometry is unchanged. Two more
WLAY entries expose the Notices button divider endpoints. Host
catalog/consumer validation is in place; native customized geometry
has not yet been verified. The staged catalog contains 1,293 entries
(Finder 235, System 323, ResourceEditor 735).

### January 2 — Finder fallback icon and popup-tab artwork geometry

Thirty-five additional Finder resources move fallback document and
folder shape parts, line endpoints, popup-tab roundness/highlight/title
position, and desktop selection-label padding/ascent/descent into the
indexed catalog. The artwork uses logical 40 x 37 coordinates, scales
to the configured icon bounds and clamps out-of-range coordinates.
The original stroke/fill colors and stable keys remain untouched; at
stock dimensions the mapping is exactly the previous pixel geometry.
The tab radius is bounded by its current width/height and title and
highlight positions cannot escape their tab.

A new stock guest gate on the existing Finder ICON route locates the
complete real fallback document silhouette in the actual Applications
window before switching to List. The pixel reference is a lossless
frame from verified run 53278076808, and a negative replay changes
the document lines to prove it rejects altered art. The portable
geometry test checks identity, scaling and invalid-coordinate clamping.
This does not yet prove the edited geometry after a native Save/reboot;
that remains an explicit acceptance gap.

The staged catalog contains 1,328 entries (Finder 270, System 323,
ResourceEditor 735).


### January 2 — About memory meters and native app names

Eight additional indexed resources expose names of Finder/System in the
live running-app list, symmetric divider inset, independent application
and physical-memory meter fill insets, and the app meter's minimum
visible fill. These names are display data, not app signatures or team
identities. The meters retain their original scaling against physical
memory and peak resident usage respectively. A portable shared bound
prevents positive fill geometry from crossing the enclosing border even
with a short custom meter; stock endpoint rounding and the zero-row
behavior are retained. Host tests cover stock, customized, tiny and
malformed values. The native DLOG guest route now also validates both
actual meter frames, continuous live fill and exact vertical insets,
without expecting a fixed live memory fraction; the replay rejects an
altered fill pixel. The previous scaled layout drag, logical conversion,
Revert and Actual Size were independently verified on the real guest
in run 53290040108. Changed meter resources still need native round-trip
coverage. The staged catalog contains 1,336 entries (Finder 270, System
331, ResourceEditor 735).

### January 2 — Native numeric edit acceptance

The Finder fallback geometry regression passed all eleven independent
native routes in preview run 53303071573 at draft head
502c996bc8d2b969377f955b166481128e0b724b. The actual Applications
icon-view frame contains the entire stock fallback document silhouette
at (228,105); its prior lossless reference was matched independently.
This confirms stock geometry, not a changed fallback shape.

The next independent System NUMB route proves an actual numeric resource
round trip rather than counting exposed keys. It opens
`about.memory_bar.fill_inset_y` (stable ID 82d29693) in the installed
NUMB group, reads 1, types 5, verifies locked Save denial, closes and
reopens the unchanged original, intentionally unlocks through Finder,
and saves 5. Save reloads the committed manifest. A clean native
shutdown and independent writable-overlay boot must show five-pixel
vertical insets on the physical memory meter while the app meter, list
geometry, title, paper and other labels remain stock. The fill length
is live data and must be contiguous, not a fixed memory percentage.
The same numeric entry and persisted value must then reopen under its
original stable ID. The aggregate requires all twelve separate guest
routes and matching provenance manifests; no existing gate is removed.
Host screenshot replay proves the stock and expected changed inset
can be distinguished, including rejection of an out-of-band fill pixel.
The changed replay is not a native edit. Native numeric acceptance is
pending. The catalog remains at 1,336 entries.

### January 2 — Finder list drawing and editing geometry

All eleven routes of the preceding catalog build (draft 455505d,
preview run 53316386369) passed, including the live stock About
meter frames. The numerical edit round trip is now queued as the
twelfth independent route; it is not yet an accepted result.

The next staged Finder batch exposes six disclosure-triangle
vertices, the relative list icon frame, three column text insets,
and the three inline-rename field extents. Disclosure vertices
share the existing arrow hit width and are bounded by the row;
the list icon is clipped to the row height. The stock positions
remain unchanged and the inline field cannot acquire a negative
width in a narrow viewport. The complete indexed catalog now
contains 1,349 entries (Finder 283, System 331, ResourceEditor 735).
The native Finder menu route additionally checks the stock list
document borders and white margins in both independent boots.
Both real previous-build list captures passed that new witness;
a changed border pixel was rejected. This is stock replay, not
proof that an edited disclosure or list icon has been consumed
in a new guest. The new candidate is staged separately until the
numeric acceptance run completes.

### January 2 — generic inspector presentation and creation defaults

The independent System NUMB route reached the correct native resource list
and stock memory meter, but stopped before editing: nearest-neighbor OCR
read the NUMB heading as NUME. Lossless guest replay confirms bicubic
recognition of the exact heading and rejection of other real resource
types. The retry still requires exact key/ID, locked denial, save and cold
boot consumption; numeric input itself requires exact signed/punctuated
value rather than stripping characters. No successful numeric edit is
claimed yet.

The following staged ResEdit batch exposes the generic rectangle preview's
border inset, two fitting margins, two minimum logical extents and outline
width, plus the newly added control's initial frame and selection-relative
offset, and the pixel editor's initial palette slot. The existing defaults
remain unchanged. The portable fitting transform rejects nonpositive
available dimensions, freezes during a drag, and clamps translation to
manifest bounds without resizing the resource. Clicking without movement
does not round or rewrite its coordinates. A new control's offset is
bounded by the same coordinate rule. The complete candidate contains
1,358 indexed resources (Finder 283, System 331, ResourceEditor 744).
Native compilation and stock acceptance must follow the preceding Finder
candidate; the altered preview and creation defaults are not yet natively
verified as edited resources.
