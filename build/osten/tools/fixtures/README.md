# Native file-panel OCR regression screenshots

These are lossless RGB PNG conversions of QEMU PPM frames from OSTen's
disposable CI guests (no user data). The scripts use them to exercise
actual OCR and geometry before entering a new guest.

- chooser-launch-53119267446.png: combined evidence artifact 18395045549,
  SHA-256 f534ddebead5df516f73c5927333121febfff477588fff90991962729ef55157,
  preview-resedit/resedit-file-panel.ppm.
- The three 52634784217 files: evidence artifact 18198535005, SHA-256
  a10d49f1b06413a35e0ad1c11f0072f599fee055a5f9281049973b056b3d93ac.
  Frames are preview-resedit/resedit-reopened-panel.ppm,
  preview-system-write/resedit-system-folder.ppm and
  preview-self-write/resedit-self-manifest-folder.ppm.

Run `python3 build/osten/tools/finder-input-smoke.py --test-native-chooser-frames`
with Pillow and Tesseract installed. Passing the replay is not a new VM pass.

- system-color-{power,saved,readback,locked}-53131264888.png: isolated
  color evidence artifact 18398704399, SHA-256
  dad771b32c16aa6cfd97ac0a06993be6d096eef143ea317a7033db48d67ab3a1.
  Sources under preview-system-color/: resedit-system-power-menu.ppm,
  resedit-system-color-saved.ppm, resedit-system-color-readback.ppm,
  resedit-system-color-unchanged.ppm. Replay using
  `python3 build/osten/tools/finder-input-smoke.py --test-native-color-and-power-frames`.

- self-title-covered-53158794637.png: combined evidence 18411480846,
  SHA-256 2f05152cb5ffafeddcaef70c1284194009c0040944bd2b45c389dd8a4dba75a4.
  Source preview-self-write/resedit-self-title-saved-reopened-before-raise.ppm.
  The Owner window covers upper list rows; the full exposed title/ID rows
  and stock native desktop Trash artwork are used for independent witnesses.

- native-finder-menu-editor.png: run 53187790732, Finder MENU evidence
  artifact 18422995007, SHA-256
  7345cf16c287e6f76a049aca4cd8edef91c4f49ab8d1dbd036a16d0f28105ec9.
  Source preview-finder-menu/resedit-finder-menu-original-editor.ppm.
  Replay via --test-native-finder-menu-frame, including rejection of wrong
  row order and an extra command. Row swaps are synthetic replay only.

- native-finder-{view-menu,menu-editor}-changed.png: actual independent
  cold-boot frames in run 53202449622, combined evidence artifact 18427163688
  SHA-256 04f418a0e1d82b094cb6cb9db0d304a8731483347081bab37066df06f5ac5524.
  Sources preview-finder-menu/restarted/resedit-finder-menu-native-after-boot.ppm
  and resedit-finder-menu-after-boot-editor.ppm. The changed order and
  original stable ID were verified in the real guest. Replay both actual
  frames alongside the stock and synthetic negative cases.

- The actual stock System About frame (system-color-stock-53145022636.png)
  also provides the native app-list border and contents witnesses for
  --test-native-system-layout-frame. A translated copy is a synthetic
  geometry recognition regression only, not a new native layout edit.

- native-system-layout-editor.png: actual first editor frame in run
  53216102047, combined evidence artifact 18434293035 (SHA-256
  3e52156f022efd6c5e498fc529ed02f00cce11c0ee1bd7d3922b098188730d25).
  Source preview-system-layout/resedit-system-layout-original-editor.ppm.
  Its complete key and visibly truncated title are distinct from icons
  and trailing windows; it validates the unchanged canvas and controls.

- native-system-layout-{owner-reverted,locked-drag}.png: actual DLOG
  frames in run 53228983846, combined evidence artifact 18439465549
  SHA-256 580fad4466c733fd0af8b727fec6d383ca65c544d50b0020f65e94f54e77af03.
  Sources preview-system-layout/resedit-system-layout-unchanged.ppm
  and resedit-system-layout-locked-typed.ppm. Real drag +12 pixels,
  exact logical frame, locked refusal and revert preceded the stalled
  Finder activation. The expanded editor obscures the old disk target.
  Replay tests the exposed desktop patch and rejects a covered target,
  the changed control as stock, and ambiguous coordinate digit sequences.

- native-system-layout-owner-readback.png: lossless actual native
  translated DLOG after unlocked Save and Revert, run 53243192667.
  Used to validate the exposed Finder activation patch before shutdown;
  not evidence of independent cold-boot persistence.

- native-system-layout-{shifted-about,fit,fit-selected,actual-selected}.png:
  actual independent cold boot from exact run 53254249364, successful
  rerun of the system-layout route (job 164953573405). Combined evidence
  artifact 18453550384, SHA-256
  4d251fde8af4153eda831708abd77c2572d59f7c7583ecb47bcbb0c30a9dcb4c.
  Sources under preview-system-layout/restarted/:
  resedit-system-layout-native-after-boot.ppm,
  resedit-system-layout-fit.ppm, resedit-system-layout-fit-selected.ppm,
  resedit-system-layout-actual-selected.ppm. The live About list moved
  12 pixels, Fit exposed the full window/control, Next selected the exact
  stable control and Actual Size retained its persisted logical frame.
  Lossless replay and stock/fit/selection negative tests.

- `native-finder-fallback-document.png`: lossless actual Applications
  icon-view frame from run 53278076808 (Finder ICON job 165001050426,
  combined artifact 18459505989, verification commit
  9c8800e8c2377f32b7f3b6ae69b1959d4943a7d6). The reference crop
  (228,105)-(258,141) is the second fallback document, with the stock
  paper outline, fold and four text lines. The replay rejects altered
  lines; the live route checks exact stock geometry before List view.
