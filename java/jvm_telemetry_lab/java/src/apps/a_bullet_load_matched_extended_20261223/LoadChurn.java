package apps.a_bullet_load_matched_extended_20261223;

import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Uniform transient load generator for the extended load-matched corpus.
 * Allocates a short-lived byte[] per request, touches it, and lets it die;
 * only the most recent array is held briefly in Mechanism.hold.
 */
public final class LoadChurn implements Mechanism {

    private long seq;
    private volatile long sink;
    private volatile long totalBytes;
    private volatile long requests;

    @Override
    public void onRequest(Ctx c) {
        int bytes = c.paramI("churnBytes", 24576);
        if (bytes <= 0) {
            return;
        }
        byte[] buf = new byte[bytes];
        long s = ++seq;
        buf[0] = (byte) s;
        if (bytes > 1) {
            buf[bytes - 1] = (byte) (s >>> 8);
        }
        long h = System.identityHashCode(buf) ^ (buf[0] & 0xffL) ^ s;
        if (bytes > 1) {
            h ^= (buf[bytes - 1] & 0xffL) << 8;
        }
        sink = h;
        totalBytes += bytes;
        requests++;
        Mechanism.hold(buf);
    }

    @Override
    public Map<String, Object> stats() {
        return Map.of("requests", requests, "churnBytesTotal", totalBytes, "sink", sink);
    }
}
