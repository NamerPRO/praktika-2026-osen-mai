package apps.a_bullet_load_matched_extended_20261223;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Benign thread mechanisms (domain threads): bounded pools, one reused
 * HttpClient, cancelled timers, virtual threads that finish promptly, and a
 * cached pool with idle timeout. Live thread count stays bounded/returns to
 * baseline; stop() shuts executors down.
 */
public final class ExtThreadsBenignMechanisms {

    private ExtThreadsBenignMechanisms() {
    }

    private static void shutdownQuietly(ThreadPoolExecutor pool) {
        if (pool == null) {
            return;
        }
        pool.shutdownNow();
        try {
            pool.awaitTermination(2L, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    /** 6.1 Fixed bounded ThreadPoolExecutor with daemon workers and AbortPolicy. */
    public static final class ThreadPoolNormalBounded implements Mechanism {
        private volatile ThreadPoolExecutor pool;
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong rejected = new AtomicLong();
        private volatile int poolSize = 4;
        private volatile int queueCapacity = 512;
        private volatile int taskKiB = 1;
        private volatile long taskSleepMs = 5L;

        @Override
        public void start(Ctx c) {
            poolSize = Math.max(1, c.paramI("poolSize", 4));
            queueCapacity = Math.max(1, c.paramI("queueCapacity", 512));
            taskKiB = Math.max(1, c.paramI("taskKiB", 1));
            taskSleepMs = Math.max(0L, Math.round(c.param("taskSleepMs", 5.0)));
            pool = new ThreadPoolExecutor(poolSize, poolSize, 60L, TimeUnit.SECONDS,
                    new ArrayBlockingQueue<>(queueCapacity),
                    ExtSupport.daemonFactory("absth-ext-benign-pool"),
                    new ThreadPoolExecutor.AbortPolicy());
        }

        @Override
        public void onRequest(Ctx c) {
            ThreadPoolExecutor p = pool;
            if (p == null) {
                return;
            }
            final int bytes = taskKiB * 1024;
            final long sleepMs = taskSleepMs;
            try {
                p.execute(() -> {
                    byte[] payload = new byte[bytes];
                    ExtSupport.touchFirst(payload);
                    if (sleepMs > 0L) {
                        ExtSupport.sleepQuietly(sleepMs);
                    }
                    Mechanism.hold(payload.length);
                    completed.incrementAndGet();
                });
            } catch (RejectedExecutionException e) {
                rejected.incrementAndGet();
            }
        }

        @Override
        public Map<String, Object> stats() {
            ThreadPoolExecutor p = pool;
            return Map.of("poolSize", poolSize, "activeCount", p == null ? 0 : p.getActiveCount(),
                    "queueDepth", p == null ? 0 : p.getQueue().size(),
                    "completed", completed.get(), "rejected", rejected.get());
        }

        @Override
        public void stop() {
            shutdownQuietly(pool);
        }
    }

    /** 6.2 One reused HttpClient plus bounded daemon executor. */
    public static final class ReusedHttpClientBounded implements Mechanism {
        private volatile ThreadPoolExecutor pool;
        private volatile HttpClient client;
        private final AtomicLong uses = new AtomicLong();
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong rejected = new AtomicLong();
        private volatile int poolSize = 2;
        private volatile int queueCapacity = 256;
        private volatile int taskKiB = 1;
        private volatile long taskSleepMs = 3L;

        @Override
        public void start(Ctx c) {
            poolSize = Math.max(1, c.paramI("poolSize", 2));
            queueCapacity = Math.max(1, c.paramI("queueCapacity", 256));
            taskKiB = Math.max(1, c.paramI("taskKiB", 1));
            taskSleepMs = Math.max(0L, Math.round(c.param("taskSleepMs", 3.0)));
            pool = new ThreadPoolExecutor(poolSize, poolSize, 60L, TimeUnit.SECONDS,
                    new ArrayBlockingQueue<>(queueCapacity),
                    ExtSupport.daemonFactory("absth-ext-http-reuse-pool"),
                    new ThreadPoolExecutor.AbortPolicy());
            client = HttpClient.newBuilder().executor(pool)
                    .connectTimeout(Duration.ofSeconds(1)).build();
        }

        @Override
        public void onRequest(Ctx c) {
            ThreadPoolExecutor p = pool;
            if (p == null) {
                return;
            }
            uses.incrementAndGet();
            final int bytes = taskKiB * 1024;
            final long sleepMs = taskSleepMs;
            try {
                p.execute(() -> {
                    byte[] payload = new byte[bytes];
                    ExtSupport.touchFirst(payload);
                    if (sleepMs > 0L) {
                        ExtSupport.sleepQuietly(sleepMs);
                    }
                    Mechanism.hold(payload.length);
                    completed.incrementAndGet();
                });
            } catch (RejectedExecutionException e) {
                rejected.incrementAndGet();
            }
        }

        @Override
        public Map<String, Object> stats() {
            ThreadPoolExecutor p = pool;
            return Map.of("clientUses", uses.get(), "singleClient", client != null,
                    "poolSize", poolSize, "activeCount", p == null ? 0 : p.getActiveCount(),
                    "completed", completed.get(), "rejected", rejected.get());
        }

        @Override
        public void stop() {
            HttpClient cl = client;
            if (cl instanceof AutoCloseable ac) {
                try {
                    ac.close();
                } catch (Throwable ignored) {
                    // closing a never-used client is best effort
                }
            }
            shutdownQuietly(pool);
        }
    }

    /** 6.3 Scheduled tasks tracked, completed tasks trimmed, all tasks cancelled on stop. */
    public static final class TimerTaskCancelledBounded implements Mechanism {
        private volatile ScheduledThreadPoolExecutor scheduler;
        private final CopyOnWriteArrayList<ScheduledFuture<?>> tasks = new CopyOnWriteArrayList<>();
        private final AtomicLong scheduled = new AtomicLong();
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong cancelled = new AtomicLong();
        private volatile int schedulerThreads = 2;
        private volatile int payloadKiB = 1;
        private volatile long delayMs = 100L;
        private volatile int maxTracked = 256;

        @Override
        public void start(Ctx c) {
            schedulerThreads = Math.max(1, c.paramI("schedulerThreads", 2));
            payloadKiB = Math.max(1, c.paramI("payloadKiB", 1));
            delayMs = Math.max(1L, Math.round(c.param("delayMs", 100.0)));
            maxTracked = Math.max(8, c.paramI("maxTracked", 256));
            ScheduledThreadPoolExecutor s = new ScheduledThreadPoolExecutor(schedulerThreads,
                    ExtSupport.daemonFactory("absth-ext-benign-timer"));
            s.setRemoveOnCancelPolicy(true);
            scheduler = s;
        }

        @Override
        public void onRequest(Ctx c) {
            ScheduledThreadPoolExecutor s = scheduler;
            if (s == null) {
                return;
            }
            final int bytes = payloadKiB * 1024;
            byte[] payload = new byte[bytes];
            ExtSupport.touchFirst(payload);
            ScheduledFuture<?> f = s.schedule(() -> {
                Mechanism.hold(payload.length);
                completed.incrementAndGet();
            }, delayMs, TimeUnit.MILLISECONDS);
            tasks.add(f);
            scheduled.incrementAndGet();
            if (tasks.size() > maxTracked) {
                for (ScheduledFuture<?> x : tasks) {
                    if (x.isDone() || x.isCancelled()) {
                        tasks.remove(x);
                    }
                }
                while (tasks.size() > maxTracked) {
                    ScheduledFuture<?> x = tasks.remove(0);
                    if (x != null && x.cancel(false)) {
                        cancelled.incrementAndGet();
                    }
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("pendingTracked", tasks.size(), "scheduledTotal", scheduled.get(),
                    "completed", completed.get(), "cancelled", cancelled.get(),
                    "schedulerThreads", schedulerThreads);
        }

        @Override
        public void stop() {
            for (ScheduledFuture<?> f : tasks) {
                if (f.cancel(true)) {
                    cancelled.incrementAndGet();
                }
            }
            tasks.clear();
            ScheduledThreadPoolExecutor s = scheduler;
            if (s != null) {
                s.shutdownNow();
            }
        }
    }

    /** 6.4 Short-lived virtual threads that finish promptly; platform threads stay bounded. */
    public static final class VirtualThreadsFinishBounded implements Mechanism {
        private final AtomicLong started = new AtomicLong();
        private final AtomicLong completed = new AtomicLong();
        private volatile int schemaKiB = 1;

        @Override
        public void start(Ctx c) {
            schemaKiB = Math.max(1, c.paramI("schemaKiB", 1));
        }

        @Override
        public void onRequest(Ctx c) {
            final int bytes = schemaKiB * 1024;
            started.incrementAndGet();
            Thread.ofVirtual().start(() -> {
                byte[] schema = new byte[bytes];
                ExtSupport.touchFirst(schema);
                Mechanism.hold(schema[0]);
                completed.incrementAndGet();
            });
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("virtualStarted", started.get(), "virtualCompleted", completed.get(),
                    "schemaKiB", schemaKiB);
        }
    }

    /** 6.5 Cached pool with bounded max size, bounded queue and core idle timeout. */
    public static final class BoundedScheduledCachedPool implements Mechanism {
        private volatile ThreadPoolExecutor pool;
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong rejected = new AtomicLong();
        private volatile int corePoolSize = 2;
        private volatile int maxPoolSize = 6;
        private volatile int queueCapacity = 256;
        private volatile int taskKiB = 1;
        private volatile long taskSleepMs = 8L;

        @Override
        public void start(Ctx c) {
            corePoolSize = Math.max(1, c.paramI("corePoolSize", 2));
            maxPoolSize = Math.max(corePoolSize, c.paramI("maxPoolSize", 6));
            queueCapacity = Math.max(1, c.paramI("queueCapacity", 256));
            taskKiB = Math.max(1, c.paramI("taskKiB", 1));
            taskSleepMs = Math.max(0L, Math.round(c.param("taskSleepMs", 8.0)));
            long keepAliveMs = Math.max(100L,
                    Math.round(c.param("keepAliveSec", 2.0) * 1000.0));
            ThreadPoolExecutor p = new ThreadPoolExecutor(corePoolSize, maxPoolSize,
                    keepAliveMs, TimeUnit.MILLISECONDS, new ArrayBlockingQueue<>(queueCapacity),
                    ExtSupport.daemonFactory("absth-ext-cached-pool"),
                    new ThreadPoolExecutor.AbortPolicy());
            p.allowCoreThreadTimeOut(true);
            pool = p;
        }

        @Override
        public void onRequest(Ctx c) {
            ThreadPoolExecutor p = pool;
            if (p == null) {
                return;
            }
            final int bytes = taskKiB * 1024;
            final long sleepMs = taskSleepMs;
            try {
                p.execute(() -> {
                    byte[] payload = new byte[bytes];
                    ExtSupport.touchFirst(payload);
                    if (sleepMs > 0L) {
                        ExtSupport.sleepQuietly(sleepMs);
                    }
                    Mechanism.hold(payload.length);
                    completed.incrementAndGet();
                });
            } catch (RejectedExecutionException e) {
                rejected.incrementAndGet();
            }
        }

        @Override
        public Map<String, Object> stats() {
            ThreadPoolExecutor p = pool;
            return Map.of("poolSize", p == null ? 0 : p.getPoolSize(),
                    "activeCount", p == null ? 0 : p.getActiveCount(),
                    "largestPoolSize", p == null ? 0 : p.getLargestPoolSize(),
                    "queueDepth", p == null ? 0 : p.getQueue().size(),
                    "completed", completed.get(), "rejected", rejected.get());
        }

        @Override
        public void stop() {
            shutdownQuietly(pool);
        }
    }
}
