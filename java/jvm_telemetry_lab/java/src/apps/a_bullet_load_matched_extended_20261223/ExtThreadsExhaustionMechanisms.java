package apps.a_bullet_load_matched_extended_20261223;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.Phaser;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Non-leak resource-exhaustion / deadlock mechanisms (domain threads,
 * scenario_type=resource_exhaustion, label=0). Participant threads are daemon;
 * HTTP control endpoints stay responsive; stop()/shutdown() terminate the
 * scenario without OOM or uncontrolled thread growth.
 */
public final class ExtThreadsExhaustionMechanisms {

    private ExtThreadsExhaustionMechanisms() {
    }

    /** 7.1 Two-lock monitor deadlock (deadlockedCount >= 2). */
    public static final class MonitorDeadlockTwoLock implements Mechanism {
        private final Object lockA = new Object();
        private final Object lockB = new Object();
        private volatile boolean started;
        private volatile int heldMiB = 4;
        private volatile long sleepMs = 50L;
        private volatile long heldBytes;

        @Override
        public void start(Ctx c) {
            if (started) {
                return;
            }
            started = true;
            heldMiB = Math.max(1, c.paramI("heldMiB", 4));
            sleepMs = Math.max(1L, Math.round(c.param("sleepMs", 50.0)));
            final byte[] held = new byte[heldMiB * 1024 * 1024];
            ExtSupport.touchFirst(held);
            heldBytes = held.length;
            Thread a = new Thread(() -> {
                synchronized (lockA) {
                    ExtSupport.sleepQuietly(sleepMs);
                    synchronized (lockB) {
                        Mechanism.hold(held);
                    }
                }
            }, "absth-ext-deadlock-a");
            Thread b = new Thread(() -> {
                synchronized (lockB) {
                    ExtSupport.sleepQuietly(sleepMs);
                    synchronized (lockA) {
                        Mechanism.hold(held);
                    }
                }
            }, "absth-ext-deadlock-b");
            a.setDaemon(true);
            b.setDaemon(true);
            a.start();
            b.start();
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("deadlockedThreads", 2, "heldBytes", heldBytes);
        }
    }

    /** 7.2 Deterministic ConcurrentHashMap.compute deadlock across two maps. */
    public static final class ConcurrentHashMapComputeDeadlock implements Mechanism {
        private volatile boolean started;
        private volatile long sleepMs = 20L;

        private static void awaitQuietly(CountDownLatch latch) {
            while (true) {
                try {
                    latch.await();
                    return;
                } catch (InterruptedException e) {
                    // Keep waiting: the other participant will count down.
                }
            }
        }

        @Override
        public void start(Ctx c) {
            if (started) {
                return;
            }
            started = true;
            sleepMs = Math.max(1L, Math.round(c.param("sleepMs", 20.0)));
            final ConcurrentHashMap<String, String> mapA = new ConcurrentHashMap<>();
            final ConcurrentHashMap<String, String> mapB = new ConcurrentHashMap<>();
            final CountDownLatch inA = new CountDownLatch(1);
            final CountDownLatch inB = new CountDownLatch(1);
            final long nap = sleepMs;
            Thread t1 = new Thread(() -> mapA.compute("k", (k, v) -> {
                inA.countDown();
                awaitQuietly(inB);
                return mapB.compute("k", (k2, v2) -> {
                    ExtSupport.sleepQuietly(nap);
                    return "t1";
                });
            }), "absth-ext-chm-deadlock-1");
            Thread t2 = new Thread(() -> mapB.compute("k", (k, v) -> {
                inB.countDown();
                awaitQuietly(inA);
                return mapA.compute("k", (k2, v2) -> {
                    ExtSupport.sleepQuietly(nap);
                    return "t2";
                });
            }), "absth-ext-chm-deadlock-2");
            t1.setDaemon(true);
            t2.setDaemon(true);
            t1.start();
            t2.start();
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("stuckThreads", 2);
        }
    }

    /** 7.3 Bounded pool where workers self-submit and wait on queued nested tasks. */
    public static final class ThreadPoolSelfSubmitStarve implements Mechanism {
        private volatile ThreadPoolExecutor pool;
        private final AtomicLong submitted = new AtomicLong();
        private final AtomicLong rejected = new AtomicLong();
        private volatile int poolSize = 3;
        private volatile int queueCapacity = 64;
        private volatile int subtasks = 2;
        private volatile long nestedSleepMs = 20L;
        private volatile boolean primed;

        private static void awaitQuietly(CountDownLatch latch) {
            while (true) {
                try {
                    latch.await();
                    return;
                } catch (InterruptedException e) {
                    // Keep waiting until all pool workers are occupied.
                }
            }
        }

        @Override
        public void start(Ctx c) {
            poolSize = Math.max(1, c.paramI("poolSize", 3));
            queueCapacity = Math.max(1, c.paramI("queueCapacity", 64));
            subtasks = Math.max(1, c.paramI("subtasks", 2));
            nestedSleepMs = Math.max(0L, Math.round(c.param("nestedSleepMs", 20.0)));
            primed = false;
            ThreadPoolExecutor p = new ThreadPoolExecutor(poolSize, poolSize, 60L, TimeUnit.SECONDS,
                    new ArrayBlockingQueue<>(queueCapacity),
                    ExtSupport.daemonFactory("absth-ext-selfsubmit"),
                    (r, ex) -> rejected.incrementAndGet());
            pool = p;
        }

        private void submitOuter(ThreadPoolExecutor p, int inner, long nap, CountDownLatch allStarted) {
            try {
                p.execute(() -> {
                    allStarted.countDown();
                    awaitQuietly(allStarted);
                    List<Future<?>> futures = new ArrayList<>();
                    for (int i = 0; i < inner; i++) {
                        try {
                            futures.add(p.submit(() -> {
                                ExtSupport.sleepQuietly(nap);
                                return "nested";
                            }));
                        } catch (RuntimeException e) {
                            rejected.incrementAndGet();
                        }
                    }
                    for (Future<?> f : futures) {
                        try {
                            f.get();
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            return;
                        } catch (ExecutionException e) {
                            // nested failure does not free the waiting worker
                        }
                    }
                });
            } catch (RejectedExecutionException e) {
                rejected.incrementAndGet();
            }
        }

        @Override
        public void onRequest(Ctx c) {
            final ThreadPoolExecutor p = pool;
            if (p == null) {
                return;
            }
            synchronized (this) {
                submitted.incrementAndGet();
                final int inner = subtasks;
                final long nap = nestedSleepMs;
                if (!primed) {
                    primed = true;
                    CountDownLatch allStarted = new CountDownLatch(poolSize);
                    for (int i = 0; i < poolSize; i++) {
                        submitOuter(p, inner, nap, allStarted);
                    }
                } else {
                    try {
                        p.execute(() -> ExtSupport.sleepQuietly(nap));
                    } catch (RejectedExecutionException e) {
                        rejected.incrementAndGet();
                    }
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            ThreadPoolExecutor p = pool;
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("poolSize", poolSize);
            m.put("activeCount", p == null ? 0 : p.getActiveCount());
            m.put("queueDepth", p == null ? 0 : p.getQueue().size());
            m.put("submitted", submitted.get());
            m.put("rejected", rejected.get());
            return m;
        }

        @Override
        public void stop() {
            ThreadPoolExecutor p = pool;
            if (p != null) {
                p.shutdownNow();
            }
        }
    }

    /** 7.4 Slow handlers keep workers occupied; queue grows while threads stay constant. */
    public static final class ThreadStarvationSlowHandlers implements Mechanism {
        private volatile int longOps = 2;
        private volatile long slowMs = 1200L;
        private volatile long sliceMs = 100L;
        private final AtomicLong requests = new AtomicLong();
        private final AtomicLong sleptMs = new AtomicLong();

        @Override
        public void start(Ctx c) {
            longOps = Math.max(1, c.paramI("longOps", 2));
            slowMs = Math.max(1L, Math.round(c.param("slowMs", 1200.0)));
            sliceMs = Math.max(10L, Math.round(c.param("sliceMs", 100.0)));
        }

        @Override
        public void onRequest(Ctx c) {
            requests.incrementAndGet();
            for (int i = 0; i < longOps; i++) {
                long remaining = slowMs;
                while (remaining > 0L) {
                    if (!c.running()) {
                        return;
                    }
                    long step = Math.min(remaining, sliceMs);
                    try {
                        Thread.sleep(step);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        return;
                    }
                    remaining -= step;
                    sleptMs.addAndGet(step);
                }
            }
            Mechanism.hold(sleptMs.get());
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("longOpsPerRequest", longOps, "slowMs", slowMs,
                    "requests", requests.get(), "sleptMs", sleptMs.get());
        }
    }

    /** 7.5 Cyclic deadlock on two Phasers (parked WAITING threads, no monitor cycle). */
    public static final class PhaserCyclicBarrierDeadlock implements Mechanism {
        private volatile boolean started;
        private volatile int parties = 2;

        @Override
        public void start(Ctx c) {
            if (started) {
                return;
            }
            started = true;
            parties = Math.max(2, c.paramI("parties", 2));
            final Phaser p1 = new Phaser(parties);
            final Phaser p2 = new Phaser(parties);
            Thread t1 = new Thread(() -> {
                p1.arriveAndAwaitAdvance();
                p2.arriveAndAwaitAdvance();
                Mechanism.hold(p1);
            }, "absth-ext-phaser-1");
            Thread t2 = new Thread(() -> {
                p2.arriveAndAwaitAdvance();
                p1.arriveAndAwaitAdvance();
                Mechanism.hold(p2);
            }, "absth-ext-phaser-2");
            t1.setDaemon(true);
            t2.setDaemon(true);
            t1.start();
            t2.start();
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("stuckThreads", 2, "parties", parties);
        }
    }
}
