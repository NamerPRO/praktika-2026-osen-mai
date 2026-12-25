package lab.appkit;

import java.util.Random;

/**
 * Профиль роста/изменения интенсивности во времени. Задаёт разнообразие
 * поведения сценариев (§6.3 задания): медленный, быстрый, ступенчатый,
 * периодический, с задержкой и т. п.
 *
 * <p>{@link #at(double, Random, long)} возвращает множитель интенсивности ≥ 0.
 * Профиль детерминирован при данном seed.</p>
 */
public final class GrowthProfile {

    public final String kind;
    public final double a;
    public final double b;
    public final double periodSec;

    private GrowthProfile(String kind, double a, double b, double periodSec) {
        this.kind = kind;
        this.a = a;
        this.b = b;
        this.periodSec = periodSec;
    }

    /** Постоянная интенсивность. */
    public static GrowthProfile constant() {
        return new GrowthProfile("constant", 0, 0, 0);
    }

    /** Линейный рост множителя: 1 + a*t (a — прирост в секунду). */
    public static GrowthProfile linear(double a) {
        return new GrowthProfile("linear", a, 0, 0);
    }

    /** Ступенчатый рост: 1 + a*floor(t/period). */
    public static GrowthProfile step(double a, double periodSec) {
        return new GrowthProfile("step", a, 0, periodSec);
    }

    /** Периодический: 1 + a*sin(2π t/period). */
    public static GrowthProfile periodic(double a, double periodSec) {
        return new GrowthProfile("periodic", a, 0, periodSec);
    }

    /** Задержка проявления: low до t0, далее high (t0 = a, high = b). */
    public static GrowthProfile delayed(double t0Sec, double highFactor) {
        return new GrowthProfile("delayed", t0Sec, highFactor, 0);
    }

    /** Экспоненциальный разгон: exp(a*t), ограничен b. */
    public static GrowthProfile accelerated(double a, double cap) {
        return new GrowthProfile("accelerated", a, cap, 0);
    }

    /** Пачки: обычно 1, периодически b (длительность пачки a секунд, период period). */
    public static GrowthProfile bursty(double burstSec, double burstFactor, double periodSec) {
        return new GrowthProfile("bursty", burstSec, burstFactor, periodSec);
    }

    /** Разгон до b за a секунд, затем плато. */
    public static GrowthProfile rampThenPlateau(double rampSec, double peak, double periodSec) {
        return new GrowthProfile("ramp_plateau", rampSec, peak, periodSec);
    }

    /** Затухание: 1/(1+a*t). */
    public static GrowthProfile decay(double a) {
        return new GrowthProfile("decay", a, 0, 0);
    }

    /** Разгон без плато: 1 + a*t, но с периодическим сбросом к 1 (пилообразный). */
    public static GrowthProfile sawtooth(double a, double periodSec) {
        return new GrowthProfile("sawtooth", a, 0, periodSec);
    }

    public double at(double tSec, Random rng, long seed) {
        switch (kind) {
            case "constant":
                return 1.0;
            case "linear":
                return Math.max(0, 1.0 + a * tSec);
            case "step":
                return Math.max(0, 1.0 + a * Math.floor(tSec / Math.max(1e-9, periodSec)));
            case "periodic":
                return Math.max(0, 1.0 + a * Math.sin(2 * Math.PI * tSec / Math.max(1e-9, periodSec)));
            case "delayed":
                return tSec < a ? 1.0 : b;
            case "accelerated":
                return Math.min(b, Math.exp(a * tSec));
            case "bursty": {
                double phase = tSec % Math.max(1e-9, periodSec);
                return phase < a ? b : 1.0;
            }
            case "ramp_plateau":
                if (tSec < a) {
                    return 1.0 + (b - 1.0) * (tSec / Math.max(1e-9, a));
                }
                return b;
            case "decay":
                return 1.0 / (1.0 + a * tSec);
            case "sawtooth": {
                double phase = tSec % Math.max(1e-9, periodSec);
                return Math.max(0.05, 1.0 + a * phase - a * periodSec / 2.0);
            }
            default:
                return 1.0;
        }
    }
}
