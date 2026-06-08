"""VoiceFixer UI — тест на разных файлах."""
import os, glob, shutil, threading, winsound
os.environ["TQDM_DISABLE"] = "1"
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

TEMP_DIR = "_vf_temp"
WORK_DIR = r"E:\tools\vf_work"

BG  = "#1e1e2e"
FG  = "#cdd6f4"
ENT = "#313244"
ACC = "#89b4fa"
GRN = "#a6e3a1"
YLW = "#f9e2af"
RED = "#f38ba8"
DIM = "#6c7086"

MODES = {
    "0 — всё (деревербация + денойз + суперрез)": 0,
    "1 — без суперрезолюции":                     1,
    "2 — только суперрезолюция":                  2,
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("VoiceFixer")
        self.geometry("860x580")
        self.configure(bg=BG)
        self._stop    = threading.Event()
        self._items   = {}
        self._in_dir  = ""
        self._temp_dir = ""
        self._vf      = None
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

        # ── Режим ──────────────────────────────────────────────────
        mf = tk.Frame(self, bg=BG)
        mf.pack(fill="x", padx=10, pady=4)
        tk.Label(mf, text="Режим:", bg=BG, fg=FG,
                 font=("Segoe UI", 9)).pack(side="left")
        self.mode_var = tk.StringVar(value=list(MODES.keys())[0])
        ttk.Combobox(mf, textvariable=self.mode_var,
                     values=list(MODES.keys()), state="readonly", width=50
                     ).pack(side="left", padx=6)
        tk.Label(mf, text="(первый запуск скачивает модели ~1.5GB)", bg=BG, fg=DIM,
                 font=("Segoe UI", 8)).pack(side="left")

        # ── Список ─────────────────────────────────────────────────
        fr = tk.Frame(self, bg=BG)
        fr.pack(fill="both", expand=True, padx=10, pady=4)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background=ENT, foreground=FG,
                        fieldbackground=ENT, rowheight=24)
        style.configure("Treeview.Heading", background="#45475a", foreground=FG)
        style.map("Treeview", background=[("selected", "#585b70")])

        cols = ("Файл", "Режим", "Статус")
        self.tree = ttk.Treeview(fr, columns=cols, show="headings", selectmode="browse")
        for c, w in zip(cols, [460, 250, 100]):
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
        pf.pack(fill="x", padx=10, pady=(0, 4))
        self.btn_orig = tk.Button(pf, text="▶  Оригинал", bg=ENT, fg=GRN,
                                  relief="flat", font=("Segoe UI", 9, "bold"),
                                  command=self._play_orig, state="disabled")
        self.btn_orig.pack(side="left", padx=6, pady=5, ipady=2, ipadx=8)
        self.btn_new = tk.Button(pf, text="▶  Обработанный", bg=ENT, fg=ACC,
                                 relief="flat", font=("Segoe UI", 9, "bold"),
                                 command=self._play_new, state="disabled")
        self.btn_new.pack(side="left", padx=4, pady=5, ipady=2, ipadx=8)
        tk.Button(pf, text="⏹", bg=ENT, fg=FG, relief="flat", font=("Segoe UI", 10),
                  command=self._stop_play).pack(side="left", padx=6, pady=5, ipady=2, ipadx=6)
        self.play_lbl = tk.Label(pf, text="", bg=ENT, fg=DIM, font=("Segoe UI", 8))
        self.play_lbl.pack(side="left", padx=8)

        # ── Кнопки ─────────────────────────────────────────────────
        bf = tk.Frame(self, bg=BG)
        bf.pack(fill="x", padx=10, pady=8)

        tk.Button(bf, text="Прогнать папку", bg=ACC, fg=BG,
                  relief="flat", font=("Segoe UI", 10, "bold"),
                  command=self._run_folder).pack(side="left", ipady=4, ipadx=12, padx=(0, 6))

        self.btn_rerun = tk.Button(bf, text="Перепрогнать выбранный", bg=ENT, fg=YLW,
                                   relief="flat", font=("Segoe UI", 9),
                                   command=self._rerun_selected, state="disabled")
        self.btn_rerun.pack(side="left", ipady=4, ipadx=8, padx=4)

        self.btn_stop = tk.Button(bf, text="Стоп", bg=ENT, fg=RED,
                                  relief="flat", font=("Segoe UI", 9),
                                  command=lambda: self._stop.set(), state="disabled")
        self.btn_stop.pack(side="left", ipady=4, ipadx=10, padx=4)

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

    def _load_vf(self):
        if self._vf is None:
            from voicefixer import VoiceFixer
            self._vf = VoiceFixer()
        return self._vf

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
        os.makedirs(WORK_DIR, exist_ok=True)

        self.tree.delete(*self.tree.get_children())
        self._items.clear()
        mode_label = self.mode_var.get()

        for f in files:
            name = os.path.basename(f)
            out  = os.path.join(self._temp_dir, name)
            iid  = self.tree.insert("", "end", values=(name, mode_label[:30], "—"))
            self._items[iid] = {"orig": f, "out": out, "mode": MODES[mode_label]}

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
        e["mode"] = MODES[self.mode_var.get()]
        self._set_row(iid, "...", "run")
        threading.Thread(target=self._process_one, args=(iid, e), daemon=True).start()

    def _process_file(self, in_path, out_path, mode):
        import tempfile, soundfile as sf, shutil as sh
        vf = self._load_vf()
        # VoiceFixer требует простой ASCII путь для выхода
        tmp_out = os.path.join(WORK_DIR, "vf_out.wav")
        vf.restore(input=in_path, output=tmp_out, cuda=True, mode=mode)
        sh.move(tmp_out, out_path)

    def _process_one(self, iid, e):
        try:
            self._process_file(e["orig"], e["out"], e["mode"])
            self.after(0, lambda: (self._set_row(iid, "OK", "ok"), self._on_select()))
        except Exception as ex:
            msg = str(ex)[:60]
            self.after(0, lambda m=msg: (
                self._set_row(iid, "ERR", "err"),
                self.status_lbl.configure(text=m)
            ))

    def _worker(self, jobs):
        total = len(jobs)
        self.after(0, lambda: self.status_lbl.configure(text="загрузка моделей..."))
        try:
            self._load_vf()
        except Exception as ex:
            self.after(0, lambda: self.status_lbl.configure(text=f"ошибка загрузки: {ex}"))
            self.after(0, self._after_run)
            return

        for i, (iid, e) in enumerate(jobs, 1):
            if self._stop.is_set():
                break
            self.after(0, lambda i=iid: self._set_row(i, "...", "run"))
            self.after(0, lambda idx=i: self.status_lbl.configure(text=f"{idx}/{total}"))
            try:
                self._process_file(e["orig"], e["out"], e["mode"])
                self.after(0, lambda i=iid: (self._set_row(i, "OK", "ok"), self._on_select()))
            except Exception as ex:
                msg = str(ex)[:60]
                with open(r"E:\tools\vf_ui_errors.log", "a", encoding="utf-8") as lf:
                    import traceback
                    lf.write(f"FILE: {e.get('orig')}\n{traceback.format_exc()}\n---\n")
                self.after(0, lambda i=iid, m=msg: (
                    self._set_row(i, "ERR", "err"),
                    self.status_lbl.configure(text=m)
                ))
        self.after(0, self._after_run)

    def _after_run(self):
        self.btn_stop.configure(state="disabled")
        self.status_lbl.configure(text="готово — слушайте и подтвердите")
        self.btn_confirm.configure(state="normal")
        self.btn_cancel.configure(state="normal")

    # ── Подтвердить / Отменить ────────────────────────────────────

    def _confirm(self):
        if not messagebox.askyesno("Подтвердить?",
                "Заменить оригинальные файлы обработанными?"):
            return
        errors = 0
        for f in glob.glob(os.path.join(self._temp_dir, "*.wav")):
            try:
                shutil.move(f, os.path.join(self._in_dir, os.path.basename(f)))
            except Exception:
                errors += 1
        shutil.rmtree(self._temp_dir, ignore_errors=True)
        self.status_lbl.configure(text="Готово" + (f" (ошибок: {errors})" if errors else ""))
        self.btn_confirm.configure(state="disabled")
        self.btn_cancel.configure(state="disabled")
        for e in self._items.values():
            e["out"] = e["orig"]

    def _cancel_temp(self):
        if not messagebox.askyesno("Отменить?", "Удалить временную папку?"):
            return
        shutil.rmtree(self._temp_dir, ignore_errors=True)
        self.status_lbl.configure(text="temp удалён")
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
        self.btn_orig.configure(state="normal" if os.path.exists(e.get("orig","")) else "disabled")
        self.btn_new.configure(state="normal"  if os.path.exists(e.get("out",""))  else "disabled")
        self.btn_rerun.configure(state="normal")

    def _play_orig(self):
        sel = self.tree.selection()
        if not sel: return
        path = self._items.get(sel[0], {}).get("orig", "")
        if os.path.exists(path):
            self.play_lbl.configure(text=f"[ориг] {os.path.basename(path)}")
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)

    def _play_new(self):
        sel = self.tree.selection()
        if not sel: return
        path = self._items.get(sel[0], {}).get("out", "")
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
        vals[2] = status
        self.tree.item(iid, values=vals, tags=(tag,) if tag else ())


if __name__ == "__main__":
    App().mainloop()
