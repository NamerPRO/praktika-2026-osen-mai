package apps.a_bullet_load_matched_train_20261222;

import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * 8 bounded native/off-heap mechanisms (25 scenarios via parameters/schedules).
 * Every mechanism has a hard capacity (pool/budget/window) or releases its
 * direct/mapped buffers through Cleaner; page touching commits native pages.
 */
public final class NativeBenignMechanisms {

    private NativeBenignMechanisms() {
    }

    private static final long MIB = NativeUtil.MIB;

    private static int chunkSizeBytes(Ctx c) {
        return Math.max(1, c.paramI("chunkMiB", 1)) * 1024 * 1024;
    }

    public static final class DirectPoolBounded implements Mechanism {
        private final ArrayDeque<ByteBuffer> pool = new ArrayDeque<>();
        private Pacing pacing;
        private int chunkBytes;
        private long allocated;
        private long errors;

        @Override
        public void start(Ctx c) {
            chunkBytes = chunkSizeBytes(c);
            long target = (long) (c.param("targetMiB", 48.0) * MIB);
            pacing = new Pacing(c, target, chunkBytes, chunkBytes);
            allocated = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                if (n > 0) {
                    try {
                        ByteBuffer b = ByteBuffer.allocateDirect(n);
                        NativeUtil.touch(b);
                        pool.addLast(b);
                        allocated += n;
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!pool.isEmpty()) {
                    ByteBuffer b = pool.pollFirst();
                    NativeUtil.touchFirst(b);
                    pool.addLast(b);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("buffers", pool.size(), "poolMiB", allocated / (double) MIB, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : pool) {
                    NativeUtil.free(b);
                }
                pool.clear();
                allocated = 0L;
            }
        }
    }

    public static final class DirectBorrowReturnPool implements Mechanism {
        private final ArrayDeque<ByteBuffer> pool = new ArrayDeque<>();
        private Pacing pacing;
        private int chunkBytes;
        private long allocated;
        private long errors;
        private long seq;

        @Override
        public void start(Ctx c) {
            chunkBytes = chunkSizeBytes(c);
            long target = (long) (c.param("targetMiB", 32.0) * MIB);
            pacing = new Pacing(c, target, chunkBytes, chunkBytes);
            allocated = 0L;
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                if (n > 0) {
                    try {
                        ByteBuffer b = ByteBuffer.allocateDirect(n);
                        NativeUtil.touch(b);
                        pool.addLast(b);
                        allocated += n;
                    } catch (Throwable t) {
                        errors++;
                    }
                }
                if (!pool.isEmpty()) {
                    ByteBuffer b = pool.pollFirst();
                    NativeUtil.touchFirst(b);
                    pool.addLast(b);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("buffers", pool.size(), "poolMiB", allocated / (double) MIB, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : pool) {
                    NativeUtil.free(b);
                }
                pool.clear();
                allocated = 0L;
            }
        }
    }

    public static final class TempDirectSpikeRelease implements Mechanism {
        private final ArrayList<ByteBuffer> held = new ArrayList<>();
        private long startNs = -1L;
        private long cycleIndex = -1L;
        private long allocatedInCycle;
        private long cycles;
        private long errors;
        private double spikeMiB = 32.0;
        private double holdSec = 90.0;
        private double periodSec = 450.0;
        private int chunkBytes = 1048576;

        @Override
        public void start(Ctx c) {
            spikeMiB = c.param("spikeMiB", 32.0);
            holdSec = c.param("holdSec", 90.0);
            periodSec = c.param("periodSec", 450.0);
            chunkBytes = Math.max(1, c.paramI("chunkBytes", 1048576));
        }

        private long activate() {
            if (startNs < 0L) {
                startNs = System.nanoTime();
            }
            return Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
        }

        private void releaseAll() {
            for (ByteBuffer b : held) {
                NativeUtil.free(b);
            }
            held.clear();
            allocatedInCycle = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                long el = activate();
                long periodMs = Math.max(1L, (long) Math.round(periodSec * 1000.0));
                long holdMs = Math.min(periodMs, Math.max(1L, (long) Math.round(holdSec * 1000.0)));
                long cyc = el / periodMs;
                long phase = el % periodMs;
                if (cyc != cycleIndex) {
                    if (cycleIndex >= 0L) {
                        cycles++;
                    }
                    cycleIndex = cyc;
                    releaseAll();
                }
                long target = (long) (spikeMiB * MIB);
                if (phase < holdMs) {
                    if (allocatedInCycle < target) {
                        try {
                            int n = (int) Math.min((long) chunkBytes, target - allocatedInCycle);
                            ByteBuffer b = ByteBuffer.allocateDirect(n);
                            NativeUtil.touch(b);
                            held.add(b);
                            allocatedInCycle += n;
                        } catch (Throwable t) {
                            errors++;
                        }
                    }
                } else if (!held.isEmpty()) {
                    releaseAll();
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("heldMiB", allocatedInCycle / (double) MIB, "buffers", held.size(), "cycles", cycles);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                releaseAll();
            }
        }
    }

    public static final class MappedRingBounded implements Mechanism {
        private final ArrayList<MappedByteBuffer> regions = new ArrayList<>();
        private Pacing pacing;
        private int chunkBytes;
        private Path file;
        private long mappedBytes;
        private long errors;
        private int rotate;
        private long seq;

        @Override
        public void start(Ctx c) {
            chunkBytes = chunkSizeBytes(c);
            long target = (long) (c.param("targetMiB", 40.0) * MIB);
            pacing = new Pacing(c, target, chunkBytes, chunkBytes);
            mappedBytes = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                if (file == null) {
                    try {
                        file = NativeUtil.tempFile("absth_mr_");
                    } catch (Throwable t) {
                        errors++;
                        return;
                    }
                }
                int n = pacing.nextChunk(pacing.activateMs());
                if (n > 0) {
                    try {
                        MappedByteBuffer mb = NativeUtil.mapPrivate(file, mappedBytes, n);
                        NativeUtil.touch(mb);
                        regions.add(mb);
                        mappedBytes += n;
                    } catch (Throwable t) {
                        errors++;
                    }
                } else if (!regions.isEmpty()) {
                    MappedByteBuffer mb = regions.get(rotate++ % regions.size());
                    NativeUtil.touchFirst(mb);
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!regions.isEmpty()) {
                    MappedByteBuffer mb = regions.get(Pacing.index(seq++, regions.size()));
                    NativeUtil.touchFirst(mb);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("regions", regions.size(), "mappedMiB", mappedBytes / (double) MIB, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (MappedByteBuffer mb : regions) {
                    NativeUtil.free(mb);
                }
                regions.clear();
                NativeUtil.deleteQuietly(file);
                file = null;
                mappedBytes = 0L;
            }
        }
    }

    public static final class MappedTempWindowRelease implements Mechanism {
        private final ArrayList<MappedByteBuffer> held = new ArrayList<>();
        private long startNs = -1L;
        private long cycleIndex = -1L;
        private long allocatedInCycle;
        private long cycles;
        private long errors;
        private Path file;
        private double windowMiB = 24.0;
        private double holdSec = 100.0;
        private double periodSec = 300.0;
        private int chunkBytes = 2 * 1024 * 1024;

        @Override
        public void start(Ctx c) {
            windowMiB = c.param("windowMiB", 24.0);
            holdSec = c.param("holdSec", 100.0);
            periodSec = c.param("periodSec", 300.0);
            chunkBytes = chunkSizeBytes(c);
        }

        private long activate() {
            if (startNs < 0L) {
                startNs = System.nanoTime();
            }
            return Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
        }

        private void releaseAll() {
            for (MappedByteBuffer mb : held) {
                NativeUtil.free(mb);
            }
            held.clear();
            allocatedInCycle = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (file == null) {
                    try {
                        file = NativeUtil.tempFile("absth_mw_");
                    } catch (Throwable t) {
                        errors++;
                        return;
                    }
                }
                long el = activate();
                long periodMs = Math.max(1L, (long) Math.round(periodSec * 1000.0));
                long holdMs = Math.min(periodMs, Math.max(1L, (long) Math.round(holdSec * 1000.0)));
                long cyc = el / periodMs;
                long phase = el % periodMs;
                if (cyc != cycleIndex) {
                    if (cycleIndex >= 0L) {
                        cycles++;
                    }
                    cycleIndex = cyc;
                    releaseAll();
                }
                long target = (long) (windowMiB * MIB);
                if (phase < holdMs) {
                    if (allocatedInCycle < target) {
                        try {
                            int n = (int) Math.min((long) chunkBytes, target - allocatedInCycle);
                            MappedByteBuffer mb = NativeUtil.mapPrivate(file, allocatedInCycle, n);
                            NativeUtil.touch(mb);
                            held.add(mb);
                            allocatedInCycle += n;
                        } catch (Throwable t) {
                            errors++;
                        }
                    }
                } else if (!held.isEmpty()) {
                    releaseAll();
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("heldMiB", allocatedInCycle / (double) MIB, "regions", held.size(), "cycles", cycles);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                releaseAll();
                NativeUtil.deleteQuietly(file);
                file = null;
            }
        }
    }

    public static final class DirectByteBudgetLru implements Mechanism {
        private final LinkedHashMap<Long, ByteBuffer> cache = new LinkedHashMap<>(16, 0.75f, true);
        private int chunkBytes = 131072;
        private int keySpace = 576;
        private long budgetBytes = 36L * MIB;
        private long totalBytes;
        private long seq;
        private long evictions;
        private long errors;

        @Override
        public void start(Ctx c) {
            chunkBytes = Math.max(1, c.paramI("chunkBytes", 131072));
            keySpace = Math.max(1, c.paramI("keySpace", 576));
            budgetBytes = Math.max(1L, (long) (c.param("budgetMiB", 36.0) * MIB));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                long key = Pacing.index(seq++, keySpace);
                ByteBuffer b = cache.get(key);
                if (b == null) {
                    try {
                        b = ByteBuffer.allocateDirect(chunkBytes);
                        NativeUtil.touch(b);
                        cache.put(key, b);
                        totalBytes += chunkBytes;
                        while (totalBytes > budgetBytes && !cache.isEmpty()) {
                            Iterator<Map.Entry<Long, ByteBuffer>> it = cache.entrySet().iterator();
                            Map.Entry<Long, ByteBuffer> e = it.next();
                            ByteBuffer old = e.getValue();
                            totalBytes -= old.capacity();
                            it.remove();
                            NativeUtil.free(old);
                            evictions++;
                        }
                    } catch (Throwable t) {
                        errors++;
                        return;
                    }
                } else {
                    NativeUtil.touchFirst(b);
                }
                Mechanism.hold(totalBytes);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", cache.size(), "totalMiB", totalBytes / (double) MIB,
                        "evictions", evictions, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : cache.values()) {
                    NativeUtil.free(b);
                }
                cache.clear();
                totalBytes = 0L;
            }
        }
    }

    public static final class MappedSegmentWarmup implements Mechanism {
        private final ArrayList<MappedByteBuffer> segments = new ArrayList<>();
        private final ArrayList<Path> files = new ArrayList<>();
        private Pacing pacing;
        private int chunkBytes;
        private long mappedBytes;
        private long errors;
        private int rotate;
        private long seq;

        @Override
        public void start(Ctx c) {
            chunkBytes = chunkSizeBytes(c);
            long target = (long) (c.param("targetMiB", 56.0) * MIB);
            pacing = new Pacing(c, target, chunkBytes, chunkBytes);
            mappedBytes = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                if (n > 0) {
                    try {
                        Path f = NativeUtil.tempFile("absth_ms_");
                        MappedByteBuffer mb = NativeUtil.mapPrivate(f, 0L, n);
                        NativeUtil.touch(mb);
                        segments.add(mb);
                        files.add(f);
                        mappedBytes += n;
                    } catch (Throwable t) {
                        errors++;
                    }
                } else if (!segments.isEmpty()) {
                    MappedByteBuffer mb = segments.get(rotate++ % segments.size());
                    NativeUtil.touchFirst(mb);
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!segments.isEmpty()) {
                    MappedByteBuffer mb = segments.get(Pacing.index(seq++, segments.size()));
                    NativeUtil.touchFirst(mb);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("segments", segments.size(), "mappedMiB", mappedBytes / (double) MIB, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (MappedByteBuffer mb : segments) {
                    NativeUtil.free(mb);
                }
                segments.clear();
                for (Path f : files) {
                    NativeUtil.deleteQuietly(f);
                }
                files.clear();
                mappedBytes = 0L;
            }
        }
    }

    public static final class DirectSlabWarmup implements Mechanism {
        private final ArrayList<ByteBuffer> slabs = new ArrayList<>();
        private Pacing pacing;
        private int chunkBytes;
        private long allocated;
        private long errors;
        private long seq;

        @Override
        public void start(Ctx c) {
            chunkBytes = chunkSizeBytes(c);
            long target = (long) (c.param("targetMiB", 44.0) * MIB);
            pacing = new Pacing(c, target, chunkBytes, chunkBytes);
            allocated = 0L;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                if (n > 0) {
                    try {
                        ByteBuffer b = ByteBuffer.allocateDirect(n);
                        NativeUtil.touch(b);
                        slabs.add(b);
                        allocated += n;
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!slabs.isEmpty()) {
                    ByteBuffer b = slabs.get(Pacing.index(seq++, slabs.size()));
                    NativeUtil.touchFirst(b);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("slabs", slabs.size(), "allocatedMiB", allocated / (double) MIB, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : slabs) {
                    NativeUtil.free(b);
                }
                slabs.clear();
                allocated = 0L;
            }
        }
    }
}
