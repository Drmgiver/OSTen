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
