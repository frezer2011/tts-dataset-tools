"""NVIDIA Audio Effects UI."""
import os, ctypes, threading, glob, shutil, winsound
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import soundfile as sf
import librosa

SDK_DIR   = r"C:\Program Files\NVIDIA Corporation\NVIDIA Audio Effects SDK"
MODEL_DIR = os.path.join(SDK_DIR, "models")
SDK_DLL   = os.path.join(SDK_DIR, "NVAudioEffects.dll")

os.add_dll_directory(SDK_DIR)
dll = ctypes.CDLL(SDK_DLL)

NvAFX_Handle = ctypes.c_void_p
c_float_p    = ctypes.POINTER(ctypes.c_float)
c_float_pp   = ctypes.POINTER(c_float_p)

dll.NvAFX_CreateEffect.argtypes  = [ctypes.c_char_p, ctypes.POINTER(NvAFX_Handle)]
dll.NvAFX_CreateEffect.restype   = ctypes.c_int
dll.NvAFX_SetString.argtypes     = [NvAFX_Handle, ctypes.c_char_p, ctypes.c_char_p]
dll.NvAFX_SetString.restype      = ctypes.c_int
dll.NvAFX_SetFloat.argtypes      = [NvAFX_Handle, ctypes.c_char_p, ctypes.c_float]
dll.NvAFX_SetFloat.restype       = ctypes.c_int
dll.NvAFX_GetU32.argtypes        = [NvAFX_Handle, ctypes.c_char_p, ctypes.POINTER(ctypes.c_uint32)]
dll.NvAFX_GetU32.restype         = ctypes.c_int
dll.NvAFX_Load.argtypes          = [NvAFX_Handle]
dll.NvAFX_Load.restype           = ctypes.c_int
dll.NvAFX_Run.argtypes           = [NvAFX_Handle, c_float_pp, c_float_pp, ctypes.c_uint32, ctypes.c_uint32]
dll.NvAFX_Run.restype            = ctypes.c_int
dll.NvAFX_DestroyEffect.argtypes = [NvAFX_Handle]
dll.NvAFX_DestroyEffect.restype  = ctypes.c_int

TARGET_SR = 48000
MODELS    = ["denoiser", "dereverb", "dereverb_denoiser"]
MODEL_FILES = {
    "denoiser":          "denoiser_48k.trtpkg",
    "dereverb":          "dereverb_48k.trtpkg",
    "dereverb_denoiser": "dereverb_denoiser_48k.trtpkg",
}
TEMP_DIR = "_nvafx_temp"

BG  = "#1e1e2e"
FG  = "#cdd6f4"
ENT = "#313244"
ACC = "#89b4fa"
GRN = "#a6e3a1"
YLW = "#f9e2af"
RED = "#f38ba8"
DIM = "#6c7086"


def process_file(in_path, out_path, effect, intensity):
    audio, sr = sf.read(in_path, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != TARGET_SR:
        audio = librosa.resample(audio, orig_sr=sr, target_sr=TARGET_SR)

    handle = NvAFX_Handle()
    if dll.NvAFX_CreateEffect(effect.encode(), ctypes.byref(handle)) != 0:
        raise RuntimeError(f"CreateEffect failed: {effect}")
    dll.NvAFX_SetString(handle, b"model_path",
                        os.path.join(MODEL_DIR, MODEL_FILES[effect]).encode())
    dll.NvAFX_SetFloat(handle, b"intensity_ratio", ctypes.c_float(intensity))
    if dll.NvAFX_Load(handle) != 0:
        raise RuntimeError("Load failed")

    frame_size = ctypes.c_uint32(0)
    dll.NvAFX_GetU32(handle, b"num_input_samples_per_frame", ctypes.byref(frame_size))
    frame_size = frame_size.value

    warmup = frame_size * 8
    padded = np.concatenate([np.tile(audio[:frame_size], 8), audio])
    pad = (-len(padded)) % frame_size
    if pad:
        padded = np.append(padded, np.zeros(pad, dtype=np.float32))

    out = np.zeros_like(padded)
    for i in range(0, len(padded), frame_size):
        ic = padded[i:i+frame_size].copy()
        oc = np.zeros(frame_size, dtype=np.float32)
        ip = ic.ctypes.data_as(c_float_p)
        op = oc.ctypes.data_as(c_float_p)
        dll.NvAFX_Run(handle,
                      ctypes.cast(ctypes.byref(ip), c_float_pp),
                      ctypes.cast(ctypes.byref(op), c_float_pp),
                      frame_size, 1)
        out[i:i+frame_size] = oc

    dll.NvAFX_DestroyEffect(handle)
    out = out[warmup:]
    if pad:
        out = out[:-pad]
    sf.write(out_path, out, TARGET_SR)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NVIDIA Audio Effects")
        self.geometry("860x620")
        self.configure(bg=BG)
        self._stop  = threading.Event()
        self._items = {}
        self._in_dir = ""
        self._temp_dir = ""
        self._build()

    def _build(self):
        # ── Папка ──────────────────────────────────────────────────
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=10, pady=8)
        tk.Label(top, text="Папка:", bg=BG, fg=FG, width=8, anchor="w",
                 font=("Segoe UI", 9)).pack(side="left")
        self.in_var = tk.StringVar()
        tk.Entry(top, textvariable=self.in_var, bg=ENT, fg=FG,
                 insertbackground=FG, width=68, relief="flat",
                 font=("Consolas", 9)).pack(side="left", padx=4)
        tk.Button(top, text="...", bg=ENT, fg=FG, relief="flat", width=3,
                  command=self._pick).pack(side="left")

        # ── Настройки ──────────────────────────────────────────────
        sf_ = tk.Frame(self, bg=BG)
        sf_.pack(fill="x", padx=10, pady=4)
        tk.Label(sf_, text="Модель:", bg=BG, fg=FG,
                 font=("Segoe UI", 9)).pack(side="left")
        self.model_var = tk.StringVar(value="dereverb_denoiser")
        ttk.Combobox(sf_, textvariable=self.model_var,
                     values=MODELS, state="readonly", width=20
                     ).pack(side="left", padx=6)
        tk.Label(sf_, text="Интенсивность:", bg=BG, fg=FG,
                 font=("Segoe UI", 9)).pack(side="left", padx=(16,0))
        self.intensity_var = tk.DoubleVar(value=0.7)
        tk.Scale(sf_, variable=self.intensity_var, from_=0.1, to=1.0,
                 resolution=0.05, orient="horizontal", length=220,
                 bg=BG, fg=FG, troughcolor=ENT, highlightthickness=0,
                 activebackground=ACC, font=("Segoe UI", 8)
                 ).pack(side="left", padx=4)
        lbl = tk.Label(sf_, text="0.70", bg=BG, fg=ACC,
                       font=("Segoe UI", 10, "bold"), width=4)
        lbl.pack(side="left")
        self.intensity_var.trace_add("write",
            lambda *_: lbl.configure(text=f"{self.intensity_var.get():.2f}"))

        # ── Список ─────────────────────────────────────────────────
        fr = tk.Frame(self, bg=BG)
        fr.pack(fill="both", expand=True, padx=10, pady=4)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background=ENT, foreground=FG,
                        fieldbackground=ENT, rowheight=24)
        style.configure("Treeview.Heading", background="#45475a", foreground=FG)
        style.map("Treeview", background=[("selected", "#585b70")])

        cols = ("Файл", "Модель", "Интенс.", "Статус")
        self.tree = ttk.Treeview(fr, columns=cols, show="headings",
                                 selectmode="browse")
        for c, w in zip(cols, [420, 140, 80, 100]):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=w, anchor="w")
        self.tree.tag_configure("ok",  foreground=GRN)
        self.tree.tag_configure("err", foreground=RED)
        self.tree.tag_configure("run", foreground=YLW)

        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # ── Плеер ──────────────────────────────────────────────────
        pf = tk.Frame(self, bg=ENT)
        pf.pack(fill="x", padx=10, pady=(0,4))
        self.btn_orig = tk.Button(pf, text="▶  Оригинал", bg=ENT, fg=GRN,
                                  relief="flat", font=("Segoe UI", 9, "bold"),
                                  command=self._play_orig, state="disabled")
        self.btn_orig.pack(side="left", padx=6, pady=5, ipady=2, ipadx=8)
        self.btn_new = tk.Button(pf, text="▶  Обработанный", bg=ENT, fg=ACC,
                                 relief="flat", font=("Segoe UI", 9, "bold"),
                                 command=self._play_new, state="disabled")
        self.btn_new.pack(side="left", padx=4, pady=5, ipady=2, ipadx=8)
        tk.Button(pf, text="⏹", bg=ENT, fg=FG, relief="flat",
                  font=("Segoe UI", 10),
                  command=self._stop_play).pack(side="left", padx=6, pady=5, ipady=2, ipadx=6)
        self.play_lbl = tk.Label(pf, text="", bg=ENT, fg=DIM, font=("Segoe UI", 8))
        self.play_lbl.pack(side="left", padx=8)

        # ── Кнопки ─────────────────────────────────────────────────
        bf = tk.Frame(self, bg=BG)
        bf.pack(fill="x", padx=10, pady=8)

        tk.Button(bf, text="Прогнать папку", bg=ACC, fg=BG,
                  relief="flat", font=("Segoe UI", 10, "bold"),
                  command=self._run_folder).pack(side="left", ipady=4, ipadx=12, padx=(0,6))

        self.btn_rerun = tk.Button(bf, text="Перепрогнать выбранный", bg=ENT, fg=YLW,
                                   relief="flat", font=("Segoe UI", 9),
                                   command=self._rerun_selected, state="disabled")
        self.btn_rerun.pack(side="left", ipady=4, ipadx=8, padx=4)

        self.btn_stop = tk.Button(bf, text="Стоп", bg=ENT, fg=RED,
                                  relief="flat", font=("Segoe UI", 9),
                                  command=lambda: self._stop.set(), state="disabled")
        self.btn_stop.pack(side="left", ipady=4, ipadx=10, padx=4)

        # Разделитель
        tk.Frame(bf, bg="#45475a", width=2, height=28).pack(side="left", padx=12, fill="y")

        self.btn_confirm = tk.Button(bf, text="Подтвердить — заменить оригиналы",
                                     bg=GRN, fg=BG, relief="flat",
                                     font=("Segoe UI", 9, "bold"),
                                     command=self._confirm, state="disabled")
        self.btn_confirm.pack(side="left", ipady=4, ipadx=10, padx=4)

        self.btn_cancel = tk.Button(bf, text="Отменить — удалить temp",
                                    bg=ENT, fg=RED, relief="flat",
                                    font=("Segoe UI", 9),
                                    command=self._cancel_temp, state="disabled")
        self.btn_cancel.pack(side="left", ipady=4, ipadx=8, padx=4)

        self.status_lbl = tk.Label(bf, text="", bg=BG, fg=YLW, font=("Segoe UI", 9))
        self.status_lbl.pack(side="right")

    # ── Логика ─────────────────────────────────────────────────────

    def _pick(self):
        d = filedialog.askdirectory(initialdir=self.in_var.get() or r"E:\datasets")
        if d:
            self.in_var.set(d.replace("/", "\\"))

    def _run_folder(self):
        in_dir = self.in_var.get().strip()
        if not in_dir or not os.path.isdir(in_dir):
            messagebox.showerror("Ошибка", "Выберите папку")
            return
        files = sorted(glob.glob(os.path.join(in_dir, "*.wav")))
        if not files:
            messagebox.showinfo("", "WAV файлы не найдены")
            return

        self._in_dir   = in_dir
        self._temp_dir = os.path.join(in_dir, TEMP_DIR)
        os.makedirs(self._temp_dir, exist_ok=True)

        self.tree.delete(*self.tree.get_children())
        self._items.clear()
        model     = self.model_var.get()
        intensity = self.intensity_var.get()

        for f in files:
            name = os.path.basename(f)
            out  = os.path.join(self._temp_dir, name)
            iid  = self.tree.insert("", "end",
                                    values=(name, model, f"{intensity:.2f}", "—"))
            self._items[iid] = {"orig": f, "out": out,
                                "model": model, "intensity": intensity}

        self._stop.clear()
        self.btn_stop.configure(state="normal")
        self.btn_confirm.configure(state="disabled")
        self.btn_cancel.configure(state="disabled")
        threading.Thread(target=self._worker,
                         args=(list(self._items.items()),), daemon=True).start()

    def _rerun_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        e   = self._items.get(iid)
        if not e:
            return
        e["model"]     = self.model_var.get()
        e["intensity"] = self.intensity_var.get()
        self._set_row(iid, "...", "run")
        threading.Thread(target=self._process_one,
                         args=(iid, e), daemon=True).start()

    def _process_one(self, iid, e):
        try:
            process_file(e["orig"], e["out"], e["model"], e["intensity"])
            self.after(0, lambda: (self._set_row(iid, "OK", "ok"), self._on_select()))
        except Exception:
            self.after(0, lambda: self._set_row(iid, "ERR", "err"))

    def _worker(self, jobs):
        total = len(jobs)
        for i, (iid, e) in enumerate(jobs, 1):
            if self._stop.is_set():
                break
            self.after(0, lambda i=iid: self._set_row(i, "...", "run"))
            self.after(0, lambda idx=i: self.status_lbl.configure(text=f"{idx}/{total}"))
            try:
                process_file(e["orig"], e["out"], e["model"], e["intensity"])
                self.after(0, lambda i=iid: (self._set_row(i, "OK", "ok"), self._on_select()))
            except Exception:
                self.after(0, lambda i=iid: self._set_row(i, "ERR", "err"))
        self.after(0, self._after_run)

    def _after_run(self):
        self.btn_stop.configure(state="disabled")
        self.status_lbl.configure(text="готово — слушайте и подтвердите")
        self.btn_confirm.configure(state="normal")
        self.btn_cancel.configure(state="normal")

    # ── Подтвердить / Отменить ────────────────────────────────────

    def _confirm(self):
        if not messagebox.askyesno("Подтвердить?",
                "Заменить оригинальные файлы обработанными?\nОтменить будет нельзя."):
            return
        temp = self._temp_dir
        in_dir = self._in_dir
        errors = 0
        for f in glob.glob(os.path.join(temp, "*.wav")):
            try:
                dst = os.path.join(in_dir, os.path.basename(f))
                shutil.move(f, dst)
            except Exception:
                errors += 1
        try:
            shutil.rmtree(temp, ignore_errors=True)
        except Exception:
            pass
        msg = "Готово — оригиналы заменены"
        if errors:
            msg += f" (ошибок: {errors})"
        self.status_lbl.configure(text=msg)
        self.btn_confirm.configure(state="disabled")
        self.btn_cancel.configure(state="disabled")
        # Обновляем пути в items на оригиналы
        for e in self._items.values():
            e["out"] = e["orig"]

    def _cancel_temp(self):
        if not messagebox.askyesno("Отменить?",
                "Удалить временную папку с обработанными файлами?"):
            return
        try:
            shutil.rmtree(self._temp_dir, ignore_errors=True)
        except Exception:
            pass
        self.status_lbl.configure(text="temp удалён, оригиналы не тронуты")
        self.btn_confirm.configure(state="disabled")
        self.btn_cancel.configure(state="disabled")
        for e in self._items.values():
            e["out"] = ""
        self._on_select()

    # ── Плеер ─────────────────────────────────────────────────────

    def _on_select(self, event=None):
        sel = self.tree.selection()
        if not sel:
            self.btn_orig.configure(state="disabled")
            self.btn_new.configure(state="disabled")
            self.btn_rerun.configure(state="disabled")
            return
        e = self._items.get(sel[0], {})
        self.btn_orig.configure(
            state="normal" if os.path.exists(e.get("orig","")) else "disabled")
        self.btn_new.configure(
            state="normal" if os.path.exists(e.get("out",""))  else "disabled")
        self.btn_rerun.configure(state="normal")

    def _play_orig(self):
        sel = self.tree.selection()
        if not sel:
            return
        path = self._items.get(sel[0], {}).get("orig","")
        if os.path.exists(path):
            self.play_lbl.configure(text=f"[ориг] {os.path.basename(path)}")
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)

    def _play_new(self):
        sel = self.tree.selection()
        if not sel:
            return
        path = self._items.get(sel[0], {}).get("out","")
        if os.path.exists(path):
            self.play_lbl.configure(text=f"[обр] {os.path.basename(path)}")
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)

    def _stop_play(self):
        winsound.PlaySound(None, winsound.SND_ASYNC)
        self.play_lbl.configure(text="")

    def _set_row(self, iid, status, tag=""):
        if not self.tree.exists(iid):
            return
        e    = self._items.get(iid, {})
        vals = list(self.tree.item(iid, "values"))
        vals[1] = e.get("model", vals[1])
        vals[2] = f"{e.get('intensity', 0.7):.2f}"
        vals[3] = status
        self.tree.item(iid, values=vals, tags=(tag,) if tag else ())


if __name__ == "__main__":
    App().mainloop()
