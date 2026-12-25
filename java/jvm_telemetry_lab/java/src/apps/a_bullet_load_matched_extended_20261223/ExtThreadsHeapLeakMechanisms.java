package apps.a_bullet_load_matched_extended_20261223;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Combined heap + thread leak mechanisms (domain heap;threads): queued task
 * payloads, ThreadLocal accumulation on leaking pools, listener/event queues
 * with leaking workers, self-submitting stuck pools and growing pools with
 * task payloads. Heap payloads are paced; threads are created every Nth
 * request and never terminate.
 */
public final class ExtThreadsHeapLeakMechanisms {

    private ExtThreadsHeapLeakMechanisms() {
    }

    private static final class QueuedPayloadJob implements Runnable {
        final byte[] payload;

        QueuedPayloadJob(byte[] payload) {
            this.payload = payload;
        }

        @Override
        public void run() {
            Mechanism.hold(payload);
        }
    }

    private static int chunkMin(Ctx c, int dflt) {
        return Math.max(1, c.paramI("chunkMinBytes", dflt));
    }

    private static int chunkMax(Ctx c, int dflt) {
        return Math.max(chunkMin(c, dflt), c.paramI("chunkMaxBytes", dflt));
    }

    private static byte[] newPayload(int n, Ctx c) {
        byte[] payload = new byte[n];
        ExtSupport.touchEdges(payload);
        return payload;
    }

    /** 3.1 Executor pools created per event plus queued tasks with payload. */
    public static final class ExecutorQueueGrowthLeak implements Mechanism {
        private final List<ExecutorService> executors = new ArrayList<>();
        private final List<QueuedPayloadJob> queuedTasks = new ArrayList<>();
        private ExtPacing pacing;
        private long reqCounter;
        private long everyN = 420L;
        private int poolThreads = 2;
        private long retainedBytes;
        private long chunks;
        private long threadsCreated;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 420));
            poolThreads = Math.max(1, c.paramI("poolThreadsPerEvent", 2));
            long target = (long) (c.param("targetPayloadMiB", 36.0) * ExtNative.MIB);
            pacing = new ExtPacing(c, target, chunkMin(c, 65536), chunkMax(c, 524288));
            executors.clear();
            queuedTasks.clear();
            reqCounter = 0L;
            retainedBytes = 0L;
            chunks = 0L;
            threadsCreated = 0L;
        }

        private void spawnExecutor() {
            final ExecutorService ex = Executors.newFixedThreadPool(poolThreads,
                    ExtSupport.daemonFactory("absth-ext-queue-pool"));
            for (int i = 0; i < poolThreads; i++) {
                ex.submit(() -> ExtSupport.awaitNever());
            }
            executors.add(ex);
            threadsCreated += poolThreads;
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                byte[] payload = newPayload(n, c);
                queuedTasks.add(new QueuedPayloadJob(payload));
                retainedBytes += n;
                chunks++;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    spawnExecutor();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("executorsLeaked", executors.size());
                m.put("queuedTasks", queuedTasks.size());
                m.put("threadsCreated", threadsCreated);
                m.put("chunks", chunks);
                m.put("retainedBytes", retainedBytes);
                return m;
            }
        }
    }

    /** 3.2 ThreadLocal accumulation on leaking worker pools. */
    public static final class ThreadLocalPoolAccumulationLeak implements Mechanism {
        private static final ThreadLocal<ArrayList<byte[]>> TL =
                ThreadLocal.withInitial(ArrayList::new);
        private final List<ExecutorService> workers = new ArrayList<>();
        private final LinkedBlockingQueue<byte[]> sharedQueue = new LinkedBlockingQueue<>();
        private ExtPacing pacing;
        private long reqCounter;
        private long everyN = 420L;
        private long retainedBytes;
        private long chunks;
        private long workersCreated;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 420));
            long target = (long) (c.param("targetPayloadMiB", 34.0) * ExtNative.MIB);
            pacing = new ExtPacing(c, target, chunkMin(c, 65536), chunkMax(c, 262144));
            workers.clear();
            sharedQueue.clear();
            reqCounter = 0L;
            retainedBytes = 0L;
            chunks = 0L;
            workersCreated = 0L;
        }

        private void spawnWorker() {
            final ExecutorService ex = Executors.newSingleThreadExecutor(
                    ExtSupport.daemonFactory("absth-ext-tl-worker"));
            workers.add(ex);
            workersCreated++;
            ex.submit(() -> {
                ArrayList<byte[]> local = TL.get();
                while (true) {
                    try {
                        byte[] p = sharedQueue.poll(100L, TimeUnit.MILLISECONDS);
                        if (p != null) {
                            local.add(p);
                            Mechanism.hold(p);
                        }
                    } catch (InterruptedException e) {
                        // Keep the worker alive and accumulating.
                    }
                }
            });
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                byte[] payload = newPayload(n, c);
                sharedQueue.add(payload);
                retainedBytes += n;
                chunks++;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    spawnWorker();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("workers", workers.size());
                m.put("queuedChunks", sharedQueue.size());
                m.put("chunks", chunks);
                m.put("retainedBytes", retainedBytes);
                m.put("workersCreated", workersCreated);
                return m;
            }
        }
    }

    /** 3.3 Listener registry + event queue payloads with leaking workers. */
    public static final class ListenerQueueWithWorkersLeak implements Mechanism {
        private final Object eventLock = new Object();
        private final List<Runnable> listeners = new ArrayList<>();
        private final ArrayDeque<byte[]> eventQueue = new ArrayDeque<>();
        private final List<Thread> workers = new ArrayList<>();
        private ExtPacing pacing;
        private long reqCounter;
        private long everyN = 420L;
        private long retainedBytes;
        private long chunks;
        private long threadsCreated;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 420));
            long target = (long) (c.param("targetPayloadMiB", 38.0) * ExtNative.MIB);
            pacing = new ExtPacing(c, target, chunkMin(c, 32768), chunkMax(c, 131072));
            listeners.clear();
            eventQueue.clear();
            workers.clear();
            reqCounter = 0L;
            retainedBytes = 0L;
            chunks = 0L;
            threadsCreated = 0L;
        }

        private void spawnWorker() {
            Thread t = ExtSupport.daemon("absth-ext-listener-worker", () -> {
                while (true) {
                    synchronized (eventLock) {
                        try {
                            eventLock.wait(100L);
                        } catch (InterruptedException e) {
                            // Keep the leaked listener worker alive.
                        }
                    }
                }
            });
            t.start();
            workers.add(t);
            threadsCreated++;
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                final byte[] payload = newPayload(n, c);
                listeners.add(() -> Mechanism.hold(payload));
                eventQueue.addLast(payload);
                retainedBytes += n;
                chunks++;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    spawnWorker();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("listeners", listeners.size());
                m.put("queuedEvents", eventQueue.size());
                m.put("workers", workers.size());
                m.put("threadsCreated", threadsCreated);
                m.put("chunks", chunks);
                m.put("retainedBytes", retainedBytes);
                return m;
            }
        }
    }

    /** 3.4 Self-submitting stuck pools plus queued payload backlog. */
    public static final class SelfSubmitStuckPoolPayloadLeak implements Mechanism {
        private final List<ThreadPoolExecutor> pools = new ArrayList<>();
        private final List<QueuedPayloadJob> backlog = new ArrayList<>();
        private ExtPacing pacing;
        private long reqCounter;
        private long everyN = 420L;
        private int poolThreads = 2;
        private int queueCapacity = 256;
        private long retainedBytes;
        private long chunks;
        private long threadsCreated;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 420));
            poolThreads = Math.max(1, c.paramI("poolThreads", 2));
            queueCapacity = Math.max(1, c.paramI("queueCapacity", 256));
            long target = (long) (c.param("targetPayloadMiB", 36.0) * ExtNative.MIB);
            pacing = new ExtPacing(c, target, chunkMin(c, 65536), chunkMax(c, 524288));
            pools.clear();
            backlog.clear();
            reqCounter = 0L;
            retainedBytes = 0L;
            chunks = 0L;
            threadsCreated = 0L;
        }

        private void spawnStuckPool() {
            final int subtasks = 2;
            final ThreadPoolExecutor ex = new ThreadPoolExecutor(poolThreads, poolThreads,
                    60L, TimeUnit.SECONDS, new ArrayBlockingQueue<>(queueCapacity),
                    ExtSupport.daemonFactory("absth-ext-stuck-pool"),
                    new ThreadPoolExecutor.AbortPolicy());
            for (int w = 0; w < poolThreads; w++) {
                try {
                    ex.execute(() -> {
                        List<Future<?>> futures = new ArrayList<>();
                        for (int i = 0; i < subtasks; i++) {
                            try {
                                futures.add(ex.submit(() -> {
                                    ExtSupport.sleepQuietly(20L);
                                    return "nested";
                                }));
                            } catch (RuntimeException rejected) {
                                // Queue full: this nested task can never run.
                            }
                        }
                        for (Future<?> f : futures) {
                            try {
                                f.get();
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                                return;
                            } catch (ExecutionException e) {
                                // Nested failure does not release the rest of the waiters.
                            }
                        }
                    });
                } catch (RuntimeException rejected) {
                    // Pool already saturated at creation.
                }
            }
            pools.add(ex);
            threadsCreated += poolThreads;
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                byte[] payload = newPayload(n, c);
                backlog.add(new QueuedPayloadJob(payload));
                retainedBytes += n;
                chunks++;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    spawnStuckPool();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("stuckPools", pools.size());
                m.put("queuedPayloadJobs", backlog.size());
                m.put("threadsCreated", threadsCreated);
                m.put("chunks", chunks);
                m.put("retainedBytes", retainedBytes);
                return m;
            }
        }
    }

    /** 3.5 Growing core pool with blocked workers and queued task payloads. */
    public static final class GrowingPoolTaskPayloadLeak implements Mechanism {
        private final List<QueuedPayloadJob> waitingTasks = new ArrayList<>();
        private ThreadPoolExecutor executor;
        private ExtPacing pacing;
        private long reqCounter;
        private long everyN = 420L;
        private long retainedBytes;
        private long chunks;
        private long threadsCreated;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 420));
            long target = (long) (c.param("targetPayloadMiB", 32.0) * ExtNative.MIB);
            pacing = new ExtPacing(c, target, chunkMin(c, 32768), chunkMax(c, 262144));
            waitingTasks.clear();
            reqCounter = 0L;
            retainedBytes = 0L;
            chunks = 0L;
            threadsCreated = 0L;
            executor = new ThreadPoolExecutor(0, Integer.MAX_VALUE, 60L, TimeUnit.SECONDS,
                    new LinkedBlockingQueue<>(), ExtSupport.daemonFactory("absth-ext-grow-pool"));
        }

        private void growPool() {
            if (executor == null) {
                return;
            }
            int nextCore = (int) Math.min(Integer.MAX_VALUE - 8, threadsCreated + 1L);
            executor.setCorePoolSize(nextCore);
            executor.prestartCoreThread();
            executor.execute(() -> ExtSupport.awaitNever());
            threadsCreated++;
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                byte[] payload = newPayload(n, c);
                waitingTasks.add(new QueuedPayloadJob(payload));
                retainedBytes += n;
                chunks++;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    growPool();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("threadsCreated", threadsCreated);
                m.put("poolSize", executor == null ? 0 : executor.getPoolSize());
                m.put("queuedPayloadTasks", waitingTasks.size());
                m.put("chunks", chunks);
                m.put("retainedBytes", retainedBytes);
                return m;
            }
        }
    }
}
