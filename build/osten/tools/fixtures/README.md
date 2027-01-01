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
