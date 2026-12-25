package apps.a_bullet_reverse_f6_stress_20261222;

import lab.appkit.Mechanism;

/**
 * Heap allocation helpers for the reverse-F6 stress corpus.
 *
 * <p>All buffers are touched on every 4 KiB page and released/held via
 * {@link Mechanism#hold(Object)} so C2 cannot scalar-replace the transient
 * allocation and the measured thread allocation rate reflects it.</p>
 */
final class Churn {

    private Churn() {
    }

    /** Short-lived allocation of exactly {@code bytes} bytes, touched and released. */
    static void transientChurn(int bytes) {
        if (bytes <= 0) {
            return;
        }
        byte[] b = new byte[bytes];
        touch(b);
        Mechanism.hold(b);
    }

    /** Allocate a byte[] of the requested size and touch every 4 KiB page. */
    static byte[] allocTouched(int bytes) {
        int n = Math.max(1, bytes);
        byte[] b = new byte[n];
        touch(b);
        return b;
    }

    static void touch(byte[] b) {
        int n = b.length;
        if (n == 0) {
            return;
        }
        int tag = (n & 0x7f) + 1;
        b[0] = (byte) tag;
        b[n - 1] = (byte) (tag ^ 0x5a);
        for (int i = 4096; i < n; i += 4096) {
            b[i] = (byte) (tag + (i & 0x3f));
        }
    }
}
