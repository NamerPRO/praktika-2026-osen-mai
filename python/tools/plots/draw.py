import numpy as np
import matplotlib.pyplot as plt
from scipy.signal import find_peaks

# ---------- данные (реконструкция по графику) ----------
BENIGN_006 = {
    "sample_id": "BENIGN_006",
    "family": "benign_bounded_cache",
    "t": np.array([2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30], dtype=float),
    "h": np.array([133.40, 133.52, 133.88, 133.87, 134.08, 133.98, 133.80,
                   134.20, 133.90, 133.92, 134.20, 134.12, 134.07, 134.18, 134.27], dtype=float),
}


# ---------- 1. Детекция экстремумов ----------
def detect_extrema(h, prominence=0.10, distance=2):
    """
    prominence — минимальная амплитуда пика/впадины в MiB.
    distance — минимальное число точек между экстремумами.
    Для bounded_cache разумно prominence ~ 0.08–0.15 MiB.
    """
    peaks, _ = find_peaks(h, prominence=prominence, distance=distance)
    troughs, _ = find_peaks(-h, prominence=prominence, distance=distance)
    return peaks, troughs


# ---------- 2. Разбиение на циклы (впадина → пик → следующая впадина) ----------
def build_cycles(t, h, peaks, troughs):
    """
    Цикл = интервал от впадины до следующей впадины.
    Если впадин меньше 2 — fallback: один сегмент.
    """
    ext = sorted(set(peaks.tolist() + troughs.tolist()))
    if len(troughs) >= 2:
        bounds = troughs.tolist()
        if bounds[0] != 0:
            bounds = [0] + bounds
        if bounds[-1] != len(t) - 1:
            bounds = bounds + [len(t) - 1]
    else:
        bounds = [0, len(t) - 1]

    cycles = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b - a < 2:
            continue
        tt, hh = t[a:b + 1], h[a:b + 1]
        # внутри цикла: пик
        pk = int(np.argmax(hh))
        tr = int(np.argmin(hh))
        # наклон роста: от впадины до пика
        b_up = (hh[pk] - hh[tr]) / (tt[pk] - tt[tr]) if tt[pk] != tt[tr] else 0.0
        # наклон спада: от пика до конца цикла
        if pk < len(tt) - 1:
            b_down = (hh[-1] - hh[pk]) / (tt[-1] - tt[pk]) if tt[-1] != tt[pk] else 0.0
        else:
            b_down = 0.0
        cycles.append({
            "t_start": tt[0], "t_end": tt[-1],
            "b_up": b_up, "b_down": b_down,
            "amplitude": hh.max() - hh.min(),
            "d": (tt[-1] - tt[0]) / (t[-1] - t[0]),
        })
    return cycles


# ---------- 3. Визуализация ----------
def plot_cycles(sample, cycles, peaks, troughs):
    t, h = sample["t"], sample["h"]
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(t, h, "o-", color="gray", lw=1, ms=5, label="Full GC After GC")

    # экстремумы
    ax.plot(t[peaks], h[peaks], "v", color="red", ms=8, label="peaks")
    ax.plot(t[troughs], h[troughs], "^", color="blue", ms=8, label="troughs")

    # границы циклов
    for c in cycles:
        ax.axvline(c["t_start"], color="green", ls=":", lw=1)
        ax.axvline(c["t_end"], color="green", ls=":", lw=1)

    # подписи
    for k, c in enumerate(cycles):
        mid = 0.5 * (c["t_start"] + c["t_end"])
        ax.annotate(
            f"cycle {k+1}\nb_up={c['b_up']:.2f}\nb_down={c['b_down']:.2f}\namp={c['amplitude']:.2f}",
            xy=(mid, h.min() + 0.1 * (h.max() - h.min())),
            ha="center", fontsize=8,
            bbox=dict(boxstyle="round", fc="white", alpha=0.8),
        )

    ax.set_title(
        f"{sample['sample_id']} | {sample['family']} | n={len(t)} | cycles={len(cycles)}"
    )
    ax.set_xlabel("time since recording start, min")
    ax.set_ylabel("Java heap after Full GC, MiB")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig("benign_006_cycles.png", dpi=150)
    plt.show()


# ---------- 4. Запуск ----------
if __name__ == "__main__":
    t, h = BENIGN_006["t"], BENIGN_006["h"]
    peaks, troughs = detect_extrema(h, prominence=0.10, distance=2)
    cycles = build_cycles(t, h, peaks, troughs)
    print(f"peaks={peaks.tolist()}, troughs={troughs.tolist()}")
    print(f"cycles={len(cycles)}")
    for k, c in enumerate(cycles):
        print(f"  cycle {k+1}: t=[{c['t_start']:.0f},{c['t_end']:.0f}] "
              f"b_up={c['b_up']:.2f} b_down={c['b_down']:.2f} "
              f"amp={c['amplitude']:.2f} d={c['d']:.2f}")
    plot_cycles(BENIGN_006, cycles, peaks, troughs)