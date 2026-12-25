package apps.a_bullet_load_matched_extended_20261223;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicLong;

/** Shared helpers for extended corpus mechanisms (daemon threads, safe loops). */
final class ExtSupport {

    private ExtSupport() {
    }

    private static final AtomicLong SEQ = new AtomicLong();
    static final CountDownLatch NEVER = new CountDownLatch(1);

    static long nextId() {
        return SEQ.incrementAndGet();
    }

    static ThreadFactory daemonFactory(String prefix) {
        return r -> {
            Thread t = new Thread(r, prefix + "-" + nextId());
            t.setDaemon(true);
            return t;
        };
    }

    static Thread daemon(String name, Runnable r) {
        Thread t = new Thread(r, name + "-" + nextId());
        t.setDaemon(true);
        return t;
    }

    /** Wait on a latch that is never released; ignore interrupts to stay blocked. */
    static void awaitNever() {
        while (true) {
            try {
                NEVER.await();
                return;
            } catch (InterruptedException e) {
                // Keep the worker blocked; interrupt only signals shutdown attempts.
            }
        }
    }

    /** Sleep forever in a daemon thread; ignore interrupts to keep it alive. */
    static void sleepForever(long chunkMs) {
        long ms = Math.max(1L, chunkMs);
        while (true) {
            try {
                Thread.sleep(ms);
            } catch (InterruptedException e) {
                // Keep the leaked thread alive.
            }
        }
    }

    static void sleepQuietly(long ms) {
        if (ms <= 0L) {
            return;
        }
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    static void touchFirst(byte[] b) {
        if (b != null && b.length > 0) {
            b[0] = (byte) (b[0] + 1);
        }
    }

    static void touchEdges(byte[] b) {
        if (b != null && b.length > 0) {
            b[0] = (byte) (b[0] + 1);
            b[b.length - 1] = (byte) (b[b.length - 1] + 1);
        }
    }
}
