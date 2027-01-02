# Native DLOG layout acceptance (staged)

The stock System About window offers an independently observable structured
control: the Running Applications list uses the aliased resource
`about.app_list_frame` via `about.controls` (DLOG ID `d6e04b19`).
Unlike Finder's usual inline rename, this native window reliably exercises
the composed dialog controls. The isolated `system-layout` guest route
opens actual About via the System menu and verifies its stock title, paper,
heading, live Finder row, both list borders, interior and exterior.

The route opens the installed System DLOG entry by exact visible ID,
drags the apps control in ResEdit twelve pixels right (not by injecting
text into a manifest), verifies its changed preview geometry, tests
Save refusal while locked and Revert to the original frame, explicitly
unlocks the System Folder using Finder, repeats the same drag, saves and
Reverts to the saved frame. A clean guest shutdown and separate boot of
the same disposable overlay must show the same translated native list
with unchanged title, paper, heading and live contents, including
vacated old border pixels. Reopening the exact DLOG ID must show the
translated preview geometry again. All ten preceding VM routes remain
required in the aggregate job.

The original About PNG is an actual guest frame; the shifted image in
the host regression test is only a synthetic crop translation to validate
the pixel/OCR witness in advance. The exact layout editor crop and
drag geometry are initially derived from current native source and
must be confirmed in an actual guest. No new native change is claimed
until the full route is green.

The layout save path also rejects two different staged changes to the
same aliased resource rather than depending on control iteration order.
Unchanged aliases do not prevent a single intentional shared edit.
A repeated identical edit is valid; the owner can use Revert and edit
the shared resource once. This preserves the earlier exact snapshot,
optional backup and publication semantics. An editor whose resource
preview extends beyond the canvas still needs a better viewport or
zoom/pan design; this focused route verifies a visible real control,
not all window layouts or complete ResEdit compliance.

## Viewport and precise control selection

The actual editor frame confirmed that the old fixed-size preview
clipped the lower part of About's applications list. The editor now
offers resource-defined Fit Layout and Actual Size controls. Fitting
unions the window bounds with all declared control frames (including
negative offsets), calculates a bounded presentation transform, and
never changes the logical manifest. Pointer deltas are converted back
into logical coordinates while the transform stays frozen during a
drag; Actual Size retains the original 1:1 interaction. Refit after
editing if necessary. Prior/Next Control can select even an off-screen
control. The Control frame field exposes its exact logical coordinates;
Apply validates and updates the selected frame, just like the existing
window geometry input. Saving remains a separate Owner-checked action.

The new controls, captions, frames, actions and types are all indexed
ResEdit resources, and the coordinate field is optional for an older
customized editor manifest. Host viewport tests cover the actual About
projection, negative-extending controls, exact logical delta, no
upscaling and invalid dimensions without changing the current transform.
The native DLOG route first proves the original 1:1 drag/reboot behavior,
then verifies the whole previously clipped window/control in Fit,
cycles to the selected control and requires the displayed original
logical coordinates, and returns to Actual Size without another Save.
The crop and 1:1 stock preview are now replayed from the actual failed
editor frame (run 53216102047); the fit-only witnesses are newly staged,
not a claim of a verified native viewport yet.

## Expanded editor native drag and locked denial

Exact preview run 53228983846 (source e87b07c8e29804448b1e5c3d6522ab1f0831f69e)
compiled and booted the expanded editor. The System layout route opened
the real DLOG ID, successfully dragged the live apps rectangle by +12
logical pixels, showed the new Control frame field 31,296,554,497,
observed the Owner-locked Save refusal, and reverted to the unchanged
stock rectangle. The five new controls are visibly present. The prior
disk double-click then hit the enlarged editor instead of Finder, so
the Owner-unlocked Save, cold boot and Fit behavior were not reached.

The isolated layout path now verifies the exact stock editor and an
exposed, uniform desktop patch before clicking a point outside the
editor, Trash hit bounds and desktop folder child. Finder's actual
four menus, Special menu item, Owner confirmation and unlocked System
Folder are still mandatory; no permission check is bypassed. The
native screenshot regression rejects the covered click point and
verifies the real moved and reverted controls. The frame witness now
compares the exact comma-delimited logical coordinates.

Nine of the eleven native routes passed in the initial attempt.
The separate system-control no-save cold boot stalled at the OS
splash: the 150-second readiness samples retained identical disk
read/write counters throughout, with QEMU running. This is not a
desktop recognition failure and provides no evidence of a DLOG save
defect. The exact failed jobs are rerun without resetting an individual
guest or altering its overlay. No input, timeouts or correctness gates
are relaxed for a stalled cold boot.
