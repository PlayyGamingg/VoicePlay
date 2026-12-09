"""Voice Play - bộ xử lý giọng nói thời gian thực (chỉ dùng numpy + scipy).

Chuỗi xử lý:  Mic -> Lọc ồn -> Đổi cao độ -> Đổi formant -> EQ -> Âm lượng -> Loa/Tai nghe/Cáp ảo
"""
import math
import numpy as np
from scipy.signal import butter, sosfilt


# ----------------------------------------------------------------------------
# Khung STFT chạy liên tục (streaming), overlap 75 %
# ----------------------------------------------------------------------------
class _StreamSTFT:
    def __init__(self, nfft=1024, hop=256):
        self.n = nfft
        self.h = hop
        self.nb = nfft // 2 + 1
        self.win = np.sqrt(np.hanning(nfft + 1)[:-1])
        self.inbuf = np.zeros(nfft)
        self.outbuf = np.zeros(nfft)
        self.carry = np.zeros(0)

    def run(self, x, frame_fn):
        x = np.concatenate((self.carry, x))
        nfr = len(x) // self.h
        out = np.zeros(nfr * self.h)
        for i in range(nfr):
            seg = x[i * self.h:(i + 1) * self.h]
            self.inbuf = np.concatenate((self.inbuf[self.h:], seg))
            X = np.fft.rfft(self.inbuf * self.win)
            Y = frame_fn(X)
            y = np.fft.irfft(Y, self.n) * self.win * 0.5   # sqrt-hann x2, 4x overlap
            self.outbuf += y
            out[i * self.h:(i + 1) * self.h] = self.outbuf[:self.h]
            self.outbuf = np.concatenate((self.outbuf[self.h:], np.zeros(self.h)))
        self.carry = x[nfr * self.h:]
        return out


# ----------------------------------------------------------------------------
# 1) Lọc tiếng ồn (trừ phổ + cổng giọng nói tương đối)
# ----------------------------------------------------------------------------
class Denoiser:
    # mức: (hệ số trừ ồn, sàn gain, ngưỡng cổng dB dưới đỉnh giọng, độ sâu cổng)
    LEVELS = {
        0: None,
        1: (1.3, 0.25, None, 1.0),
        2: (1.9, 0.10, 20.0, 0.12),
        3: (2.6, 0.04, 14.0, 0.03),
    }

    def __init__(self, sr):
        self.sr = sr
        self.st = _StreamSTFT(1024, 256)
        nb = self.st.nb
        self.freqs = np.arange(nb) * sr / 1024.0
        self.band = (self.freqs > 150) & (self.freqs < 4000)
        self.P_s = None
        self.noise = None
        self.g_prev = np.ones(nb)
        self.gate = 1.0
        self.peak_db = -60.0
        self.level = 2
        self.hop_s = 256.0 / sr
        self.rise = 10 ** ((2.0 * self.hop_s) / 10.0)        # nền ồn được phép tăng 2 dB/giây
        self.hpf = (self.freqs < 70)

    def set_level(self, lv):
        self.level = int(lv)

    def _frame(self, X):
        lv = self.LEVELS.get(self.level)
        P = (X.real ** 2 + X.imag ** 2) + 1e-12
        if self.P_s is None:
            self.P_s = P.copy()
            self.noise = P.copy()
        self.P_s = 0.7 * self.P_s + 0.3 * P
        self.noise = np.minimum(self.P_s, self.noise * self.rise)
        if lv is None:
            return X
        alpha, gmin, gate_db, gate_depth = lv
        Nb = self.noise * 1.8                                  # bù độ lệch của ước lượng nhỏ nhất
        g = 1.0 - alpha * np.sqrt(Nb / P)
        g = np.clip(g, gmin, 1.0)
        # làm mượt theo tần số và thời gian (tránh tiếng "lấp lánh")
        g = np.convolve(g, [0.25, 0.5, 0.25], mode='same')
        g = np.maximum(g, self.g_prev * 0.80)
        g = np.where(g > self.g_prev, 0.5 * self.g_prev + 0.5 * g, g)
        self.g_prev = g
        Y = X * g
        Y[self.hpf] = 0.0

        # cổng: đóng khi tín hiệu nhỏ hơn nhiều so với giọng của chính mình (tiếng người xung quanh)
        e_db = 10 * math.log10(float(np.sum(P[self.band])) + 1e-12)
        n_db = 10 * math.log10(float(np.sum(self.noise[self.band])) + 1e-12)
        self.peak_db = max(e_db, self.peak_db - 1.0 * self.hop_s)
        self.peak_db = max(self.peak_db, n_db + 22.0)
        thr = n_db + 6.0
        if gate_db is not None:
            thr = max(thr, self.peak_db - gate_db)
        target = 1.0 if e_db > thr else gate_depth
        coef = 0.55 if target > self.gate else 0.04            # mở nhanh, đóng chậm
        self.gate += coef * (target - self.gate)
        return Y * self.gate

    def process(self, x):
        return self.st.run(x, self._frame)


# ----------------------------------------------------------------------------
# 2) Đổi cao độ (hai đầu đọc trễ + crossfade) - độ trễ thấp
# ----------------------------------------------------------------------------
class PitchShifter:
    def __init__(self, sr, grain_ms=32.0):
        self.W = int(sr * grain_ms / 1000.0)
        self.H = self.W + 8
        self.hist = np.zeros(self.H)
        self.phase = 0.0

    def process(self, x, ratio):
        n = len(x)
        if n == 0:
            return x
        if abs(ratio - 1.0) < 1e-4:
            self.hist = np.concatenate((self.hist, x))[-self.H:]
            return x
        ext = np.concatenate((self.hist, x))
        inc = -(ratio - 1.0) / self.W
        ph = (self.phase + inc * np.arange(1, n + 1)) % 1.0
        self.phase = float(ph[-1])
        idx = np.arange(n) + self.H
        out = np.zeros(n)
        for off in (0.0, 0.5):
            p = (ph + off) % 1.0
            pos = idx - (p * self.W + 2.0)
            i0 = np.floor(pos).astype(np.int64)
            fr = pos - i0
            s = ext[i0] * (1.0 - fr) + ext[i0 + 1] * fr
            out += s * np.sin(np.pi * p) ** 2
        self.hist = ext[-self.H:]
        return out


# ----------------------------------------------------------------------------
# 3) Đổi formant độc lập (dịch đường bao phổ - cepstrum)
# ----------------------------------------------------------------------------
class FormantShifter:
    def __init__(self, sr):
        self.st = _StreamSTFT(1024, 256)
        self.k = np.arange(self.st.nb, dtype=np.float64)
        self.lifter = max(20, int(sr / 700.0))
        self.warp = 1.0

    def _frame(self, X):
        w = self.warp
        mag = np.abs(X) + 1e-9
        c = np.fft.irfft(np.log(mag), 1024)
        c[self.lifter:1024 - self.lifter + 1] = 0.0
        c[0] *= 0.5
        env = np.exp(np.fft.rfft(c).real)
        exc = X / env
        env2 = np.interp(self.k / w, self.k, env)
        return exc * env2

    def process(self, x, warp):
        self.warp = float(warp)
        if abs(warp - 1.0) < 0.01:
            # vẫn chạy qua STFT để giữ độ trễ cố định cho các tham số khác
            return self.st.run(x, lambda X: X)
        return self.st.run(x, self._frame)


# ----------------------------------------------------------------------------
# Bộ xử lý tổng
# ----------------------------------------------------------------------------
class VoiceProcessor:
    def __init__(self, sr):
        self.sr = sr
        self.denoise = Denoiser(sr)
        self.pitch = PitchShifter(sr)
        self.formant = FormantShifter(sr)
        self.hp = butter(2, 90.0 / (sr / 2), btype='high', output='sos')
        self.hp_z = np.zeros((self.hp.shape[0], 2))
        self.br = butter(2, 2800.0 / (sr / 2), btype='high', output='sos')
        self.br_z = np.zeros((self.br.shape[0], 2))
        self.pitch_st = 8.0        # bán cung (semitone)
        self.formant_st = 3.0
        self.bright = 0.3          # 0..1
        self.volume = 1.0
        self.noise_level = 2
        self.in_rms = 0.0
        self.out_rms = 0.0
        self.bypass = False

    def process(self, x):
        x = np.asarray(x, dtype=np.float64)
        self.in_rms = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
        if self.bypass:
            self.out_rms = self.in_rms
            return x.astype(np.float32)
        self.denoise.set_level(self.noise_level)
        y = self.denoise.process(x)
        if len(y) == 0:
            return np.zeros(len(x), dtype=np.float32)
        R = 2.0 ** (self.pitch_st / 12.0)
        F = 2.0 ** (self.formant_st / 12.0)
        y = self.pitch.process(y, R)
        y = self.formant.process(y, F / R)
        y, self.hp_z = sosfilt(self.hp, y, zi=self.hp_z)
        if self.bright > 0.01:
            hi, self.br_z = sosfilt(self.br, y, zi=self.br_z)
            y = y + hi * (self.bright * 1.2)
        y = np.tanh(y * self.volume * 1.2) * 0.95           # giới hạn mềm, chống vỡ tiếng
        self.out_rms = float(np.sqrt(np.mean(y ** 2))) if len(y) else 0.0
        return y.astype(np.float32)


def estimate_f0(x, sr):
    """Ước lượng cao độ trung vị (Hz) của giọng nói trong đoạn thu x."""
    step = max(1, int(sr // 16000))
    x = np.asarray(x, dtype=np.float64)[::step]
    sr2 = sr / step
    N = int(sr2 * 0.04)
    hop = N // 2
    lo, hi = int(sr2 / 400), int(sr2 / 70)
    vals = []
    rms_all = np.sqrt(np.mean(x ** 2)) + 1e-9
    for i in range(0, len(x) - N, hop):
        s = x[i:i + N]
        s = s - s.mean()
        if np.sqrt(np.mean(s ** 2)) < max(0.01, rms_all * 0.6):
            continue
        ac = np.correlate(s, s, 'full')[N - 1:]
        if ac[0] <= 0:
            continue
        k = int(np.argmax(ac[lo:hi])) + lo
        if ac[k] / ac[0] > 0.55:
            vals.append(sr2 / k)
    if len(vals) < 10:
        return None
    return float(np.median(vals))
