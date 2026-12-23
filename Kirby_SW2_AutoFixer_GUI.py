import hashlib, locale, os, shutil, struct, sys, threading, time, tkinter as tk
if sys.stdout is None: sys.stdout = open(os.devnull, "w")
if sys.stderr is None: sys.stderr = open(os.devnull, "w")
from tkinter import filedialog, messagebox, ttk
from unittest.mock import patch
from nup.cli import main as nup_main
from nup.read import NupReader
import nup.pack

TX = {
    "fr": ("Kirby SW2 Auto-Fixer", "Kirby et le monde oublié – Switch 2 Edition", "⚠️ Uniquement pour Kirby et le monde oublié – Switch 2 Edition + Star-Crossed World", "Aucun fichier sélectionné", "Fichier : {}", "1. Choisir .nup...", "2. Démarrer", "3. Annuler", "Étape : En attente...", "Étape : 0% | Restant : --:--", "Global : 0% (0.0/0.0 Go) | Restant total : --:--", "Choisir le .nup Kirby", "Étape 1/4 : Vérification...", "Étape 2/4 : Extraction {}", "Étape : {}% ({:.1f}/{:.1f} Go) | Restant : {}", "Global : {}% ({:.1f}/{:.1f} Go) | Restant total : {}", "Étape 3/4 : Patch Waddle Dee...", "Étape 4/4 : Recompilation RAW...", "Succès", "Terminé en {} !\n\nFichier prêt :\n{}", "Erreur", "Annulé", "Opération annulée.\nFichiers temporaires nettoyés."),
    "en": ("Kirby SW2 Auto-Fixer", "Kirby and the Forgotten Land – Switch 2 Edition", "⚠️ Exclusively for Kirby and the Forgotten Land – Switch 2 Edition + Star-Crossed World", "No file selected", "File: {}", "1. Select .nup...", "2. Start", "3. Cancel", "Step: Waiting...", "Step: 0% | Remaining: --:--", "Global: 0% (0.0/0.0 GB) | Total remaining: --:--", "Select Kirby .nup", "Step 1/4: Checking...", "Step 2/4: Extracting {}", "Step: {}% ({:.1f}/{:.1f} GB) | Remaining: {}", "Global: {}% ({:.1f}/{:.1f} GB) | Total remaining: {}", "Step 3/4: Waddle Dee patch...", "Step 4/4: Rebuilding RAW...", "Success", "Finished in {}!\n\nOutput file:\n{}", "Error", "Cancelled", "Cancelled by user.\nTemporary files cleaned.")
}

def eta(s):
    if s < 0 or s > 86400: return "--:--"
    m, sec = divmod(int(s), 60)
    return f"{m:02d}m {sec:02d}s"

def fix_toc_and_size(p):
    with open(p, "r+b") as f:
        h = bytearray(f.read(128))
        if h[:4] != b"NUP\x01": raise ValueError("Invalid NUP v1")
        toff, tsz = struct.unpack("<QQ", h[8:24])
        f.seek(toff); toc = bytearray(f.read(tsz))
        for off in range(0, 1024, 4):
            if struct.unpack("<II", toc[off:off+8]) == (7, 0):
                struct.pack_into("<I", toc, off + 4, 14)
                f.seek(toff); f.write(toc); f.seek(24); f.write(hashlib.sha256(toc).digest()); break
        pkg_cnt, dir_cnt, file_cnt = struct.unpack("<III", toc[4:16])
        first_str = toc.find(b"basil")
        while first_str > 0 and 32 <= toc[first_str - 1] <= 126: first_str -= 1
        files_start = first_str - ((pkg_cnt + dir_cnt + file_cnt) * 4) - (file_cnt * 80)
        if files_start > 0:
            return sum(struct.unpack("<Q", toc[files_start + i*80 + 24 : files_start + i*80 + 32])[0] for i in range(file_cnt))
        return int(os.path.getsize(p) * 1.13)

class App:
    def __init__(self, r):
        self.r = r; self.lg = "fr" if "fr" in (locale.getlocale()[0] or "").lower() else "en"
        self.src = None; self.ev = threading.Event(); self.run = False
        self.r.protocol("WM_DELETE_WINDOW", self.close); self.ui()
    def t(self, i): return TX[self.lg][i]
    def ui(self):
        for w in self.r.winfo_children(): w.destroy()
        self.r.title(self.t(0)); self.r.geometry("560x355"); self.r.resizable(False, False)
        fr = ttk.Frame(self.r, padding=16); fr.pack(fill="both", expand=True)
        top = ttk.Frame(fr); top.pack(fill="x", pady=(0, 4))
        ttk.Label(top, text=self.t(1), font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Button(top, text="FR/EN", width=6, command=self.sw).pack(side="right")
        ttk.Label(fr, text=self.t(2), foreground="#b34700", font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 8))
        self.fv = tk.StringVar(value=self.t(4).format(os.path.basename(self.src)) if self.src else self.t(3))
        ttk.Label(fr, textvariable=self.fv, wraplength=520).pack(pady=(0, 10))
        bf = ttk.Frame(fr); bf.pack(pady=(0, 12))
        self.b1 = ttk.Button(bf, text=self.t(5), command=self.sel, state="disabled" if self.run else "normal"); self.b1.pack(side="left", padx=4)
        self.b2 = ttk.Button(bf, text=self.t(6), command=self.go, state="normal" if (self.src and not self.run) else "disabled"); self.b2.pack(side="left", padx=4)
        self.b3 = ttk.Button(bf, text=self.t(7), command=self.stop, state="normal" if self.run else "disabled"); self.b3.pack(side="left", padx=4)
        self.sv = tk.StringVar(value=self.t(8)); ttk.Label(fr, textvariable=self.sv, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 3))
        self.pb1 = ttk.Progressbar(fr, length=520, mode="determinate"); self.pb1.pack(pady=(0, 3))
        self.dv1 = tk.StringVar(value=self.t(9)); ttk.Label(fr, textvariable=self.dv1).pack(anchor="w", pady=(0, 10))
        self.pb2 = ttk.Progressbar(fr, length=520, mode="determinate"); self.pb2.pack(pady=(0, 3))
        self.dv2 = tk.StringVar(value=self.t(10)); ttk.Label(fr, textvariable=self.dv2, font=("Segoe UI", 9, "bold")).pack(anchor="w")
    def sw(self):
        if not self.run: self.lg = "en" if self.lg == "fr" else "fr"; self.ui()
    def sel(self):
        p = filedialog.askopenfilename(title=self.t(11), filetypes=[("NUP", "*.nup"), ("All", "*.*")])
        if p: self.src = p; self.fv.set(self.t(4).format(os.path.basename(p))); self.b2.config(state="normal"); self.pb1["value"] = 0; self.pb2["value"] = 0; self.dv1.set(self.t(9)); self.dv2.set(self.t(10))
    def upd(self, s=None, v1=None, d1=None, v2=None, d2=None):
        self.r.after(0, lambda: (self.sv.set(s) if s else None, self.pb1.configure(value=v1) if v1 is not None else None, self.dv1.set(d1) if d1 else None, self.pb2.configure(value=v2) if v2 is not None else None, self.dv2.set(d2) if d2 else None))
    def stop(self): self.ev.set(); self.b3.config(state="disabled")
    def close(self):
        if self.run: self.ev.set()
        self.r.destroy()
    def go(self):
        self.ev.clear(); self.run = True; self.b1.config(state="disabled"); self.b2.config(state="disabled"); self.b3.config(state="normal")
        threading.Thread(target=self.work, daemon=True).start()
    def work(self):
        src = os.path.abspath(self.src); wd = os.path.dirname(src); bn = os.path.splitext(os.path.basename(src))[0]
        td = os.path.join(wd, f"_tmp_{bn}"); out = os.path.join(wd, f"{bn}_FIXED_RAW.nup"); ab = False
        try:
            t0 = time.time(); self.upd(self.t(12), 100, "", 1, ""); ext_b = max(1, fix_toc_and_size(src))
            if os.path.exists(td): shutil.rmtree(td)
            grand_b = ext_b * 2; GB = 1024**3
            gs = {"b": 0, "t": time.time(), "lu": 0.0, "l": "BASE"}; oread = NupReader.read_file
            def tread(sr, idx):
                if self.ev.is_set(): raise InterruptedError()
                data = oread(sr, idx); gs["b"] += len(data); now = time.time()
                if now - gs["lu"] >= 0.25 or gs["b"] >= ext_b:
                    gs["lu"] = now; c1 = min(gs["b"], ext_b); p1 = min(100, int(c1 * 100 / ext_b)); e1 = now - gs["t"]
                    p2 = min(50, int(c1 * 100 / grand_b)); e2 = now - t0
                    d1 = self.t(14).format(p1, c1/GB, ext_b/GB, eta((ext_b - c1) / (c1 / e1) if e1 > 0.5 and c1 > 0 else -1))
                    d2 = self.t(15).format(p2, c1/GB, grand_b/GB, eta((grand_b - c1) / (c1 / e2) if e2 > 0.5 and c1 > 0 else -1))
                    self.upd(self.t(13).format(gs["l"]), p1, d1, p2, d2)
                return data
            with patch.object(NupReader, "read_file", tread):
                gs["l"] = "BASE"; self.upd(self.t(13).format("BASE"))
                sys.argv = ["nup", "extract", "--package", "base", src, os.path.join(td, "base")]; nup_main()
                if self.ev.is_set(): raise InterruptedError()
                gs["l"] = "ADDON (DLC)"; self.upd(self.t(13).format("ADDON (DLC)"))
                sys.argv = ["nup", "extract", "--package", "addon", src, os.path.join(td, "dlc", "04004D300C5AF001", "0")]; nup_main()
            if self.ev.is_set(): raise InterruptedError()
            self.upd(self.t(16), 100, "", 50, "")
            for rt, _, fl in os.walk(os.path.join(td, "dlc")):
                if rt.endswith(os.path.join("DlcArena", "Lobby", "Step01")) and "MeteorArea.bfres.cmp" in fl:
                    dd = os.path.join(rt.split(os.path.join("gfx", "Step"))[0], "gfx", "Step", "Decor", "Map", "Town", "Town", "Step01")
                    os.makedirs(dd, exist_ok=True); shutil.copy2(os.path.join(rt, "MeteorArea.bfres.cmp"), os.path.join(dd, "MeteorArea.bfres.cmp")); break
            tp_b = max(1, sum(os.path.getsize(os.path.join(rt, f)) for rt, _, fl in os.walk(td) for f in fl))
            grand_b = ext_b + tp_b; ps = {"b": 0, "t": time.time(), "lu": 0.0}; oopen = open
            def topen(fl, md="r", *a, **k):
                if self.ev.is_set(): raise InterruptedError()
                if "r" in md and isinstance(fl, str) and fl.startswith(td) and os.path.isfile(fl):
                    ps["b"] += os.path.getsize(fl); now = time.time()
                    if now - ps["lu"] >= 0.25 or ps["b"] >= tp_b:
                        ps["lu"] = now; c1 = min(ps["b"], tp_b); p1 = min(100, int(c1 * 100 / tp_b)); e1 = now - ps["t"]
                        cg = ext_b + c1; p2 = min(100, int(cg * 100 / grand_b)); e2 = now - t0
                        d1 = self.t(14).format(p1, c1/GB, tp_b/GB, eta((tp_b - c1) / (c1 / e1) if e1 > 0.5 and c1 > 0 else -1))
                        d2 = self.t(15).format(p2, cg/GB, grand_b/GB, eta((grand_b - cg) / (cg / e2) if e2 > 0.5 and cg > 0 else -1))
                        self.upd(self.t(17), p1, d1, p2, d2)
                return oopen(fl, md, *a, **k)
            with patch.object(nup.pack, "have_zstd", return_value=False), patch("builtins.open", side_effect=topen):
                sys.argv = ["nup", "pack", td, out, "--title-id", "04004d300c5ae001", "--name", "Kirby and the Forgotten Land + Star-Crossed Worlds"]; nup_main()
            tt = eta(time.time() - t0); self.upd(self.t(18), 100, "", 100, os.path.basename(out))
            self.r.after(0, lambda: messagebox.showinfo(self.t(18), self.t(19).format(tt, out)))
        except InterruptedError:
            ab = True; self.upd(self.t(21), 0, self.t(9), 0, self.t(10)); self.r.after(0, lambda: messagebox.showwarning(self.t(21), self.t(22)))
        except Exception as e:
            ab = True; self.upd(self.t(20), 0, str(e), 0, ""); self.r.after(0, lambda: messagebox.showerror(self.t(20), str(e)))
        finally:
            self.run = False
            if os.path.exists(td): shutil.rmtree(td, ignore_errors=True)
            if ab and os.path.exists(out):
                try: os.remove(out)
                except OSError: pass
            self.r.after(0, lambda: (self.b1.config(state="normal"), self.b2.config(state="normal"), self.b3.config(state="disabled")))

if __name__ == "__main__":
    rt = tk.Tk(); App(rt); rt.mainloop()
