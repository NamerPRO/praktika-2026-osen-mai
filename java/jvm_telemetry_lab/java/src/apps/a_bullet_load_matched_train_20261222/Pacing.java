package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.Ctx;

/**
 * Time- and schedule-based pacing helper for load-matched corpus mechanisms.
 * The active clock (startNs) is armed only on the first active call
 * (onRequest/step while scenario is RUNNING), never in start().
 */
final class Pacing {

    private final long windowMs;
    private final String schedule;
    private final long delayMs;
    private final double burstSec;
    private final double periodSec;
    private final int tranches;
    private final long targetBytes;
    private final int chunkMin;
    private final int chunkMax;
    private long startNs = -1L;
    private long allocatedBytes;

    Pacing(Ctx c, long targetBytes, int chunkMin, int chunkMax) {
        this.windowMs = secondsToMs(c.param("windowSec", 1800.0));
        this.schedule = c.paramS("growthSchedule", "linear");
        this.delayMs = secondsToMs(c.param("delaySec", 0.0));
        this.burstSec = c.param("burstSec", 60.0);
        this.periodSec = c.param("periodSec", 300.0);
        this.tranches = Math.max(1, c.paramI("tranches", 6));
        this.targetBytes = Math.max(0L, targetBytes);
        this.chunkMin = Math.max(1, chunkMin);
        this.chunkMax = Math.max(this.chunkMin, chunkMax);
    }

    private static long secondsToMs(double sec) {
        return Math.max(1L, (long) Math.round(sec * 1000.0));
    }

    /** Arms the active clock on first call and returns elapsed active ms. */
    long activateMs() {
        if (startNs < 0L) {
            startNs = System.nanoTime();
        }
        return elapsedMs();
    }

    long elapsedMs() {
        if (startNs < 0L) {
            return 0L;
        }
        return Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
    }

    double fraction(long elapsedMs) {
        double t = Math.max(0.0, Math.min((double) windowMs, (double) elapsedMs));
        switch (schedule) {
            case "linear":
                return t / (double) windowMs;
            case "delayed": {
                double d = Math.min((double) delayMs, (double) windowMs);
                if (t <= d) {
                    return 0.0;
                }
                double denom = Math.max(1.0, (double) windowMs - d);
                return (t - d) / denom;
            }
            case "bursty":
                return activeOver(t) / Math.max(1e-9, activeOver((double) windowMs));
            case "stepwise": {
                double settle = Math.min(60000.0, (double) windowMs * 0.1);
                double span = Math.max(1.0, (double) windowMs - settle);
                double k = Math.floor(t / (span / (double) tranches) + 1e-9);
                return clamp01(k / (double) tranches);
            }
            case "sawtooth_cumulative":
                return sawCum(t) / Math.max(1e-9, sawCum((double) windowMs));
            case "front_loaded": {
                double T = (double) windowMs;
                return clamp01((2.0 * t - 0.8 * t * t / T) / (1.2 * T));
            }
            case "two_phase": {
                double split = (double) windowMs / 3.0;
                if (t < split) {
                    return 0.5 * t / split;
                }
                return 0.5 + 0.5 * (t - split) / Math.max(1.0, (double) windowMs - split);
            }
            default:
                return t / (double) windowMs;
        }
    }

    private double activeOver(double t) {
        double p = Math.max(1.0, periodSec);
        double b = Math.min(Math.max(1.0, burstSec), p);
        double full = Math.floor(t / p);
        double phase = t - full * p;
        return full * b + Math.min(phase, b);
    }

    private double sawCum(double t) {
        double p = Math.max(1.0, periodSec);
        double full = Math.floor(t / p);
        double x = t - full * p;
        return full * p + 0.4 * x + 0.6 * x * x / p;
    }

    private static double clamp01(double v) {
        return v < 0.0 ? 0.0 : (v > 1.0 ? 1.0 : v);
    }

    long desiredBytes(long elapsedMs) {
        return (long) Math.floor((double) targetBytes * fraction(elapsedMs));
    }

    /**
     * Returns the next chunk size (bytes) to allocate according to the
     * cumulative schedule, or 0 if no chunk is due yet. Never exceeds chunkMax.
     */
    int nextChunk(long elapsedMs) {
        if (targetBytes <= 0L) {
            return 0;
        }
        long desired = desiredBytes(elapsedMs);
        long delta = desired - allocatedBytes;
        if (delta <= 0L) {
            return 0;
        }
        if (delta < (long) chunkMin && elapsedMs < windowMs) {
            return 0;
        }
        long take = Math.min(delta, (long) chunkMax);
        allocatedBytes += take;
        return (int) take;
    }

    long allocated() {
        return allocatedBytes;
    }

    long targetBytes() {
        return targetBytes;
    }

    long windowMs() {
        return windowMs;
    }

    /** Deterministic 64-bit mix for key/eviction choices. */
    static long mix64(long z) {
        z = (z ^ (z >>> 33)) * 0xff51afd7ed558ccdL;
        z = (z ^ (z >>> 33)) * 0xc4ceb9fe1a85ec53L;
        return z ^ (z >>> 33);
    }

    /** Deterministic index in [0, bound) for a monotonically increasing sequence. */
    static int index(long seq, int bound) {
        int b = Math.max(1, bound);
        long x = mix64(seq * 0x9E3779B97F4A7C15L + 0x1234567L);
        return (int) Math.floorMod(x, (long) b);
    }
}
