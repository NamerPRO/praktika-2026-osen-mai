package apps.a_bullet_straight_to_the_heart_controlling_stake;

import java.util.Map;
import java.util.concurrent.locks.LockSupport;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Common per-request load mechanism for the ABSTH controlling-stake corpus.
 *
 * Every request allocates a short-lived byte[] of churnKiB (kept alive only
 * through Mechanism.hold) and optionally holds the mechanism monitor for
 * serviceMs to emulate request service time. No data is retained across
 * requests by this mechanism.
 */
public final class AbsthBaseChurn implements Mechanism {

    private int churnKiB = 24;
    private double serviceMs = 0.0;
    private long requests = 0;
    private long churnedBytes = 0;
    private long lastChecksum = 0;

    @Override
    public void start(Ctx c) {
        churnKiB = Math.max(0, c.paramI("churnKiB", churnKiB));
        serviceMs = Math.max(0.0, c.param("serviceMs", serviceMs));
    }

    @Override
    public void onRequest(Ctx c) {
        int kib = churnKiB;
        if (kib > 0) {
            byte[] b = new byte[kib * 1024];
            b[0] = (byte) 1;
            b[b.length - 1] = (byte) (requests & 0x7f);
            if (b.length > 8192) {
                b[b.length >>> 1] = (byte) 2;
            }
            lastChecksum += b[0] + b[b.length - 1];
            Mechanism.hold(b);
            churnedBytes += b.length;
        }
        requests++;
        double ms = serviceMs;
        if (ms > 0.05) {
            long deadline = System.nanoTime() + (long) (ms * 1_000_000.0);
            long remaining;
            while ((remaining = deadline - System.nanoTime()) > 0L) {
                LockSupport.parkNanos(remaining);
                if (Thread.currentThread().isInterrupted()) {
                    break;
                }
            }
        }
    }

    @Override
    public Map<String, Object> stats() {
        return Map.of(
                "requests", requests,
                "churnKiB", churnKiB,
                "serviceMs", serviceMs,
                "churnedMiB", churnedBytes / (1024.0 * 1024.0),
                "checksum", lastChecksum);
    }
}
