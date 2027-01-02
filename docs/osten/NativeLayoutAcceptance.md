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

## January 1 late native save/readback

Exact draft 75b9ce8742d53bace2051f1764b4f60d5bbe854a, PR run
53243192667, verification commit 62de7963dcbf381b6d2eab8dd95525467a4d39fa,
raw SHA-256 b4d13eb58f7e020ef23163315d681cf178820ea195dff4a34c349c1016bd33be.
The corrected Finder activation reached Owner unlock successfully.
ResEdit then dragged the native apps rectangle twelve pixels right,
saved under unlocked permissions, and Revert reloaded the translated
rectangle from the installed manifest. Actual saved/readback frames
are present. A second, separate use of the old disk double-click in
the shutdown helper still landed inside the expanded DLOG window;
the native File menu remained active. The shutdown helper now uses
the same witnessed desktop patch, requires the translated readback
frame (not merely a stock editor), and still requires the actual
Finder menus, System shutdown dialog, guest-generated shutdown and
independent cold boot. A lossless actual readback frame confirms the
new precondition. The stock/translated frames are mutually rejected.
Native About geometry after reboot and Fit/Actual Size are still
unverified.

Nine of eleven independent guest routes passed on this build.
Finder MENU saved and shut down, but the separate cold boot stalled
at the splash with identical disk counters (40,187,392 read and 63,488
written) over thirty samples. It has passed on an earlier exact
build. The new run retains all acceptance checks.

## January 2 — Native DLOG and viewport acceptance

Exact source 5c2218d96e8295869806b6744522d15cdb308a7a, run
53254249364, verification c3b7be9efb1ef6b21dd23360a89083273e086588.
All eleven separate native routes passed after rerunning only the
system-layout job. The initial layout attempt saved, reverted and
cleanly shut down but stalled at a guest boot splash; the exact rerun
(job 164953573405) independently proved the actual new About list
borders, native Finder row, unchanged neighboring header and paper,
and reopened the same stable DLOG ID d6e04b19. Fit exposed the full
previously clipped window and control bottom, Next selected apps at
31,296,554,497, and Actual Size retained the saved logical frame.
Combined evidence artifact 18453550384, SHA-256
4d251fde8af4153eda831708abd77c2572d59f7c7583ecb47bcbb0c30a9dcb4c.
Actual lossless frames are added to the existing replay tests.

The next native acceptance refinement exercises a nine-screen-pixel
drag on the fitted list, expecting twelve logical pixels, and Revert
without writing the new draft. Re-select and return to Actual Size
must reproduce the saved geometry. This added input path is staged,
not yet native-verified.
