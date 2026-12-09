"""Voice Play - giao diện chính (tkinter)."""
import json
import math
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import numpy as np
import sounddevice as sd

from voiceplay.engine import VoiceProcessor, estimate_f0

APP_NAME = "Voice Play"
BLUE = "#1677FF"
DARK = "#0B1F44"
BG = "#F2F6FF"

# tên: (cao độ st, formant st, độ sáng %, mức lọc ồn)
PRESETS = {
    "Cậu Vàng (mặc định)": (9, 4, 35, 2),
    "Giọng nữ": (5, 3, 25, 2),
    "Trẻ em": (10, 6, 40, 2),
    "Giọng trầm": (-4, -3, 10, 2),
    "Giọng gốc (chỉ lọc ồn)": (0, 0, 0, 2),
}
TARGET_F0 = 320.0   # cao độ mục tiêu của giọng "Cậu Vàng"
NOISE_NAMES = ["Tắt", "Nhẹ", "Vừa (quán)", "Mạnh (quán rất ồn)"]


def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


def settings_path():
    d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "VoicePlay")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "settings.json")


def list_devices(host_name, kind):
    """Trả về [(tên hiển thị, index)] của thiết bị vào/ra trong một kiểu âm thanh."""
    res = []
    try:
        hostapis = sd.query_hostapis()
        for i, dev in enumerate(sd.query_devices()):
            ha = hostapis[dev["hostapi"]]["name"]
            if host_name not in ha:
                continue
            ch = dev["max_input_channels"] if kind == "in" else dev["max_output_channels"]
            if ch > 0:
                res.append((dev["name"], i))
    except Exception:
        pass
    return res


class VoicePlayApp:
    def __init__(self, root):
        self.root = root
        root.title(APP_NAME)
        root.geometry("470x780")
        root.minsize(440, 740)
        root.configure(bg=BG)
        try:
            root.iconbitmap(resource_path("assets/voiceplay.ico"))
        except Exception:
            pass
        self.stream = None
        self.proc = None
        self.running = False
        self.cfg = self._load()
        self._build()
        self._refresh_devices()
        self._apply_cfg()
        root.protocol("WM_DELETE_WINDOW", self._close)
        self._tick()

    # ------------------------------------------------------------------ cấu hình
    def _load(self):
        try:
            with open(settings_path(), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save(self):
        try:
            self.cfg.update({
                "host": self.host_var.get(),
                "mic": self.mic_var.get(),
                "out": self.out_var.get(),
                "pitch": self.pitch_var.get(),
                "formant": self.formant_var.get(),
                "bright": self.bright_var.get(),
                "volume": self.vol_var.get(),
                "noise": self.noise_var.get(),
                "preset": self.preset_var.get(),
            })
            with open(settings_path(), "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ------------------------------------------------------------------ giao diện
    def _build(self):
        r = self.root
        head = tk.Frame(r, bg=BLUE, height=90)
        head.pack(fill="x")
        head.pack_propagate(False)
        try:
            self.logo = tk.PhotoImage(file=resource_path("assets/logo.png")).subsample(4, 4)
            tk.Label(head, image=self.logo, bg=BLUE).pack(side="left", padx=(18, 10))
        except Exception:
            pass
        tk.Label(head, text="Voice Play", bg=BLUE, fg="white",
                 font=("Segoe UI", 22, "bold")).pack(side="left")
        tk.Label(head, text="Đổi giọng • Lọc ồn", bg=BLUE, fg="#CFE2FF",
                 font=("Segoe UI", 10)).pack(side="left", padx=10, pady=(14, 0))

        body = tk.Frame(r, bg=BG)
        body.pack(fill="both", expand=True, padx=18, pady=10)

        st = ttk.Style()
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("TCombobox", padding=4)
        st.configure("Horizontal.TScale", background=BG)
        st.configure("Big.TButton", font=("Segoe UI", 14, "bold"), padding=10)

        def label(text, pad=(10, 2)):
            tk.Label(body, text=text, bg=BG, fg=DARK, font=("Segoe UI", 10, "bold"),
                     anchor="w").pack(fill="x", pady=pad)

        # --- thiết bị
        label("Kiểu âm thanh", (0, 2))
        self.host_var = tk.StringVar(value="MME")
        hf = tk.Frame(body, bg=BG)
        hf.pack(fill="x")
        for text, val in (("Ổn định (MME)", "MME"), ("Độ trễ thấp (WASAPI)", "WASAPI")):
            tk.Radiobutton(hf, text=text, value=val, variable=self.host_var, bg=BG,
                           command=self._refresh_devices, font=("Segoe UI", 9)).pack(side="left", padx=(0, 12))

        label("Micro (đầu vào)")
        self.mic_var = tk.StringVar()
        self.mic_cb = ttk.Combobox(body, textvariable=self.mic_var, state="readonly")
        self.mic_cb.pack(fill="x")
        label("Loa / Tai nghe / Cáp ảo (đầu ra)")
        self.out_var = tk.StringVar()
        self.out_cb = ttk.Combobox(body, textvariable=self.out_var, state="readonly")
        self.out_cb.pack(fill="x")

        # --- nút bật/tắt
        self.btn = tk.Button(body, text="▶  BẬT ĐỔI GIỌNG", bg=BLUE, fg="white", bd=0,
                             activebackground="#0F5FD0", activeforeground="white",
                             font=("Segoe UI", 14, "bold"), pady=10, command=self.toggle)
        self.btn.pack(fill="x", pady=(14, 4))
        self.status = tk.Label(body, text="Đang tắt", bg=BG, fg="#5B6B8C", font=("Segoe UI", 9))
        self.status.pack()

        # --- meter
        mf = tk.Frame(body, bg=BG)
        mf.pack(fill="x", pady=(6, 0))
        self.meter_in = self._meter(mf, "Mic vào ")
        self.meter_out = self._meter(mf, "Giọng ra")

        # --- giọng
        label("Kiểu giọng", (12, 2))
        self.preset_var = tk.StringVar(value=list(PRESETS)[0])
        pcb = ttk.Combobox(body, textvariable=self.preset_var, state="readonly", values=list(PRESETS))
        pcb.pack(fill="x")
        pcb.bind("<<ComboboxSelected>>", lambda e: self._apply_preset())

        self.pitch_var = tk.DoubleVar(value=9)
        self.formant_var = tk.DoubleVar(value=4)
        self.bright_var = tk.DoubleVar(value=35)
        self.vol_var = tk.DoubleVar(value=100)
        self._slider(body, "Cao độ (bán cung)", self.pitch_var, -12, 20, "{:+.0f}")
        self._slider(body, "Formant (độ trẻ/mỏng của giọng)", self.formant_var, -8, 10, "{:+.0f}")
        self._slider(body, "Độ sáng giọng", self.bright_var, 0, 100, "{:.0f}%")
        self._slider(body, "Âm lượng", self.vol_var, 20, 200, "{:.0f}%")

        tk.Button(body, text="🎯  Đo giọng của tôi và tự chỉnh cao độ", bg="white", fg=BLUE,
                  bd=1, relief="solid", font=("Segoe UI", 10, "bold"), pady=5,
                  command=self.calibrate).pack(fill="x", pady=(8, 0))

        # --- lọc ồn
        label("Lọc tiếng ồn", (12, 2))
        self.noise_var = tk.IntVar(value=2)
        nf = tk.Frame(body, bg=BG)
        nf.pack(fill="x")
        for i, name in enumerate(NOISE_NAMES):
            tk.Radiobutton(nf, text=name, value=i, variable=self.noise_var, bg=BG,
                           font=("Segoe UI", 9), command=self._push).grid(row=i // 2, column=i % 2,
                                                                       sticky="w", padx=(0, 14))

        tk.Label(body, bg=BG, fg="#5B6B8C", justify="left", wraplength=420, font=("Segoe UI", 8),
                 text="Mẹo: dùng tai nghe có mic (hoặc để mic sát miệng) và đeo tai nghe để không bị vọng tiếng. "
                      "Muốn đưa giọng vào OBS: chọn đầu ra là tai nghe rồi thêm nguồn “Audio Output Capture” "
                      "(Ghi âm thanh đầu ra) chọn đúng thiết bị đó, hoặc chọn đầu ra là cáp ảo (VB-Cable).").pack(
            fill="x", pady=(10, 0))

    def _meter(self, parent, text):
        f = tk.Frame(parent, bg=BG)
        f.pack(fill="x", pady=1)
        tk.Label(f, text=text, bg=BG, fg=DARK, font=("Segoe UI", 8), width=8, anchor="w").pack(side="left")
        c = tk.Canvas(f, height=10, bg="#DCE6FA", highlightthickness=0)
        c.pack(side="left", fill="x", expand=True)
        bar = c.create_rectangle(0, 0, 0, 10, fill=BLUE, width=0)
        return c, bar

    def _slider(self, parent, text, var, lo, hi, fmt):
        f = tk.Frame(parent, bg=BG)
        f.pack(fill="x", pady=(6, 0))
        top = tk.Frame(f, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text=text, bg=BG, fg=DARK, font=("Segoe UI", 9)).pack(side="left")
        val = tk.Label(top, text=fmt.format(var.get()), bg=BG, fg=BLUE, font=("Segoe UI", 9, "bold"))
        val.pack(side="right")

        def changed(_=None):
            val.config(text=fmt.format(var.get()))
            self._push()

        ttk.Scale(f, from_=lo, to=hi, variable=var, command=changed).pack(fill="x")
        var._label_update = changed

    # ------------------------------------------------------------------ thiết bị
    def _refresh_devices(self):
        host = self.host_var.get()
        self.mics = list_devices(host, "in")
        self.outs = list_devices(host, "out")
        self.mic_cb["values"] = [n for n, _ in self.mics]
        self.out_cb["values"] = [n for n, _ in self.outs]
        try:
            din, dout = sd.default.device
        except Exception:
            din = dout = None
        for cb, var, lst, default in ((self.mic_cb, self.mic_var, self.mics, din),
                                      (self.out_cb, self.out_var, self.outs, dout)):
            names = [n for n, _ in lst]
            if var.get() in names:
                continue
            pick = None
            for n, i in lst:
                if default is not None and i == default:
                    pick = n
            var.set(pick or (names[0] if names else ""))

    def _apply_cfg(self):
        c = self.cfg
        if c.get("host") in ("MME", "WASAPI"):
            self.host_var.set(c["host"])
            self._refresh_devices()
        for key, var, cb in (("mic", self.mic_var, self.mic_cb), ("out", self.out_var, self.out_cb)):
            if c.get(key) in list(cb["values"]):
                var.set(c[key])
        for key, var in (("pitch", self.pitch_var), ("formant", self.formant_var),
                         ("bright", self.bright_var), ("volume", self.vol_var), ("noise", self.noise_var)):
            if key in c:
                try:
                    var.set(c[key])
                except Exception:
                    pass
        if c.get("preset") in PRESETS:
            self.preset_var.set(c["preset"])
        for v in (self.pitch_var, self.formant_var, self.bright_var, self.vol_var):
            v._label_update()

    def _apply_preset(self):
        p, f, b, n = PRESETS[self.preset_var.get()]
        self.pitch_var.set(p)
        self.formant_var.set(f)
        self.bright_var.set(b)
        self.noise_var.set(n)
        for v in (self.pitch_var, self.formant_var, self.bright_var):
            v._label_update()
        self._push()

    def _push(self):
        if self.proc is not None:
            self.proc.pitch_st = float(round(self.pitch_var.get()))
            self.proc.formant_st = float(round(self.formant_var.get()))
            self.proc.bright = self.bright_var.get() / 100.0
            self.proc.volume = self.vol_var.get() / 100.0
            self.proc.noise_level = int(self.noise_var.get())

    def _dev_index(self, kind):
        lst, name = (self.mics, self.mic_var.get()) if kind == "in" else (self.outs, self.out_var.get())
        for n, i in lst:
            if n == name:
                return i
        return None

    # ------------------------------------------------------------------ chạy
    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self):
        din, dout = self._dev_index("in"), self._dev_index("out")
        if din is None or dout is None:
            messagebox.showwarning(APP_NAME, "Hãy chọn micro và thiết bị đầu ra.")
            return
        try:
            info_in = sd.query_devices(din)
            info_out = sd.query_devices(dout)
            sr = int(info_in["default_samplerate"])
            out_ch = 2 if info_out["max_output_channels"] >= 2 else 1
            extra_in = extra_out = None
            if self.host_var.get() == "WASAPI" and hasattr(sd, "WasapiSettings"):
                extra_in = sd.WasapiSettings(auto_convert=True)
                extra_out = sd.WasapiSettings(auto_convert=True)
            self.proc = VoiceProcessor(sr)
            self._push()
            proc = self.proc

            def callback(indata, outdata, frames, time_info, status):
                try:
                    y = proc.process(indata[:, 0])
                    n = len(y)
                    outdata[:] = 0
                    if n:
                        for c in range(outdata.shape[1]):
                            outdata[:n, c] = y[:n]
                except Exception:
                    outdata[:] = 0

            self.stream = sd.Stream(
                samplerate=sr, blocksize=512, device=(din, dout), channels=(1, out_ch),
                dtype="float32", latency="low", callback=callback,
                extra_settings=(extra_in, extra_out) if extra_in else None)
            self.stream.start()
        except Exception as e:
            self.stream = None
            self.proc = None
            messagebox.showerror(APP_NAME, "Không mở được thiết bị âm thanh.\n\n%s\n\n"
                                 "Thử đổi “Kiểu âm thanh” sang Ổn định (MME), hoặc chọn thiết bị khác." % e)
            return
        self.running = True
        self.btn.config(text="■  TẮT ĐỔI GIỌNG", bg="#D93636", activebackground="#B02A2A")
        self.status.config(text="Đang chạy – hãy nói vào micro", fg="#1B8F3A")
        self._save()

    def stop(self):
        try:
            if self.stream is not None:
                self.stream.stop()
                self.stream.close()
        except Exception:
            pass
        self.stream = None
        self.proc = None
        self.running = False
        self.btn.config(text="▶  BẬT ĐỔI GIỌNG", bg=BLUE, activebackground="#0F5FD0")
        self.status.config(text="Đang tắt", fg="#5B6B8C")

    # ------------------------------------------------------------------ đo giọng
    def calibrate(self):
        was = self.running
        if was:
            self.stop()
        din = self._dev_index("in")
        if din is None:
            messagebox.showwarning(APP_NAME, "Hãy chọn micro trước.")
            return
        messagebox.showinfo(APP_NAME, "Bấm OK rồi nói tự nhiên trong 5 giây\n(ví dụ: “Xin chào mọi người, hôm nay mình livestream”).")
        self.status.config(text="Đang thu 5 giây... hãy nói", fg=BLUE)
        self.root.update()

        def work():
            try:
                sr = int(sd.query_devices(din)["default_samplerate"])
                rec = sd.rec(int(sr * 5), samplerate=sr, channels=1, device=din, dtype="float32")
                sd.wait()
                f0 = estimate_f0(rec[:, 0], sr)
            except Exception as e:
                f0 = e
            self.root.after(0, lambda: self._calib_done(f0, was))

        threading.Thread(target=work, daemon=True).start()

    def _calib_done(self, f0, was):
        self.status.config(text="Đang tắt", fg="#5B6B8C")
        if f0 is None or isinstance(f0, Exception):
            messagebox.showwarning(APP_NAME, "Chưa nghe rõ giọng. Hãy nói to hơn, sát micro hơn rồi thử lại.")
        else:
            st = 12 * math.log2(TARGET_F0 / f0)
            st = max(-12, min(20, st))
            self.pitch_var.set(round(st))
            self.pitch_var._label_update()
            messagebox.showinfo(APP_NAME, "Giọng bạn khoảng %.0f Hz.\nĐã chỉnh cao độ %+d bán cung để ra giọng khoảng %.0f Hz." %
                                (f0, round(st), TARGET_F0))
        if was:
            self.start()

    # ------------------------------------------------------------------ vòng lặp UI
    def _tick(self):
        for (c, bar), key in ((self.meter_in, "in_rms"), (self.meter_out, "out_rms")):
            v = getattr(self.proc, key, 0.0) if self.proc else 0.0
            db = 20 * math.log10(v + 1e-6)
            frac = max(0.0, min(1.0, (db + 60) / 60))
            w = c.winfo_width()
            c.coords(bar, 0, 0, w * frac, 10)
        self.root.after(60, self._tick)

    def _close(self):
        self.stop()
        self._save()
        self.root.destroy()


def main():
    root = tk.Tk()
    VoicePlayApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
