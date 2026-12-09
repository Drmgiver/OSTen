# OSTen Resource Editor
**Development preview, Software Standard migration**

The native Resource Editor works directly with the same editable interface
resources used by System, Finder, OSTenClassicDecorator, and Resource Editor itself.
It does not patch executable code.

## Where to find it

The OSTen image stages **Resource Editor** in the visible
`/boot/Applications/` directory.

The interface catalog files live here:

- `/boot/System Folder/Resources/System/Interface.ostr`
- `/boot/System Folder/Resources/Finder/Interface.ostr`
- `/boot/System Folder/Resources/ResourceEditor/Interface.ostr`

**The new browser starts with an Open dialog**, then opens a
resource-type window for the chosen OSTen application or `.ostr` file.
Double-click a type such as `ICON`, `MENU`, `COLR`, `WLAY`, `DLOG`
or `TEXT` to open a window listing individual resources of that type.
Resource entries display a **stable numeric ID** alongside their name and
preview. The type and ID come from the application's
`ResourceIndex.osti` file, if present. Double-click a resource to edit it.

`ICON` resources now have a **real pixel editor** with a magnified grid,
color swatches, a transparent eraser, direct mouse painting, and
Save/Revert/Undo Save. The six original approved Finder images (disk,
empty/full Trash, folder, Finder, System) are bundled as native `.rgba`
resource files and can be edited without first importing replacements.
Changes to the installed artwork still require Finder's System Folder
unlock. Restart Finder after saving to load new pixels.

A dedicated **menu editor** displays each stable command ID in order and
provides Add, Separator, Replace, Remove, Up, Down, Revert and Save.
The **color editor** uses RGB sliders and a live color preview. Other
resources use the existing property editor as a **temporary inspector**
until dedicated editors for those types are implemented.

Each native app now has a publicly documented
`ResourceIndex.osti` listing typed resources and stable IDs. Third-party
OSTen apps can ship `Resources/Interface.ostr` and
`Resources/ResourceIndex.osti` inside their visible application folder.
The editor supports those folders without being recompiled.

The index describes resources but does not yet define complete widget
schemas, dialogs, or resource-backed executable commands. Arbitrary
compiled Haiku executables are not supported. See
[ResourceIndexFormat.md](ResourceIndexFormat.md) for the file format.

## Basic editing

1. Open Resource Editor from Applications; select Finder, System, Resource
   Editor, or an OSTen `.ostr` document.
2. In the resource-type window, double-click `ICON` to browse artwork
   thumbnails, then double-click `trash-empty` or `trash-full`.
3. Paint directly in the magnified image, selecting a color or transparent
   eraser from the palette. Select **Save**; **Revert** discards changes
   not yet saved, and **Undo Save** restores the previous file from `.bak`.
4. For `MENU`, double-click an ordering resource and use the visual
   command list to rearrange, add, replace or remove entries, then Save.
   For `COLR`, change RGB sliders and Save. For other types, use the
   interim resource property inspector, Apply, and Save.
5. Use **Refresh** in the type browser after adding or changing resources.
   Restart the edited application to see changes.

## What can be changed today

- **Menus:** Select a `menu.*` order list. Use **Up** or **Down** in the
  command list to rearrange menu entries; select **Apply** then **Save**.
  Menu actions use stable IDs, so reordering never rewrites executable logic.
- **Shortcuts:** Open Finder's `shortcut.*` resources and edit the
  desired letter. The System menu and Finder use the same mapping after
  both applications restart. Invalid shortcuts fall back to compiled defaults.
- **Rectangles:** A setting in `left,top,right,bottom` format appears in
  the graphical preview. Drag to reposition it, or edit all four values
  directly to resize it. Apply and save the new value.
- **Colors:** `R,G,B` properties use decimal components from 0 through 255.
  Examples include Finder icon labels, list-view highlights, Control Strip
  backgrounds and the Platinum window decorator palette.
- **Fonts:** Font resources accept the optional `.family`, `.style`, and
  `.size` suffixes. Unsupported families fall back to native fonts.
- **Artwork:** When the installed System or Finder catalog is open, choose
  a known artwork asset from **Artwork** and use **Import...** to select
  a compatible image, such as a PNG. The editor loads it through
  Haiku's image translators, checks the dimensions and pixel format,
  and writes an exact-size `.rgba` replacement. The approved embedded
  artwork remains the application fallback.

Currently supported artwork includes the Finder folder, Finder and System
icons (40x40), disk and empty/full Trash (48x48), OSTen menu wordmark
(71x20), About wordmark (248x69), and Finder application-switcher art (22x22).

## Recovery

- **Revert** discards *unsaved* manifest changes and reloads the current file.
- **Undo Save** swaps the saved manifest with its prior `.bak` copy.
- **Undo Art** restores the previously imported artwork for the selected asset.
- Invalid resource dimensions or numeric values should fall back to safe
  in-application defaults. Missing artwork files also fall back to approved
  source-compiled art.
- System Folder Access locks again when Finder restarts.

## Limits before full Software Standard compliance

This is the first functional editor, **not yet the final classic ResEdit-level
visual editing environment**. It can drag rectangle resources and reorder
menu/module lists, but does not yet provide a complete visual hierarchy of
every control in every dialog. Some specialized UI geometry, window-control
drawing details, font settings, and application behavior are still implemented
in code. The editor cannot safely invent new executable command handlers.

Resource changes are loaded at startup instead of live. Schema versioning,
transactional multi-resource changes, collision testing for all shortcuts,
and automated booted-OS interaction tests are also still needed.

The definition of OSTen-native compliance remains in
[SoftwareStandard.md](SoftwareStandard.md).

## Owner-directed saving

ResEdit saves the selected resource directly and atomically by default.
Automatic backup creation is **not required**. To opt into `.bak`
copies, edit `browser.pixel.keep_backup=1` and
`editor.keep_backup=1` in the Resource Editor's own catalog, then
restart Resource Editor. Failed backup creation does not block an
otherwise permitted edit. Existing Undo Save/Undo Art only work where
a backup file actually exists. Make a working copy first if you want
to keep the original unchanged.

The initial typed resource IDs and menu/color editors are implemented.
A full resource schema, graphical dialog/layout control editor,
global active-application menu integration, complete native resource
coverage and booted-OS interaction tests are still necessary before
claiming full compliance.
See [NativeComplianceAudit.md](NativeComplianceAudit.md).

## Graphical dialog-layout editing

Finder's Rename dialog and System's Notification Center are now built
from public, structured \`Interface.ostr\` declarations using
\`OSTenDialogLayout.h\`. Their \`*.controls\` resources are indexed
as \`DLOG\` and \`NTFY\`. Open either in ResEdit, double-click the
\`*.controls\` entry, and use the graphical layout editor. Drag any
control to change its position; drag its lower-right handle to resize,
then Save. All changed frames are committed together, without
modifying unrelated resource fields or executable logic. The edited
application must restart to load the changed layouts.

The window and visual editor are resource-editable themselves through
the Resource Editor catalog. This is a first complete demonstration
of the same runtime composition model used by more than one OSTen
system component—not yet coverage for every window and control in
Finder, System or Resource Editor.

## OSTen global menu support

ResEdit and Finder now publish their own resource-defined menus to
OSTen System. When either becomes the active application, the
System menu bar requests that application's menu model. Use ResEdit
to change \`menu.order\`, \`menu.<section>\`, \`menu.item.<action>\` and
\`shortcut.<action>\` in the application's \`Interface.ostr\`. Stable
action IDs preserve command behavior; new action names do not create
executable application commands. Restart the edited application and
reselect it to apply the changes.

Finder and ResEdit menu publications use the same public
\`OSTenGlobalMenu.h\` protocol. Detailed interactive focus and
shortcut verification remains necessary.

### Editing Finder Get Info

Open Finder in Resource Editor, choose the \`DLOG\` group and
double-click \`dialog.info.controls\`. Drag or resize its information
pane and Close button, then Save. Restart Finder to see the new layout.
The filename, path, file size and modification date remain dynamic
file data, not hardcoded decorative resources.

### Importing artwork into any OSTen-native app

Open an application with an indexed `Resources/` directory. The
legacy property inspector's Artwork menu now lists that application's
real indexed `ICON` or `IMAG` assets with exact dimensions. Image
imports update only the selected image; the Owner can choose to work
on a copy. No mandatory backups or automatic recovery are required.

The shipped System wordmark, About wordmark and Finder-switcher icon
are now actual editable files, alongside Finder's original approved
icon files. Editing System artwork continues to honor the System
Folder Access mechanism; application-local artwork does not require
that mechanism.

### Editing ResEdit's messages

The property editor's principal warnings, confirmation prompts and
status messages now live in Resource Editor's own indexed catalog under
`editor.alert.*` and `editor.status.*`. They can be changed in ResEdit
without recompiling it; restart the editor to load the edits. The
application's error handling and save behavior remain separate from
those user-facing strings.

## Composed dialog authoring (November 1, 2026)

The resource-driven dialog designer now contains a right-hand inspector
for a selected control's **stable ID**, control type, displayed caption,
and action ID. The Owner can drag and resize controls, change types,
labels and dispatch bindings, add new controls, remove controls from the
active order, and reorder controls before saving.

- **Apply** updates the selected control's type, caption and action.
  Its ID stays stable; renaming the caption never renames the action.
- **Add** uses the entered unused stable control ID and makes a new
  resource-backed control definition. Type examples include `button`,
  `label`, `text`, `text_area`, `list`, `checkbox` and `slider`.
- **Remove** takes a control out of the dialog's `.controls` order.
  Existing resource entries remain recoverable by manually re-adding
  their ID; no developer-defined safety restriction prevents removal.
- **Move Up / Move Down** changes control order independently of ID.
- **Save** writes changed definitions and control ordering to the
  visible `Interface.ostr` and creates indexed IDs for new keys in
  `ResourceIndex.osti`. Save reports an error if the index cannot
  be updated. ResEdit stages both files, keeping their permission bits,
  then writes the manifest last. If that fails it attempts to restore the
  old index. A crash can leave unused index entries; this is not a
  crash-atomic two-file commit.
- **Revert** reloads the current document on disk.

The common dialog loader now supports `checkbox` and `slider` and
accepts optional application-registered factories for additional
native control types. Buttons, checkboxes and sliders can dispatch only
the action IDs that the application explicitly registered; resource
editing alone never invents executable handlers.

This implementation provides genuine structured dialog editing for
composed dialogs. It does **not** make all OSTen System, Finder or ResEdit
windows composed or fully compliant. See the compliance audit.
  
## Outer window layout

The dialog layout canvas represents the **outer window** as well as its
child controls. Drag the top edge/title region to reposition the window
and the lower-right corner to resize it. Enter exact
`left,top,right,bottom` coordinates in the *Window frame* field and
press Apply for numeric editing. Save writes the associated native
window frame resource alongside the control definitions. System
notification windows use an explicit frame-key alias because their
screen-relative resource is named separately.

## Editable classic property-inspector interface (November 12, 2026)

The classic property inspector now uses `editor.inspector.controls` in
ResEdit's own visible catalog. Select that `DLOG` resource in the
new browser to edit all 19 currently declared controls, including
their labels, types, order and frames. The artwork dropdown and
rectangle preview are registered native widget factories, not
hardcoded resource exceptions. A native application may register
its own widget factories with the public composed-control API.

Deleting an essential control doesn't make ResEdit secretly
reintroduce it on restart. The edited window appears as defined,
and actions that require absent controls are disabled rather than
crashing. An Owner may restore the control or edit the catalog
through another copy of ResEdit.

The preview hint and drag-label colors and offsets are also resources.
No compulsory backup or repair mechanism is introduced.

## Pixel Canvas custom appearance (November 12, 2026)

The Pixel Editor uses the same indexed Resource Editor catalogue for its
checkerboard, palette geometry, paint origin, pixel scale, color outlines,
label positions and actual-size preview. Open the Resource Editor resources
and edit the corresponding `browser.pixel.*` entries. The drawing code and
mouse hit detection read the same geometry, so a moved swatch remains clickable
after the application restarts. The default artwork and interface are unchanged.

## Edit the Dialog Layout Editor itself

Resource Editor's own graphical layout designer is declared under
`browser.layout.controls` with stable, typed control IDs. Open that
`DLOG` resource to edit its own preview canvas, inspector fields,
buttons, positions, captions and action bindings. Changes apply after
restarting Resource Editor. A custom `layout_canvas` factory draws the
live handles while keeping editable geometry in the resource manifest.

## Native binary resource replacement

The type browser discovers indexed `SOUN`, `CURS`, `VECT` and
`FONT` files stored alongside the manifest and resource index.
Double-clicking one opens a resource-composed Asset Editor, showing
the current type, filename and byte count. **Import File** selects
replacement bytes without modifying the target executable. The
replacement is atomically installed at the same resource path with
existing file permissions preserved; no backup is required.
Restart the target application to reload the resource. The app itself
must understand the chosen file's encoding. This editor does not
provide sound playback, font editing or vector drawing yet.


## Customize the layout canvas's handles and hit targets

The Resource Editor's `browser.layout.*` resources now include
`preview_origin`, `window_title_height`,
`window_handle_size`, `control_handle_size`, their hit padding,
`control_label_offset`, minimum resize dimensions and appearance
colors. The mouse hit areas use the same geometry helpers as the
visible handles; edits apply after restarting Resource Editor.

## Native file chooser appearance

ResEdit exposes separate settings for the main Open panel, binary asset
replacement, property-editor target, and artwork import. In ResEdit's
own catalog, browse the `file_panel.open.*`, `file_panel.asset.*`,
`file_panel.target.*`, and `file_panel.artwork.*` entries. Each group
contains a title, accept and cancel captions, and width and height.
Blank captions and zero dimensions keep the translated system defaults
and prior native size. These settings don't change accepted item types
or navigation. Relaunch ResEdit to load saved values.

For a disposable preview VM, an opt-in launch check opens the installed
Resource Editor through Finder, captures the native chooser, dismisses it,
and checks for the resource browser title:

    OSTEN_VERIFY_RESEDIT=1 bash build/osten/tools/boot-smoke path/to/preview.image evidence

This is launch evidence only, not edit/save/relaunch acceptance.


For edit-and-relaunch tests in QEMU, set `OSTEN_WRITABLE_OVERLAY` to a
separate disposable `.qcow2` file. The boot smoke creates it over the
specified raw preview or verifies its existing backing chain. Omit the
option to retain ordinary snapshot behavior. With the VM stopped, run the
boot smoke again with the same overlay and a different evidence directory
to keep guest edits across boots. Never attach the overlay to two VMs
at once or change its underlying preview between boots. A successful
ResEdit browser smoke alone does not verify an edit or save.
