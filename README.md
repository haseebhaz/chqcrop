# HazCheques

Developed By : Haseeb Kakkodi {Flavia}

Crops every cheque on a scanned page (JPG, PNG, TIF or PDF, 1-4 cheques per page)
into its own JPG, named by cheque number (first 6 digits of the MICR line), each
file kept at or under 30 KB. Runs fully offline.

## Use
1. Double-click `HazCheques.exe`.
2. Click **Select scans** and pick one or more scans, or drop them on the window.
3. Images are saved to a `Cheques` folder next to each scan (or the folder you choose).
4. If a cheque number can't be read, the app shows that cheque and asks you to type it.

## How it works
- **Find cheques:** looks for the large printed body of each cheque (coloured or grey,
  solid or patterned), then adds the logo header above and the MICR strip below.
- **Read number:** reads the MICR digits by comparing each character's shape to
  stored E13B digit shapes (`micr_templates.npz`). No internet, no cloud OCR.
- **Shrink:** lowers JPEG quality step by step (and only if needed, the image size)
  until the file is under the limit.

## Build the .exe yourself (Windows)
Install Python 3.12, then double-click `build.bat`. The app appears in `dist\`.

## Fonts
The window uses Figtree (SIL Open Font License, see `fonts/Figtree-OFL.txt`).
