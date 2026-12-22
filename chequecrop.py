"""ChequeCrop - Windows desktop app.

Pick a scanned page (JPG/PNG/PDF) with 1-4 cheques. The app crops every
cheque into its own JPG named after the cheque number (read from the MICR
line) and keeps each file under the size limit (30 KB by default).
Everything is processed offline on this PC.
"""
import os
import sys
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, simpledialog

import cv2
from PIL import Image, ImageTk

import chqcore

APP_NAME = "ChequeCrop"


class NameDialog(simpledialog.Dialog):
    """Shows the cheque and asks the user to type its number."""

    def __init__(self, parent, cheque_bgr, guess):
        self.cheque = cheque_bgr
        self.guess = guess
        self.result = None
        super().__init__(parent, "Type the cheque number")

    def body(self, master):
        rgb = cv2.cvtColor(self.cheque, cv2.COLOR_BGR2RGB)
        im = Image.fromarray(rgb)
        im.thumbnail((760, 400))
        self._photo = ImageTk.PhotoImage(im)
        tk.Label(master, image=self._photo).pack(padx=6, pady=6)
        tk.Label(master, text="The cheque number could not be read automatically.\n"
                              "Please type it (look at the first 6 digits of the line at the bottom):"
                 ).pack()
        self.entry = tk.Entry(master, font=("Segoe UI", 14), width=14, justify="center")
        self.entry.insert(0, self.guess or "")
        self.entry.pack(pady=6)
        return self.entry

    def apply(self):
        self.result = self.entry.get().strip()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} - crop cheques from a scan")
        self.geometry("720x480")
        self.out_dir = tk.StringVar(value="")
        self.max_kb = tk.IntVar(value=30)

        top = tk.Frame(self)
        top.pack(fill="x", padx=10, pady=8)
        tk.Button(top, text="1. Select scanned file(s)...", font=("Segoe UI", 11, "bold"),
                  command=self.pick_and_run, bg="#2b6cb0", fg="white", padx=10, pady=4
                  ).pack(side="left")
        tk.Label(top, text="  Max size (KB):").pack(side="left")
        tk.Spinbox(top, from_=10, to=500, textvariable=self.max_kb, width=5).pack(side="left")

        row = tk.Frame(self)
        row.pack(fill="x", padx=10)
        tk.Label(row, text="Save to:").pack(side="left")
        tk.Entry(row, textvariable=self.out_dir).pack(side="left", fill="x", expand=True, padx=4)
        tk.Button(row, text="Change...", command=self.pick_out).pack(side="left")
        tk.Button(row, text="Open folder", command=self.open_out).pack(side="left", padx=4)
        tk.Label(self, text="(Leave 'Save to' empty to save in a 'Cheques' folder next to each scan.)",
                 fg="#666").pack(anchor="w", padx=10)

        tk.Label(self, text="Developed By : Haseeb Kakkodi {Flavia}", fg="#444",
                 font=("Segoe UI", 9, "italic")).pack(side="bottom", anchor="e", padx=10, pady=(0, 6))

        self.log = scrolledtext.ScrolledText(self, height=18, font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, padx=10, pady=8)
        self.write("Ready. Click '1. Select scanned file(s)...' to start.\n"
                   "Supported: JPG, PNG, TIF, PDF. Works offline.")

    def write(self, msg):
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.update_idletasks()

    def pick_out(self):
        d = filedialog.askdirectory(title="Choose output folder")
        if d:
            self.out_dir.set(d)

    def open_out(self):
        d = self.out_dir.get() or getattr(self, "last_out", "")
        if d and os.path.isdir(d):
            os.startfile(d) if sys.platform == "win32" else None

    def ask_name(self, cheque, guess):
        self.write(f"  Could not read cheque number (guess: '{guess}'). Asking you...")
        dlg = NameDialog(self, cheque, guess)
        return dlg.result

    def pick_and_run(self):
        files = filedialog.askopenfilenames(
            title="Select scanned cheque page(s)",
            filetypes=[("Scans", "*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.pdf"), ("All files", "*.*")])
        if not files:
            return
        max_bytes = int(self.max_kb.get()) * 1000
        total = 0
        for f in files:
            out = self.out_dir.get() or os.path.join(os.path.dirname(f), "Cheques")
            self.last_out = out
            self.write(f"\n{os.path.basename(f)}  ->  {out}")
            try:
                saved = chqcore.process_file(f, out, max_bytes, ask_name=self.ask_name, log=self.write)
                total += len(saved)
            except Exception as e:
                self.write("  ERROR: " + str(e))
                self.write(traceback.format_exc())
        self.write(f"\nDone. {total} cheque image(s) saved.")
        if total:
            if messagebox.askyesno(APP_NAME, f"{total} cheque image(s) saved.\nOpen the folder now?"):
                self.open_out()


if __name__ == "__main__":
    # Command-line mode for batch use:  ChequeCrop.exe scan.jpg [output_folder]
    if len(sys.argv) > 1:
        out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "Cheques")
        chqcore.process_file(sys.argv[1], out)
    else:
        App().mainloop()
