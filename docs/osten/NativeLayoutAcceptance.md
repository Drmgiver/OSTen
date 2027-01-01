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
