# Third-party software in the Akhora installer

Akhora's own code is under the MIT licence (`Akhora.txt`). Its source is at
https://github.com/rupam2001/akhora.

## GNU General Public License, version 3 or later

These parts turn text into speech sounds. Because the installer contains them, the installer as a whole
is offered to you under the terms of the GPL version 3 (`GPL-3.0.txt`).

- espeak-ng 1.52.0, https://github.com/espeak-ng/espeak-ng, commit 4870adfa25b1a32b4361592f1be8a40337c58d6c
- phonemizer-fork 3.3.2, https://pypi.org/project/phonemizer-fork/3.3.2/

The complete source of both, unmodified, is attached to the same GitHub release as the installer, with the
espeakng-loader project that builds espeak-ng for macOS. The script that builds the installer is
`desktop/build/prepare.sh` in Akhora's repository.

## Other parts

- Electron and Chromium: `Electron.txt` and `Chromium.html`
- AlignUI base components (MIT): `AlignUI.txt`
- Python: `python/lib/python3.11/LICENSE.txt` in the app's Resources folder
- Python packages: each keeps its licence in `python/lib/python3.11/site-packages/*.dist-info`. They include
  soxr and num2words, under the GNU Lesser General Public License
- AI models are not in the installer. The app downloads them, and `models.yaml` lists each one's licence
