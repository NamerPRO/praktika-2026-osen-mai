package apps.a_bullet_load_matched_extended_20261223;

import java.net.http.HttpClient;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Combined benign mechanisms across domains (heap;threads, threads;native,
 * offheap;heap, native;offheap;heap): bounded LRU cache + normal thread pool,
 * virtual threads finishing after streaming parse, reused HttpClient + pool +
 * direct buffers, bounded connection/direct pools + bounded queue, and a
 * bounded cache + periodic mapped window + bounded direct pool.
 */
public final class ExtCombinedBenignMechanisms {

    private ExtCombinedBenignMechanisms() {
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

    /** 9.1 Bounded LRU heap cache + normal bounded daemon thread pool. */
    public static final class BoundedLruCacheWithThreadPool implements Mechanism {
        private final LinkedHashMap<String, byte[]> cache =
                new LinkedHashMap<>(1024, 0.75f, true) {
                    @Override
                    protected boolean removeEldestEntry(Map.Entry<String, byte[]> eldest) {
                        return size() > maxEntries;
                    }
                };
        private String[] keys;
        private ExtPacing cachePacing;
        private ThreadPoolExecutor pool;
        private volatile int maxEntries = 9216;
        private int valueBytes = 4096;
        private int keySpace = 36864;
        private int taskKiB = 1;
        private long taskSleepMs = 5L;
        private long cacheTargetBytes;
        private long cacheBytes;
        private long fillIndex;
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong rejected = new AtomicLong();

        @Override
        public void start(Ctx c) {
            double plateauMiB = c.param("plateauMiB", 36.0);
            valueBytes = Math.max(64, c.paramI("valueBytes", 4096));
            maxEntries = Math.max(1, c.paramI("maxEntries", 9216));
            keySpace = Math.max(1, c.paramI("keySpace", 36864));
            int poolSize = Math.max(1, c.paramI("poolSize", 4));
            int queueCapacity = Math.max(1, c.paramI("queueCapacity", 256));
            taskKiB = Math.max(1, c.paramI("taskKiB", 1));
            taskSleepMs = Math.max(0L, Math.round(c.param("taskSleepMs", 5.0)));
            keys = new String[keySpace];
            for (int i = 0; i < keySpace; i++) {
                keys[i] = "k-" + i;
            }
            cache.clear();
            cacheBytes = 0L;
            fillIndex = 0L;
            cacheTargetBytes = (long) (plateauMiB * ExtNative.MIB);
            cachePacing = new ExtPacing(c, cacheTargetBytes, valueBytes, valueBytes);
            pool = new ThreadPoolExecutor(poolSize, poolSize, 60L, TimeUnit.SECONDS,
                    new ArrayBlockingQueue<>(queueCapacity),
                    ExtSupport.daemonFactory("absth-ext-combined-pool"),
                    new ThreadPoolExecutor.AbortPolicy());
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (cachePacing == null) {
                    return;
                }
                long elapsed = cachePacing.activateMs();
                int n;
                while ((n = cachePacing.nextChunk(elapsed)) > 0) {
                    if (cache.size() >= maxEntries) {
                        continue;
                    }
                    byte[] value = new byte[n];
                    ExtSupport.touchEdges(value);
                    String key = keys[(int) (fillIndex % keys.length)];
                    cache.put(key, value);
                    cacheBytes += n;
                    fillIndex++;
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            String[] ks = keys;
            if (ks != null) {
                String key = ks[(int) Math.floorMod(c.rng().nextLong(), (long) ks.length)];
                synchronized (this) {
                    byte[] v = cache.get(key);
                    if (v != null) {
                        ExtSupport.touchFirst(v);
                    }
                }
            }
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
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("cacheEntries", cache.size());
                m.put("cacheBytes", cacheBytes);
                m.put("cacheTargetBytes", cacheTargetBytes);
                m.put("poolCompleted", completed.get());
                m.put("poolRejected", rejected.get());
                m.put("fillIndex", fillIndex);
                return m;
            }
        }

        @Override
        public void stop() {
            shutdownQuietly(pool);
            synchronized (this) {
                cache.clear();
            }
        }
    }

    /** 9.2 Virtual threads finish streaming chunk parse and terminate promptly. */
    public static final class VirtualThreadsFinishStreamingParse implements Mechanism {
        private volatile int chunks = 4;
        private volatile int chunkKiB = 2;
        private final AtomicLong virtualStarted = new AtomicLong();
        private final AtomicLong chunksProcessed = new AtomicLong();
        private final AtomicLong requests = new AtomicLong();

        @Override
        public void start(Ctx c) {
            chunks = Math.max(1, c.paramI("chunks", 4));
            chunkKiB = Math.max(1, c.paramI("chunkKiB", 2));
        }

        @Override
        public void onRequest(Ctx c) {
            final int count = chunks;
            final int bytes = chunkKiB * 1024;
            virtualStarted.incrementAndGet();
            Thread.ofVirtual().start(() -> {
                long sum = 0L;
                for (int i = 0; i < count; i++) {
                    byte[] chunk = new byte[bytes];
                    chunk[0] = (byte) i;
                    sum += System.identityHashCode(chunk);
                    chunksProcessed.incrementAndGet();
                }
                Mechanism.hold(sum);
                requests.incrementAndGet();
            });
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("virtualStarted", virtualStarted.get(),
                    "chunksProcessed", chunksProcessed.get(), "requests", requests.get(),
                    "chunks", chunks, "chunkKiB", chunkKiB);
        }
    }

    /** 9.3 Reused HttpClient + bounded pool + bounded preallocated direct pool. */
    public static final class ReusedHttpClientAndThreadPoolNormal implements Mechanism {
        private final ArrayDeque<ByteBuffer> directPool = new ArrayDeque<>();
        private final AtomicLong uses = new AtomicLong();
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong rejected = new AtomicLong();
        private volatile ThreadPoolExecutor pool;
        private volatile HttpClient client;
        private volatile int poolSize = 4;
        private volatile int queueCapacity = 256;
        private volatile int taskKiB = 1;
        private volatile long taskSleepMs = 4L;
        private volatile int directPoolBuffers = 8;
        private volatile int directBufferKiB = 256;

        @Override
        public void start(Ctx c) {
            poolSize = Math.max(1, c.paramI("poolSize", 4));
            queueCapacity = Math.max(1, c.paramI("queueCapacity", 256));
            taskKiB = Math.max(1, c.paramI("taskKiB", 1));
            taskSleepMs = Math.max(0L, Math.round(c.param("taskSleepMs", 4.0)));
            directPoolBuffers = Math.max(1, c.paramI("directPoolBuffers", 8));
            directBufferKiB = Math.max(1, c.paramI("directBufferKiB", 256));
            pool = new ThreadPoolExecutor(poolSize, poolSize, 60L, TimeUnit.SECONDS,
                    new ArrayBlockingQueue<>(queueCapacity),
                    ExtSupport.daemonFactory("absth-ext-reuse-pool"),
                    new ThreadPoolExecutor.AbortPolicy());
            client = HttpClient.newBuilder().executor(pool)
                    .connectTimeout(Duration.ofSeconds(1)).build();
            synchronized (directPool) {
                directPool.clear();
                for (int i = 0; i < directPoolBuffers; i++) {
                    ByteBuffer b = ByteBuffer.allocateDirect(directBufferKiB * 1024);
                    ExtNative.touchFirst(b);
                    directPool.add(b);
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            uses.incrementAndGet();
            ByteBuffer b;
            synchronized (directPool) {
                b = directPool.poll();
                if (b != null) {
                    directPool.add(b);
                }
            }
            if (b != null) {
                ExtNative.touchFirst(b);
            }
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
            synchronized (directPool) {
                return Map.of("clientUses", uses.get(), "singleClient", client != null,
                        "poolCompleted", completed.get(), "poolRejected", rejected.get(),
                        "directBuffersAvailable", directPool.size(),
                        "directBytes", (long) directPool.size() * directBufferKiB * 1024L);
            }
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
            synchronized (directPool) {
                for (ByteBuffer b : directPool) {
                    ExtNative.free(b);
                }
                directPool.clear();
            }
        }
    }

    /** 9.4 Bounded connection pool + bounded direct pool + bounded queue. */
    public static final class ConnectionPoolDirectPoolBoundedQueue implements Mechanism {
        private final ArrayDeque<byte[]> connections = new ArrayDeque<>();
        private ArrayBlockingQueue<byte[]> queue;
        private final List<ByteBuffer> directPool = new ArrayList<>();
        private ExtPacing directPacing;
        private volatile int poolSize = 64;
        private volatile int connBufferKiB = 64;
        private volatile int itemKiB = 2;
        private volatile int queueCapacity = 256;
        private long directTargetBytes;
        private long directBytes;
        private long connBorrows;
        private long directBorrows;
        private long queueOffers;

        @Override
        public void start(Ctx c) {
            poolSize = Math.max(1, c.paramI("poolSize", 64));
            connBufferKiB = Math.max(1, c.paramI("connBufferKiB", 64));
            itemKiB = Math.max(1, c.paramI("itemKiB", 2));
            queueCapacity = Math.max(1, c.paramI("queueCapacity", 256));
            connections.clear();
            for (int i = 0; i < poolSize; i++) {
                connections.add(new byte[connBufferKiB * 1024]);
            }
            queue = new ArrayBlockingQueue<>(queueCapacity);
            directTargetBytes = (long) (c.param("targetMiB", 24.0) * ExtNative.MIB);
            int cmin = Math.max(4096, c.paramI("chunkMinBytes", 1048576));
            int cmax = Math.max(cmin, c.paramI("chunkMaxBytes", 2097152));
            directPacing = new ExtPacing(c, directTargetBytes, cmin, cmax);
            directPool.clear();
            directBytes = 0L;
            connBorrows = 0L;
            directBorrows = 0L;
            queueOffers = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (directPacing == null) {
                    return;
                }
                long elapsed = directPacing.activateMs();
                int n;
                while ((n = directPacing.nextChunk(elapsed)) > 0) {
                    ByteBuffer b = ByteBuffer.allocateDirect(n);
                    ExtNative.touch(b);
                    directPool.add(b);
                    directBytes += n;
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            byte[] conn;
            synchronized (connections) {
                conn = connections.poll();
            }
            if (conn != null) {
                conn[0] = (byte) (conn[0] + 1);
                synchronized (connections) {
                    connections.add(conn);
                }
                connBorrows++;
            }
            ArrayBlockingQueue<byte[]> q = queue;
            if (q != null) {
                byte[] item = new byte[itemKiB * 1024];
                ExtSupport.touchFirst(item);
                q.offer(item);
                byte[] out = q.poll();
                if (out != null) {
                    ExtSupport.touchFirst(out);
                    Mechanism.hold(out.length);
                }
                queueOffers++;
            }
            synchronized (this) {
                if (!directPool.isEmpty()) {
                    int idx = (int) Math.floorMod(directBorrows, (long) directPool.size());
                    ExtNative.touchFirst(directPool.get(idx));
                    directBorrows++;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("connectionBuffers", connections.size());
                m.put("poolSize", poolSize);
                m.put("queueDepth", queue == null ? 0 : queue.size());
                m.put("queueCapacity", queueCapacity);
                m.put("directBuffers", directPool.size());
                m.put("directBytes", directBytes);
                m.put("directTargetBytes", directTargetBytes);
                m.put("connBorrows", connBorrows);
                m.put("directBorrows", directBorrows);
                m.put("queueOffers", queueOffers);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : directPool) {
                    ExtNative.free(b);
                }
                directPool.clear();
            }
            synchronized (connections) {
                connections.clear();
            }
            if (queue != null) {
                queue.clear();
            }
        }
    }

    /** 9.5 Bounded heap LRU cache + periodic mapped window + bounded direct pool. */
    public static final class BoundedCacheMappedWindowDirectPool implements Mechanism {
        private final LinkedHashMap<String, byte[]> cache =
                new LinkedHashMap<>(1024, 0.75f, true) {
                    @Override
                    protected boolean removeEldestEntry(Map.Entry<String, byte[]> eldest) {
                        return size() > cacheMaxEntries;
                    }
                };
        private final List<ByteBuffer> directPool = new ArrayList<>();
        private final List<MappedByteBuffer> mappedActive = new ArrayList<>();
        private String[] keys;
        private ExtPacing cachePacing;
        private ExtPacing directPacing;
        private Path mapFile;
        private volatile int cacheMaxEntries = 6144;
        private int cacheValueBytes = 4096;
        private int cacheKeySpace = 24576;
        private long cacheTargetBytes;
        private long cacheBytes;
        private long cacheFillIndex;
        private long directTargetBytes;
        private long directBytes;
        private long mapWindowBytes;
        private long mapChunkBytes;
        private long mapAccumulateMs;
        private long mapHoldMs;
        private long mapPeriodMs;
        private long mapActiveBytes;
        private long mapCycles;
        private long mapStartNs = -1L;
        private String mapPhase = "idle";
        private long touchSeq;

        @Override
        public void start(Ctx c) {
            double cachePlateauMiB = c.param("cachePlateauMiB", 24.0);
            cacheValueBytes = Math.max(64, c.paramI("cacheValueBytes", 4096));
            cacheMaxEntries = Math.max(1, c.paramI("cacheMaxEntries", 6144));
            cacheKeySpace = Math.max(1, c.paramI("cacheKeySpace", 24576));
            keys = new String[cacheKeySpace];
            for (int i = 0; i < cacheKeySpace; i++) {
                keys[i] = "ck-" + i;
            }
            cache.clear();
            cacheBytes = 0L;
            cacheFillIndex = 0L;
            cacheTargetBytes = (long) (cachePlateauMiB * ExtNative.MIB);
            cachePacing = ExtPacing.linear(cacheTargetBytes, cacheValueBytes, cacheValueBytes,
                    c.param("cacheFillWindowSec", 300.0));

            double directTargetMiB = c.param("directTargetMiB", 12.0);
            int dmin = Math.max(4096, c.paramI("directChunkMinBytes", 1048576));
            int dmax = Math.max(dmin, c.paramI("directChunkMaxBytes", 2097152));
            directTargetBytes = (long) (directTargetMiB * ExtNative.MIB);
            directPacing = ExtPacing.linear(directTargetBytes, dmin, dmax,
                    c.param("directFillWindowSec", 180.0));
            directPool.clear();
            directBytes = 0L;

            mapWindowBytes = (long) (c.param("mapWindowMiB", 12.0) * ExtNative.MIB);
            mapChunkBytes = Math.max(4096L, (long) (c.param("mapChunkMiB", 2.0) * ExtNative.MIB));
            mapAccumulateMs = Math.max(1000L, Math.round(c.param("mapAccumulateSec", 30.0) * 1000.0));
            mapHoldMs = Math.max(0L, Math.round(c.param("mapHoldSec", 60.0) * 1000.0));
            mapPeriodMs = Math.max(mapAccumulateMs + mapHoldMs + 1000L,
                    Math.round(c.param("mapPeriodSec", 240.0) * 1000.0));
            mappedActive.clear();
            mapActiveBytes = 0L;
            mapCycles = 0L;
            mapStartNs = -1L;
            mapPhase = "idle";
            try {
                mapFile = ExtNative.tempFile("absth-ext-combined-map-");
                ExtNative.ensureLength(mapFile, mapWindowBytes);
            } catch (Throwable t) {
                mapFile = null;
            }
        }

        private void releaseMapped() {
            for (MappedByteBuffer b : mappedActive) {
                ExtNative.free(b);
            }
            mappedActive.clear();
            mapActiveBytes = 0L;
        }

        private void pumpMapped() {
            if (mapFile == null) {
                return;
            }
            if (mapStartNs < 0L) {
                mapStartNs = System.nanoTime();
            }
            long elapsedMs = Math.max(0L, (System.nanoTime() - mapStartNs) / 1_000_000L);
            long pos = elapsedMs % mapPeriodMs;
            if (pos < mapAccumulateMs) {
                mapPhase = "accumulate";
                long desired = (long) (mapWindowBytes * Math.min(1.0,
                        (double) pos / (double) mapAccumulateMs));
                while (mapActiveBytes < mapWindowBytes) {
                    long take = Math.min(mapChunkBytes, mapWindowBytes - mapActiveBytes);
                    if (take < 4096L || desired - mapActiveBytes < take) {
                        break;
                    }
                    try {
                        MappedByteBuffer mb = ExtNative.mapPrivate(mapFile, mapActiveBytes, take);
                        ExtNative.touch(mb);
                        mappedActive.add(mb);
                        mapActiveBytes += take;
                    } catch (Throwable t) {
                        return;
                    }
                }
            } else if (pos < mapAccumulateMs + mapHoldMs) {
                mapPhase = "hold";
                while (mapActiveBytes < mapWindowBytes) {
                    long take = Math.min(mapChunkBytes, mapWindowBytes - mapActiveBytes);
                    if (take < 4096L) {
                        break;
                    }
                    try {
                        MappedByteBuffer mb = ExtNative.mapPrivate(mapFile, mapActiveBytes, take);
                        ExtNative.touch(mb);
                        mappedActive.add(mb);
                        mapActiveBytes += take;
                    } catch (Throwable t) {
                        return;
                    }
                }
            } else {
                mapPhase = "release";
                if (!mappedActive.isEmpty()) {
                    releaseMapped();
                    mapCycles++;
                }
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (cachePacing != null) {
                    long elapsed = cachePacing.activateMs();
                    int n;
                    while ((n = cachePacing.nextChunk(elapsed)) > 0) {
                        if (cache.size() >= cacheMaxEntries) {
                            continue;
                        }
                        byte[] value = new byte[n];
                        ExtSupport.touchEdges(value);
                        String key = keys[(int) (cacheFillIndex % keys.length)];
                        cache.put(key, value);
                        cacheBytes += n;
                        cacheFillIndex++;
                    }
                }
                if (directPacing != null) {
                    long elapsed = directPacing.activateMs();
                    int n;
                    while ((n = directPacing.nextChunk(elapsed)) > 0) {
                        ByteBuffer b = ByteBuffer.allocateDirect(n);
                        ExtNative.touch(b);
                        directPool.add(b);
                        directBytes += n;
                    }
                }
                pumpMapped();
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (keys != null) {
                    String key = keys[(int) Math.floorMod(c.rng().nextLong(), (long) keys.length)];
                    byte[] v = cache.get(key);
                    if (v != null) {
                        ExtSupport.touchFirst(v);
                    }
                }
                if (!directPool.isEmpty()) {
                    int idx = (int) Math.floorMod(touchSeq, (long) directPool.size());
                    ExtNative.touchFirst(directPool.get(idx));
                }
                if (!mappedActive.isEmpty()) {
                    ExtNative.touchFirst(mappedActive.get(0));
                }
                touchSeq++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("cacheEntries", cache.size());
                m.put("cacheBytes", cacheBytes);
                m.put("cacheTargetBytes", cacheTargetBytes);
                m.put("directBuffers", directPool.size());
                m.put("directBytes", directBytes);
                m.put("directTargetBytes", directTargetBytes);
                m.put("mapPhase", mapPhase);
                m.put("mappedActiveBytes", mapActiveBytes);
                m.put("mappedCycles", mapCycles);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                releaseMapped();
                ExtNative.deleteQuietly(mapFile);
                mapFile = null;
                for (ByteBuffer b : directPool) {
                    ExtNative.free(b);
                }
                directPool.clear();
                cache.clear();
            }
        }
    }
}
