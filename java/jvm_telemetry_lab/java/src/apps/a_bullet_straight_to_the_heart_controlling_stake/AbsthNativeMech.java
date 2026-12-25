package apps.a_bullet_straight_to_the_heart_controlling_stake;

import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Native/off-heap mechanisms for the ABSTH controlling-stake corpus.
 *
 * Direct/mapped buffers are touched page-by-page so both DirectBufferStatistics
 * and the container proxy see resident native memory. Leaks retain touched
 * direct/mapped buffers strongly; benign variants use bounded reusable pools,
 * bounded LRU refresh, periodic remapping of a single bounded reference, or
 * short-lived direct churn without retention. No System.gc() calls.
 */
public final class AbsthNativeMech {

    private static final long MIB = 1024L * 1024L;
    private static final int PAGE = 4096;

    private AbsthNativeMech() {
    }

    private static void touch(ByteBuffer buffer) {
        int cap = buffer.capacity();
        if (cap <= 0) {
            return;
        }
        for (int off = 0; off < cap; off += PAGE) {
            buffer.put(off, (byte) 1);
        }
        buffer.put(cap - 1, (byte) 1);
    }

    private static void touch(MappedByteBuffer buffer, long size) {
        if (size > 0) {
            for (long off = 0; off < size; off += PAGE) {
                buffer.put((int) off, (byte) 1);
            }
            buffer.put((int) (size - 1), (byte) 1);
        }
    }

    private static Path createTempFile(String prefix, long sizeBytes, Ctx c) {
        try {
            Path file = Files.createTempFile(prefix, ".bin");
            file.toFile().deleteOnExit();
            try (RandomAccessFile raf = new RandomAccessFile(file.toFile(), "rw")) {
                raf.setLength(sizeBytes);
            }
            return file;
        } catch (Throwable t) {
            c.report("native_mmap_setup_error", 1);
            return null;
        }
    }

    // --------------------------------------------------------- native leaks

    /** DirectBuffer step leak: retains unitMiB every periodSec after delaySec. */
    public static final class DirectStepLeak implements Mechanism {
        private final ArrayList<ByteBuffer> retained = new ArrayList<>();
        private int unitMiB = 2;
        private int periodSec = 60;
        private int delaySec = 0;
        private int maxSteps = 100;
        private long startNs = -1;
        private long stepsDone = 0;
        private long totalBytes = 0;

        @Override
        public void start(Ctx c) {
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxSteps = Math.max(1, c.paramI("maxSteps", maxSteps));
            startNs = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                return;
            }
            long due = (long) Math.floor((elapsed - delaySec) / periodSec) + 1;
            while (stepsDone < due && stepsDone < maxSteps) {
                try {
                    int bytes = (int) (unitMiB * MIB);
                    ByteBuffer buf = ByteBuffer.allocateDirect(bytes);
                    touch(buf);
                    retained.add(buf);
                    totalBytes += buf.capacity();
                    stepsDone++;
                } catch (Throwable t) {
                    c.report("native_direct_step_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("directBuffers", stepsDone, "totalMiB", totalBytes / (double) MIB,
                    "delaySec", delaySec, "periodSec", periodSec);
        }
    }

    /** DirectBuffer leak with growing chunk size per step. */
    public static final class GrowingChunkLeak implements Mechanism {
        private final ArrayList<ByteBuffer> retained = new ArrayList<>();
        private int baseKiB = 512;
        private int growthKiBPerStep = 64;
        private int periodSec = 45;
        private int delaySec = 0;
        private int maxSteps = 100;
        private long startNs = -1;
        private long stepsDone = 0;
        private long totalBytes = 0;

        @Override
        public void start(Ctx c) {
            baseKiB = Math.max(1, c.paramI("baseKiB", baseKiB));
            growthKiBPerStep = Math.max(0, c.paramI("growthKiBPerStep", growthKiBPerStep));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxSteps = Math.max(1, c.paramI("maxSteps", maxSteps));
            startNs = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                return;
            }
            long due = (long) Math.floor((elapsed - delaySec) / periodSec) + 1;
            while (stepsDone < due && stepsDone < maxSteps) {
                try {
                    long bytes = ((long) baseKiB + (long) growthKiBPerStep * stepsDone) * 1024L;
                    int cap = (int) Math.min(64L * MIB, Math.max(1L, bytes));
                    ByteBuffer buf = ByteBuffer.allocateDirect(cap);
                    touch(buf);
                    retained.add(buf);
                    totalBytes += buf.capacity();
                    stepsDone++;
                } catch (Throwable t) {
                    c.report("native_direct_growing_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("directBuffers", stepsDone, "totalMiB", totalBytes / (double) MIB,
                    "baseKiB", baseKiB, "growthKiBPerStep", growthKiBPerStep);
        }
    }

    /** Leaky eviction: drops every freeEvery-th allocation, retains the rest. */
    public static final class PartialReleaseDirectLeak implements Mechanism {
        private final ArrayList<ByteBuffer> retained = new ArrayList<>();
        private int unitMiB = 2;
        private int periodSec = 45;
        private int freeEvery = 5;
        private int delaySec = 0;
        private int maxSteps = 100;
        private long startNs = -1;
        private long allocIndex = 0;
        private long dropped = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            freeEvery = Math.max(2, c.paramI("freeEvery", freeEvery));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxSteps = Math.max(1, c.paramI("maxSteps", maxSteps));
            startNs = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                return;
            }
            long due = (long) Math.floor((elapsed - delaySec) / periodSec) + 1;
            while (allocIndex < due && allocIndex < maxSteps) {
                try {
                    int bytes = (int) (unitMiB * MIB);
                    ByteBuffer buf = ByteBuffer.allocateDirect(bytes);
                    touch(buf);
                    allocIndex++;
                    if ((allocIndex % freeEvery) == 0) {
                        dropped++;
                        // buf becomes unreachable; Cleaner releases it after GC
                    } else {
                        retained.add(buf);
                        retainedBytes += buf.capacity();
                    }
                } catch (Throwable t) {
                    c.report("native_direct_partial_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("allocations", allocIndex, "dropped", dropped,
                    "retainedBuffers", retained.size(), "netMiB", retainedBytes / (double) MIB);
        }
    }

    /** DirectBuffer retention only inside burst windows (e.g. 180 s every 600 s). */
    public static final class BurstyDirectLeak implements Mechanism {
        private final ArrayList<ByteBuffer> retained = new ArrayList<>();
        private int burstPeriodSec = 600;
        private int burstSec = 180;
        private int allocPeriodSec = 20;
        private int unitMiB = 2;
        private int delaySec = 0;
        private int maxSteps = 100;
        private long startNs = -1;
        private long lastCycle = -1;
        private long stepsInCycle = 0;
        private long totalSteps = 0;
        private long totalBytes = 0;

        @Override
        public void start(Ctx c) {
            burstPeriodSec = Math.max(2, c.paramI("burstPeriodSec", burstPeriodSec));
            burstSec = Math.max(1, c.paramI("burstSec", burstSec));
            allocPeriodSec = Math.max(1, c.paramI("allocPeriodSec", allocPeriodSec));
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxSteps = Math.max(1, c.paramI("maxSteps", maxSteps));
            startNs = -1;
            lastCycle = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                return;
            }
            double shifted = elapsed - delaySec;
            long cycle = (long) Math.floor(shifted / burstPeriodSec);
            double phase = shifted - cycle * (double) burstPeriodSec;
            if (cycle != lastCycle) {
                lastCycle = cycle;
                stepsInCycle = 0;
            }
            if (phase < burstSec) {
                long due = (long) Math.floor(phase / allocPeriodSec) + 1;
                int produced = 0;
                while (stepsInCycle < due && totalSteps < maxSteps && produced < 4) {
                    try {
                        int bytes = (int) (unitMiB * MIB);
                        ByteBuffer buf = ByteBuffer.allocateDirect(bytes);
                        touch(buf);
                        retained.add(buf);
                        totalSteps++;
                        stepsInCycle++;
                        totalBytes += buf.capacity();
                        produced++;
                    } catch (Throwable t) {
                        c.report("native_direct_bursty_error", 1);
                        return;
                    }
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("buffers", totalSteps, "totalMiB", totalBytes / (double) MIB,
                    "burstPeriodSec", burstPeriodSec, "burstSec", burstSec);
        }
    }

    /** Bounded-looking pool with a broken eviction check: declared capacity is never enforced. */
    public static final class BoundedLookingPoolLeak implements Mechanism {
        private final ArrayList<ByteBuffer> retained = new ArrayList<>();
        private int unitMiB = 2;
        private int periodSec = 45;
        private int declaredCapacityItems = 24;
        private int maxSteps = 40;
        private long startNs = -1;
        private long stepsDone = 0;
        private long totalBytes = 0;

        @Override
        public void start(Ctx c) {
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            declaredCapacityItems = Math.max(1, c.paramI("declaredCapacityItems", declaredCapacityItems));
            maxSteps = Math.max(1, c.paramI("maxSteps", maxSteps));
            startNs = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = (long) Math.floor(elapsed / periodSec) + 1;
            while (stepsDone < due && stepsDone < maxSteps) {
                try {
                    int bytes = (int) (unitMiB * MIB);
                    ByteBuffer buf = ByteBuffer.allocateDirect(bytes);
                    touch(buf);
                    retained.add(buf);
                    totalBytes += buf.capacity();
                    stepsDone++;
                    // BUG (intentional): eviction branch is missing; the pool
                    // grows past declaredCapacityItems without dropping entries.
                } catch (Throwable t) {
                    c.report("native_direct_pool_leak_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("buffers", stepsDone, "declaredCapacityItems", declaredCapacityItems,
                    "retainedMiB", totalBytes / (double) MIB, "poolExceeded", stepsDone > declaredCapacityItems ? 1 : 0);
        }
    }

    /** MappedByteBuffer leak: one distinct file region every periodSec, strongly retained. */
    public static final class MappedStepLeak implements Mechanism {
        private final ArrayList<MappedByteBuffer> retained = new ArrayList<>();
        private int unitMiB = 12;
        private int periodSec = 240;
        private int delaySec = 0;
        private int maxRegions = 7;
        private Path file;
        private long startNs = -1;
        private long regionsDone = 0;

        @Override
        public void start(Ctx c) {
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxRegions = Math.max(1, c.paramI("maxRegions", maxRegions));
            file = createTempFile("absth-native-map-", (long) unitMiB * MIB * maxRegions, c);
            startNs = -1;
        }

        @Override
        public void step(Ctx c) {
            if (file == null) {
                return;
            }
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                return;
            }
            long due = (long) Math.floor((elapsed - delaySec) / periodSec) + 1;
            while (regionsDone < due && regionsDone < maxRegions) {
                long offset = regionsDone * unitMiB * MIB;
                long size = (long) unitMiB * MIB;
                try (FileChannel ch = FileChannel.open(file,
                        StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                    MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE, offset, size);
                    touch(mb, size);
                    retained.add(mb);
                    regionsDone++;
                } catch (Throwable t) {
                    c.report("native_mmap_leak_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("mappedRegions", regionsDone, "totalMiB", regionsDone * (double) unitMiB,
                    "maxRegions", maxRegions, "delaySec", delaySec);
        }
    }

    /** Combined leak: direct steps + mapped regions + small per-request direct buffers. */
    public static final class MixedNativeLeak implements Mechanism {
        private final ArrayList<ByteBuffer> directRetained = new ArrayList<>();
        private final ArrayList<MappedByteBuffer> mappedRetained = new ArrayList<>();
        private int requestBytes = 384;
        private int directStepMiB = 1;
        private int directStepPeriodSec = 120;
        private int mappedMiB = 8;
        private int mappedPeriodSec = 270;
        private int maxMappedRegions = 7;
        private int maxDirectBuffers = 200000;
        private Path file;
        private long startNs = -1;
        private long seq = 0;
        private long directStepsDone = 0;
        private long mappedRegionsDone = 0;
        private long directRetainedBytes = 0;

        @Override
        public void start(Ctx c) {
            requestBytes = Math.max(1, c.paramI("requestBytes", requestBytes));
            directStepMiB = Math.max(1, c.paramI("directStepMiB", directStepMiB));
            directStepPeriodSec = Math.max(1, c.paramI("directStepPeriodSec", directStepPeriodSec));
            mappedMiB = Math.max(1, c.paramI("mappedMiB", mappedMiB));
            mappedPeriodSec = Math.max(1, c.paramI("mappedPeriodSec", mappedPeriodSec));
            maxMappedRegions = Math.max(1, c.paramI("maxMappedRegions", maxMappedRegions));
            file = createTempFile("absth-native-mixed-", (long) mappedMiB * MIB * maxMappedRegions, c);
            startNs = -1;
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (directRetained.size() >= maxDirectBuffers) {
                return;
            }
            try {
                ByteBuffer buf = ByteBuffer.allocateDirect(requestBytes);
                buf.put(0, (byte) 1);
                directRetained.add(buf);
                directRetainedBytes += buf.capacity();
            } catch (Throwable t) {
                c.report("native_mixed_request_error", 1);
            }
            Mechanism.hold(directRetained);
        }

        @Override
        public synchronized void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long dueDirect = (long) Math.floor(elapsed / directStepPeriodSec) + 1;
            while (directStepsDone < dueDirect) {
                try {
                    int bytes = (int) (directStepMiB * MIB);
                    ByteBuffer buf = ByteBuffer.allocateDirect(bytes);
                    touch(buf);
                    directRetained.add(buf);
                    directRetainedBytes += buf.capacity();
                    directStepsDone++;
                } catch (Throwable t) {
                    c.report("native_mixed_direct_error", 1);
                    break;
                }
            }
            if (file != null) {
                long dueMapped = (long) Math.floor(elapsed / mappedPeriodSec) + 1;
                while (mappedRegionsDone < dueMapped && mappedRegionsDone < maxMappedRegions) {
                    long offset = mappedRegionsDone * mappedMiB * MIB;
                    long size = (long) mappedMiB * MIB;
                    try (FileChannel ch = FileChannel.open(file,
                            StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                        MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE, offset, size);
                        touch(mb, size);
                        mappedRetained.add(mb);
                        mappedRegionsDone++;
                    } catch (Throwable t) {
                        c.report("native_mixed_mapped_error", 1);
                        break;
                    }
                }
            }
            Mechanism.hold(directRetained);
            Mechanism.hold(mappedRetained);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("smallBuffers", seq, "directSteps", directStepsDone,
                    "mappedRegions", mappedRegionsDone,
                    "directMiB", directRetainedBytes / (double) MIB,
                    "mappedMiB", mappedRegionsDone * (double) mappedMiB);
        }
    }

    // -------------------------------------------------------- native benign

    /** Fixed reusable direct-buffer pool allocated once at start, reused per request. */
    public static final class DirectPoolReuse implements Mechanism {
        private ByteBuffer[] pool;
        private int poolCount = 48;
        private int unitMiB = 1;
        private long seq = 0;

        @Override
        public void start(Ctx c) {
            poolCount = Math.max(1, c.paramI("poolCount", poolCount));
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            pool = new ByteBuffer[poolCount];
            for (int i = 0; i < poolCount; i++) {
                ByteBuffer b = ByteBuffer.allocateDirect((int) (unitMiB * MIB));
                touch(b);
                pool[i] = b;
            }
            Mechanism.hold(pool);
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            if (pool == null || pool.length == 0) {
                return;
            }
            ByteBuffer b = pool[(int) (seq % pool.length)];
            int pos = (int) ((seq * 7919L) % b.capacity());
            b.put(pos, (byte) (seq & 0x7f));
            Mechanism.hold(pool);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("poolCount", poolCount, "unitMiB", unitMiB,
                    "totalMiB", (double) poolCount * unitMiB, "requests", seq);
        }
    }

    /** Short-lived direct-buffer churn; buffers are unreachable immediately and freed by Cleaner/GC. */
    public static final class DirectChurnBenign implements Mechanism {
        private int bufferKiB = 16;
        private long allocated = 0;
        private long sink = 0;

        @Override
        public void start(Ctx c) {
            bufferKiB = Math.max(1, c.paramI("bufferKiB", bufferKiB));
        }

        @Override
        public void onRequest(Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(bufferKiB * 1024);
            b.put(0, (byte) 1);
            sink += b.get(0);
            allocated++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("allocatedDirectBuffers", allocated, "bufferKiB", bufferKiB,
                    "sink", sink);
        }
    }

    /** Scheduler-driven direct pool ramp: adds buffers until targetCount, then reuses them. */
    public static final class DirectPoolRamp implements Mechanism {
        private final ArrayList<ByteBuffer> pool = new ArrayList<>();
        private int targetCount = 64;
        private int unitMiB = 1;
        private int rampSec = 300;
        private long startNs = -1;
        private long lastNs = 0;
        private double pending = 0.0;
        private long seq = 0;

        @Override
        public void start(Ctx c) {
            targetCount = Math.max(1, c.paramI("targetCount", targetCount));
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            rampSec = Math.max(1, c.paramI("rampSec", rampSec));
            startNs = -1;
            lastNs = 0;
            pending = 0.0;
        }

        @Override
        public synchronized void step(Ctx c) {
            if (pool.size() >= targetCount) {
                return;
            }
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
                lastNs = now;
            }
            double dt = (now - lastNs) / 1_000_000_000.0;
            lastNs = now;
            if (dt < 0.0) {
                dt = 0.0;
            } else if (dt > 0.5) {
                dt = 0.5;
            }
            pending += (targetCount / (double) rampSec) * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 2) {
                n = 2;
            }
            pending -= n;
            for (int i = 0; i < n && pool.size() < targetCount; i++) {
                try {
                    ByteBuffer b = ByteBuffer.allocateDirect((int) (unitMiB * MIB));
                    touch(b);
                    pool.add(b);
                } catch (Throwable t) {
                    c.report("native_benign_ramp_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(pool);
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (pool.isEmpty()) {
                return;
            }
            ByteBuffer b = pool.get((int) (seq % pool.size()));
            int pos = (int) ((seq * 7919L) % b.capacity());
            b.put(pos, (byte) (seq & 0x7f));
            Mechanism.hold(pool);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("poolCount", pool.size(), "targetCount", targetCount,
                    "totalMiB", pool.size() * (double) unitMiB, "rampSec", rampSec);
        }
    }

    /** Bounded direct LRU cache: fixed capacity, periodic bounded refresh drops eldest buffers. */
    public static final class BoundedLruDirect implements Mechanism {
        private final LinkedHashMap<Long, ByteBuffer> cache =
                new LinkedHashMap<>(64, 0.75f, true);
        private int capacityItems = 64;
        private int unitMiB = 1;
        private int refreshEverySec = 30;
        private int refreshCount = 4;
        private long seq = 0;
        private long reads = 0;
        private long evicted = 0;
        private long startNs = -1;
        private long refreshesDone = 0;

        @Override
        public void start(Ctx c) {
            capacityItems = Math.max(1, c.paramI("capacityItems", capacityItems));
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            refreshEverySec = Math.max(1, c.paramI("refreshEverySec", refreshEverySec));
            refreshCount = Math.max(1, c.paramI("refreshCount", refreshCount));
            cache.clear();
            for (int i = 0; i < capacityItems; i++) {
                ByteBuffer b = ByteBuffer.allocateDirect((int) (unitMiB * MIB));
                touch(b);
                seq++;
                cache.put(seq, b);
            }
            startNs = -1;
            Mechanism.hold(cache);
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            reads++;
            if (cache.isEmpty()) {
                return;
            }
            Iterator<Map.Entry<Long, ByteBuffer>> it = cache.entrySet().iterator();
            if (!it.hasNext()) {
                return;
            }
            Long key = it.next().getKey();
            ByteBuffer b = cache.get(key);
            if (b != null) {
                b.put((int) ((reads * 4093L) % b.capacity()), (byte) (reads & 0x7f));
            }
            Mechanism.hold(cache);
        }

        @Override
        public synchronized void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
                return;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = (long) Math.floor(elapsed / refreshEverySec);
            while (refreshesDone < due) {
                refreshesDone++;
                for (int i = 0; i < refreshCount; i++) {
                    try {
                        ByteBuffer b = ByteBuffer.allocateDirect((int) (unitMiB * MIB));
                        touch(b);
                        seq++;
                        cache.put(seq, b);
                        while (cache.size() > capacityItems) {
                            Iterator<Map.Entry<Long, ByteBuffer>> it = cache.entrySet().iterator();
                            if (!it.hasNext()) {
                                break;
                            }
                            it.next();
                            it.remove();
                            evicted++;
                        }
                    } catch (Throwable t) {
                        c.report("native_benign_lru_error", 1);
                        return;
                    }
                }
            }
            Mechanism.hold(cache);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", cache.size(), "capacityItems", capacityItems,
                    "evicted", evicted, "refreshes", refreshesDone,
                    "residentMiB", cache.size() * (double) unitMiB);
        }
    }

    /** Periodic remap of 1 or several regions; only the current mapping array is kept. */
    public static final class MappedPeriodicReplace implements Mechanism {
        private int regionCount = 1;
        private int mapMiB = 16;
        private int periodSec = 180;
        private Path file;
        private MappedByteBuffer[] current;
        private long startNs = -1;
        private long cycles = 0;

        @Override
        public void start(Ctx c) {
            regionCount = Math.max(1, c.paramI("regionCount", regionCount));
            mapMiB = Math.max(1, c.paramI("mapMiB", mapMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            file = createTempFile("absth-native-benign-map-", (long) regionCount * mapMiB * MIB, c);
            current = new MappedByteBuffer[regionCount];
            startNs = -1;
            cycles = 0;
        }

        @Override
        public void step(Ctx c) {
            if (file == null) {
                return;
            }
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = (long) Math.floor(elapsed / periodSec) + 1;
            while (cycles < due) {
                long size = (long) mapMiB * MIB;
                try {
                    MappedByteBuffer[] next = new MappedByteBuffer[regionCount];
                    for (int i = 0; i < regionCount; i++) {
                        long offset = (long) i * size;
                        try (FileChannel ch = FileChannel.open(file,
                                StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                            MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE, offset, size);
                            touch(mb, size);
                            next[i] = mb;
                        }
                    }
                    current = next; // previous mapping array becomes unreachable -> Cleaner/GC unmaps
                    cycles++;
                } catch (Throwable t) {
                    c.report("native_benign_mmap_error", 1);
                    return;
                }
            }
            Mechanism.hold(current);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("mappingCycles", cycles, "regions", regionCount,
                    "regionMiB", mapMiB, "periodSec", periodSec);
        }
    }

    /** Bounded ring of mapped slots: replaces one of a fixed set of regions each period. */
    public static final class MappedRingBounded implements Mechanism {
        private int regions = 4;
        private int regionMiB = 8;
        private int slots = 8;
        private int periodSec = 300;
        private Path file;
        private MappedByteBuffer[] current;
        private long startNs = -1;
        private long cycles = 0;
        private int nextSlot = 0;

        @Override
        public void start(Ctx c) {
            regions = Math.max(1, c.paramI("regions", regions));
            regionMiB = Math.max(1, c.paramI("regionMiB", regionMiB));
            slots = Math.max(regions, c.paramI("slots", slots));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            file = createTempFile("absth-native-benign-ring-", (long) slots * regionMiB * MIB, c);
            current = new MappedByteBuffer[regions];
            startNs = -1;
            cycles = 0;
            nextSlot = 0;
        }

        @Override
        public void step(Ctx c) {
            if (file == null) {
                return;
            }
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            long size = (long) regionMiB * MIB;
            if (cycles == 0) {
                try {
                    int initial = Math.min(regions, slots);
                    for (int i = 0; i < initial; i++) {
                        try (FileChannel ch = FileChannel.open(file,
                                StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                            MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE,
                                    (long) i * size, size);
                            touch(mb, size);
                            current[i] = mb;
                        }
                    }
                    nextSlot = initial;
                    cycles = 1;
                } catch (Throwable t) {
                    c.report("native_benign_ring_error", 1);
                    return;
                }
                Mechanism.hold(current);
                return;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = (long) Math.floor(elapsed / periodSec) + 1;
            while (cycles < due) {
                int slot = nextSlot % slots;
                int idx = nextSlot % regions;
                try (FileChannel ch = FileChannel.open(file,
                        StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                    MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE,
                            (long) slot * size, size);
                    touch(mb, size);
                    current[idx] = mb; // old mapping at this slot becomes unreachable
                    nextSlot++;
                    cycles++;
                } catch (Throwable t) {
                    c.report("native_benign_ring_error", 1);
                    return;
                }
            }
            Mechanism.hold(current);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("cycles", cycles, "liveRegions", regions,
                    "regionMiB", regionMiB, "slots", slots, "nextSlot", nextSlot);
        }
    }

    /** Bursty direct allocation cycles with full release between bursts (sawtooth). */
    public static final class BurstDirectCycles implements Mechanism {
        private final ArrayList<ByteBuffer> retained = new ArrayList<>();
        private int burstPeriodSec = 600;
        private int burstSec = 120;
        private int allocEverySec = 10;
        private int unitMiB = 1;
        private long startNs = -1;
        private long lastCycle = -1;
        private long clearedCycle = -1;
        private long allocInCycle = 0;
        private long totalAlloc = 0;

        @Override
        public void start(Ctx c) {
            burstPeriodSec = Math.max(2, c.paramI("burstPeriodSec", burstPeriodSec));
            burstSec = Math.max(1, c.paramI("burstSec", burstSec));
            allocEverySec = Math.max(1, c.paramI("allocEverySec", allocEverySec));
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            startNs = -1;
            lastCycle = -1;
            clearedCycle = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long cycle = (long) Math.floor(elapsed / burstPeriodSec);
            double phase = elapsed - cycle * (double) burstPeriodSec;
            if (cycle != lastCycle) {
                lastCycle = cycle;
                allocInCycle = 0;
            }
            if (clearedCycle != cycle && phase >= burstSec) {
                retained.clear();
                clearedCycle = cycle;
                Mechanism.hold(retained);
            }
            if (phase < burstSec) {
                long due = (long) Math.floor(phase / allocEverySec) + 1;
                while (allocInCycle < due && allocInCycle < 200) {
                    try {
                        ByteBuffer b = ByteBuffer.allocateDirect((int) (unitMiB * MIB));
                        touch(b);
                        retained.add(b);
                        allocInCycle++;
                        totalAlloc++;
                    } catch (Throwable t) {
                        c.report("native_benign_bursty_error", 1);
                        return;
                    }
                }
                Mechanism.hold(retained);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("liveBuffers", retained.size(), "totalAllocated", totalAlloc,
                    "burstPeriodSec", burstPeriodSec, "burstSec", burstSec);
        }
    }
}
