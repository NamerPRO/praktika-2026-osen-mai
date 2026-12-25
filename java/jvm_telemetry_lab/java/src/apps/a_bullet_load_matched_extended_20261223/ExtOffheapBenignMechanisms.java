package apps.a_bullet_load_matched_extended_20261223;

import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Off-heap benign mechanisms (domain offheap / offheap;native): bounded direct
 * pool fill, mapped window released via Cleaner, periodic temporary direct
 * spike released via Cleaner, bounded direct slab warmup, and a direct buffer
 * LRU cache with a strict byte budget and Cleaner-based eviction.
 */
public final class ExtOffheapBenignMechanisms {

    private ExtOffheapBenignMechanisms() {
    }

    /** 8.1 Bounded direct pool filled once, then reused (borrow-return by touch). */
    public static final class DirectPoolBoundedFill implements Mechanism {
        private final List<ByteBuffer> pool = new ArrayList<>();
        private ExtPacing pacing;
        private long allocatedBytes;
        private long borrows;
        private long targetBytes;

        @Override
        public void start(Ctx c) {
            targetBytes = (long) (c.param("targetMiB", 36.0) * ExtNative.MIB);
            int cmin = Math.max(4096, c.paramI("chunkMinBytes", 1048576));
            int cmax = Math.max(cmin, c.paramI("chunkMaxBytes", 2097152));
            pacing = new ExtPacing(c, targetBytes, cmin, cmax);
            pool.clear();
            allocatedBytes = 0L;
            borrows = 0L;
        }

        private void pump(Ctx c) {
            if (pacing == null) {
                return;
            }
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                ByteBuffer b = ByteBuffer.allocateDirect(n);
                ExtNative.touch(b);
                pool.add(b);
                allocatedBytes += n;
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (pool.isEmpty()) {
                    return;
                }
                int idx = (int) Math.floorMod(borrows, pool.size());
                ExtNative.touchFirst(pool.get(idx));
                borrows++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("poolBuffers", pool.size());
                m.put("allocatedBytes", allocatedBytes);
                m.put("targetBytes", targetBytes);
                m.put("borrows", borrows);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : pool) {
                    ExtNative.free(b);
                }
                pool.clear();
            }
        }
    }

    /** 8.2 Periodic mapped window: accumulate, hold, release via Cleaner, repeat. */
    public static final class MappedBufferReleasedWindow implements Mechanism {
        private final List<MappedByteBuffer> active = new ArrayList<>();
        private Path file;
        private long windowBytes;
        private long chunkBytes;
        private long accumulateMs;
        private long holdMs;
        private long periodMs;
        private long startNs = -1L;
        private long activeBytes;
        private long cycles;
        private String phase = "idle";

        @Override
        public void start(Ctx c) {
            windowBytes = (long) (c.param("windowMiB", 24.0) * ExtNative.MIB);
            chunkBytes = Math.max(4096L, (long) (c.param("chunkMiB", 2.0) * ExtNative.MIB));
            accumulateMs = Math.max(1000L, Math.round(c.param("accumulateSec", 60.0) * 1000.0));
            holdMs = Math.max(0L, Math.round(c.param("holdSec", 90.0) * 1000.0));
            periodMs = Math.max(accumulateMs + holdMs + 1000L,
                    Math.round(c.param("periodSec", 360.0) * 1000.0));
            active.clear();
            activeBytes = 0L;
            cycles = 0L;
            startNs = -1L;
            phase = "idle";
            try {
                file = ExtNative.tempFile("absth-ext-mapped-window-");
                ExtNative.ensureLength(file, windowBytes);
            } catch (Throwable t) {
                file = null;
            }
        }

        private void releaseAll() {
            for (MappedByteBuffer b : active) {
                ExtNative.free(b);
            }
            active.clear();
            activeBytes = 0L;
        }

        private void fillToWindow() {
            while (activeBytes < windowBytes) {
                long take = Math.min(chunkBytes, windowBytes - activeBytes);
                if (take < 4096L) {
                    break;
                }
                try {
                    MappedByteBuffer mb = ExtNative.mapPrivate(file, activeBytes, take);
                    ExtNative.touch(mb);
                    active.add(mb);
                    activeBytes += take;
                } catch (Throwable t) {
                    return;
                }
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (file == null) {
                    return;
                }
                if (startNs < 0L) {
                    startNs = System.nanoTime();
                }
                long elapsedMs = Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
                long pos = elapsedMs % periodMs;
                if (pos < accumulateMs) {
                    phase = "accumulate";
                    long desired = (long) (windowBytes * Math.min(1.0,
                            (double) pos / (double) accumulateMs));
                    while (activeBytes < windowBytes) {
                        long take = Math.min(chunkBytes, windowBytes - activeBytes);
                        if (take < 4096L || desired - activeBytes < take) {
                            break;
                        }
                        try {
                            MappedByteBuffer mb = ExtNative.mapPrivate(file, activeBytes, take);
                            ExtNative.touch(mb);
                            active.add(mb);
                            activeBytes += take;
                        } catch (Throwable t) {
                            return;
                        }
                    }
                } else if (pos < accumulateMs + holdMs) {
                    phase = "hold";
                    if (activeBytes < windowBytes) {
                        fillToWindow();
                    }
                } else {
                    phase = "release";
                    if (!active.isEmpty()) {
                        releaseAll();
                        cycles++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!active.isEmpty()) {
                    ExtNative.touchFirst(active.get(0));
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("phase", phase);
                m.put("activeRegions", active.size());
                m.put("activeBytes", activeBytes);
                m.put("cycles", cycles);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                releaseAll();
                ExtNative.deleteQuietly(file);
                file = null;
            }
        }
    }

    /** 8.3 Periodic temporary direct spike: accumulate, hold, release via Cleaner. */
    public static final class TempDirectSpikeRelease implements Mechanism {
        private final List<ByteBuffer> active = new ArrayList<>();
        private long spikeBytes;
        private long chunkBytes;
        private long accumulateMs;
        private long holdMs;
        private long periodMs;
        private long startNs = -1L;
        private long activeBytes;
        private long cycles;
        private String phase = "idle";

        @Override
        public void start(Ctx c) {
            spikeBytes = (long) (c.param("spikeMiB", 28.0) * ExtNative.MIB);
            chunkBytes = Math.max(4096L, (long) (c.param("chunkMiB", 2.0) * ExtNative.MIB));
            accumulateMs = Math.max(1000L, Math.round(c.param("accumulateSec", 40.0) * 1000.0));
            holdMs = Math.max(0L, Math.round(c.param("holdSec", 80.0) * 1000.0));
            periodMs = Math.max(accumulateMs + holdMs + 1000L,
                    Math.round(c.param("periodSec", 300.0) * 1000.0));
            active.clear();
            activeBytes = 0L;
            cycles = 0L;
            startNs = -1L;
            phase = "idle";
        }

        private void releaseAll() {
            for (ByteBuffer b : active) {
                ExtNative.free(b);
            }
            active.clear();
            activeBytes = 0L;
        }

        private void fillToSpike() {
            while (activeBytes < spikeBytes) {
                long take = Math.min(chunkBytes, spikeBytes - activeBytes);
                if (take < 4096L) {
                    break;
                }
                ByteBuffer b = ByteBuffer.allocateDirect((int) take);
                ExtNative.touch(b);
                active.add(b);
                activeBytes += take;
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (startNs < 0L) {
                    startNs = System.nanoTime();
                }
                long elapsedMs = Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
                long pos = elapsedMs % periodMs;
                if (pos < accumulateMs) {
                    phase = "accumulate";
                    long desired = (long) (spikeBytes * Math.min(1.0,
                            (double) pos / (double) accumulateMs));
                    while (activeBytes < spikeBytes) {
                        long take = Math.min(chunkBytes, spikeBytes - activeBytes);
                        if (take < 4096L || desired - activeBytes < take) {
                            break;
                        }
                        ByteBuffer b = ByteBuffer.allocateDirect((int) take);
                        ExtNative.touch(b);
                        active.add(b);
                        activeBytes += take;
                    }
                } else if (pos < accumulateMs + holdMs) {
                    phase = "hold";
                    if (activeBytes < spikeBytes) {
                        fillToSpike();
                    }
                } else {
                    phase = "release";
                    if (!active.isEmpty()) {
                        releaseAll();
                        cycles++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!active.isEmpty()) {
                    ExtNative.touchFirst(active.get(0));
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("phase", phase);
                m.put("activeBuffers", active.size());
                m.put("activeBytes", activeBytes);
                m.put("cycles", cycles);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                releaseAll();
            }
        }
    }

    /** 8.4 Direct slab warmup to a fixed capacity, then reuse/touch only. */
    public static final class DirectSlabWarmup implements Mechanism {
        private final List<ByteBuffer> slabs = new ArrayList<>();
        private ExtPacing pacing;
        private long targetBytes;
        private long allocatedBytes;
        private long touches;

        @Override
        public void start(Ctx c) {
            targetBytes = (long) (c.param("slabMiB", 40.0) * ExtNative.MIB);
            int chunk = (int) Math.max(4096L, (long) (c.param("slabChunkMiB", 4.0) * ExtNative.MIB));
            pacing = new ExtPacing(c, targetBytes, chunk, chunk);
            slabs.clear();
            allocatedBytes = 0L;
            touches = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                long elapsed = pacing.activateMs();
                int n;
                while ((n = pacing.nextChunk(elapsed)) > 0) {
                    ByteBuffer b = ByteBuffer.allocateDirect(n);
                    ExtNative.touch(b);
                    slabs.add(b);
                    allocatedBytes += n;
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (slabs.isEmpty()) {
                    return;
                }
                int idx = (int) Math.floorMod(touches, slabs.size());
                ExtNative.touchFirst(slabs.get(idx));
                touches++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("slabs", slabs.size());
                m.put("allocatedBytes", allocatedBytes);
                m.put("targetBytes", targetBytes);
                m.put("touches", touches);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : slabs) {
                    ExtNative.free(b);
                }
                slabs.clear();
            }
        }
    }

    /** 8.5 Direct-buffer LRU cache with strict byte budget and Cleaner eviction. */
    public static final class DirectByteBudgetLru implements Mechanism {
        private final LinkedHashMap<String, ByteBuffer> cache =
                new LinkedHashMap<>(64, 0.75f, true);
        private String[] keys;
        private long budgetBytes;
        private int chunkBytes;
        private int keySpace;
        private long cachedBytes;
        private long evictions;
        private long hits;
        private long misses;

        @Override
        public void start(Ctx c) {
            budgetBytes = (long) (c.param("budgetMiB", 28.0) * ExtNative.MIB);
            chunkBytes = Math.max(4096, c.paramI("chunkBytes", 262144));
            keySpace = Math.max(1, c.paramI("keySpace", 256));
            keys = new String[keySpace];
            for (int i = 0; i < keySpace; i++) {
                keys[i] = "key-" + i;
            }
            cache.clear();
            cachedBytes = 0L;
            evictions = 0L;
            hits = 0L;
            misses = 0L;
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (keys == null) {
                    return;
                }
                String key = keys[(int) Math.floorMod(c.rng().nextLong(), (long) keySpace)];
                ByteBuffer cur = cache.get(key);
                if (cur != null) {
                    ExtNative.touchFirst(cur);
                    hits++;
                    return;
                }
                misses++;
                ByteBuffer b = ByteBuffer.allocateDirect(chunkBytes);
                ExtNative.touch(b);
                cache.put(key, b);
                cachedBytes += chunkBytes;
                while (cachedBytes > budgetBytes) {
                    Iterator<Map.Entry<String, ByteBuffer>> it = cache.entrySet().iterator();
                    if (!it.hasNext()) {
                        break;
                    }
                    Map.Entry<String, ByteBuffer> eldest = it.next();
                    it.remove();
                    ByteBuffer old = eldest.getValue();
                    cachedBytes -= old.capacity();
                    ExtNative.free(old);
                    evictions++;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("cacheEntries", cache.size());
                m.put("cachedBytes", cachedBytes);
                m.put("budgetBytes", budgetBytes);
                m.put("hits", hits);
                m.put("misses", misses);
                m.put("evictions", evictions);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : cache.values()) {
                    ExtNative.free(b);
                }
                cache.clear();
                cachedBytes = 0L;
            }
        }
    }
}
