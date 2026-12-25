package apps.nativemem;

import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Механизмы для отдельного пакета сценариев Native/off-heap.
 *
 * <p>Сценарии намеренно не вызывают System.gc()/Full GC и не удерживают
 * крупные объекты в Java Heap: рост идёт в direct/mapped буферах, которые
 * видны через BufferPoolMXBean/DirectBufferStatistics и container-телеметрию.
 * Для каждого шага страницы реально затрагиваются записью, чтобы рост был
 * виден не только по capacity, но и по resident-памяти.</p>
 *
 * <p>Экспериментальные сценарии native-памяти через Foreign Memory API
 * (Arena.ofShared) требуют запуска JVM с -XX:NativeMemoryTracking=summary,
 * иначе события jdk.NativeMemoryUsage* в JFR не генерируются; поэтому в
 * основной набор они не включены.</p>
 */
public final class NativeLeakMech {

    private static final long MIB = 1024L * 1024L;
    private static final int PAGE = 4096;

    private NativeLeakMech() {
    }

    private static void churn(Ctx c) {
        int kib = c.paramI("churnKiB", 24);
        if (kib > 0) {
            byte[] b = new byte[kib * 1024];
            b[0] = (byte) 1;
            Mechanism.hold(b);
        }
    }

    private static void touch(ByteBuffer buffer) {
        int cap = buffer.capacity();
        for (int off = 0; off < cap; off += PAGE) {
            buffer.put(off, (byte) 1);
        }
        if (cap > 0) {
            buffer.put(cap - 1, (byte) 1);
        }
    }

    private static void touch(MappedByteBuffer buffer, long size) {
        for (long off = 0; off < size; off += PAGE) {
            buffer.put((int) off, (byte) 1);
        }
        if (size > 0) {
            buffer.put((int) (size - 1), (byte) 1);
        }
    }

    /** Линейная/ступенчатая/задержанная утечка direct ByteBuffer. */
    public static final class DirectBufferStepLeak implements Mechanism {
        private final List<ByteBuffer> retained = new ArrayList<>();
        private int unitMiB = 2;
        private int periodSec = 30;
        private int delaySec = 0;
        private int maxAllocs = 200;
        private long startNs = -1;
        private long stepsDone = 0;
        private long totalBytes = 0;

        @Override
        public void start(Ctx c) {
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxAllocs = Math.max(1, c.paramI("maxAllocs", maxAllocs));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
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
            while (stepsDone < due && stepsDone < maxAllocs) {
                try {
                    ByteBuffer buf = ByteBuffer.allocateDirect(unitMiB * (int) MIB);
                    touch(buf);
                    retained.add(buf);
                    totalBytes += buf.capacity();
                    stepsDone++;
                } catch (Throwable t) {
                    c.report("native_direct_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "directBuffers", stepsDone,
                    "totalMiB", totalBytes / (double) MIB,
                    "delaySec", delaySec);
        }
    }

    /** Ускоряющаяся утечка direct ByteBuffer: размер шага растёт линейно. */
    public static final class DirectBufferAcceleratedLeak implements Mechanism {
        private final List<ByteBuffer> retained = new ArrayList<>();
        private int baseKiB = 256;
        private int growthKiBPerStep = 48;
        private int periodSec = 30;
        private int delaySec = 0;
        private int maxAllocs = 60;
        private long startNs = -1;
        private long stepsDone = 0;
        private long totalBytes = 0;

        @Override
        public void start(Ctx c) {
            baseKiB = Math.max(1, c.paramI("baseKiB", baseKiB));
            growthKiBPerStep = Math.max(0, c.paramI("growthKiBPerStep", growthKiBPerStep));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxAllocs = Math.max(1, c.paramI("maxAllocs", maxAllocs));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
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
            while (stepsDone < due && stepsDone < maxAllocs) {
                try {
                    long bytes = ((long) baseKiB + (long) growthKiBPerStep * stepsDone) * 1024L;
                    int cap = (int) Math.min(Integer.MAX_VALUE - 8L, Math.max(1L, bytes));
                    ByteBuffer buf = ByteBuffer.allocateDirect(cap);
                    touch(buf);
                    retained.add(buf);
                    totalBytes += buf.capacity();
                    stepsDone++;
                } catch (Throwable t) {
                    c.report("native_direct_accel_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "directBuffers", stepsDone,
                    "totalMiB", totalBytes / (double) MIB,
                    "baseKiB", baseKiB,
                    "growthKiBPerStep", growthKiBPerStep);
        }
    }

    /**
     * Утечка direct ByteBuffer с частичным освобождением: каждый freeEvery-й
     * буфер не удерживается (становится недостижимым для Cleaner), остальные
     * остаются в списке. Net-growth сохраняется.
     */
    public static final class DirectBufferPartialReleaseLeak implements Mechanism {
        private final List<ByteBuffer> retained = new ArrayList<>();
        private int unitMiB = 2;
        private int periodSec = 30;
        private int freeEvery = 4;
        private int delaySec = 0;
        private int maxAllocs = 200;
        private long startNs = -1;
        private long allocIndex = 0;
        private long dropped = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            freeEvery = Math.max(1, c.paramI("freeEvery", freeEvery));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxAllocs = Math.max(1, c.paramI("maxAllocs", maxAllocs));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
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
            while (allocIndex < due && allocIndex < maxAllocs) {
                try {
                    ByteBuffer buf = ByteBuffer.allocateDirect(unitMiB * (int) MIB);
                    touch(buf);
                    allocIndex++;
                    if ((allocIndex % freeEvery) == 0) {
                        dropped++; // ссылка теряется; Cleaner освободит после GC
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
            return Map.of(
                    "allocatedBuffers", allocIndex,
                    "droppedBuffers", dropped,
                    "retainedBuffers", retained.size(),
                    "netMiB", retainedBytes / (double) MIB);
        }
    }

    /** Утечка direct ByteBuffer на каждом запросе (очередь без освобождения). */
    public static final class DirectBufferRequestLeak implements Mechanism {
        private final List<ByteBuffer> retained = new ArrayList<>();
        private int bufferBytes = 2048;
        private int maxBuffers = 200000;
        private long totalBytes = 0;

        @Override
        public void start(Ctx c) {
            bufferBytes = Math.max(1, c.paramI("bufferBytes", bufferBytes));
            maxBuffers = Math.max(1, c.paramI("maxBuffers", maxBuffers));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
            if (retained.size() >= maxBuffers) {
                return;
            }
            try {
                ByteBuffer buf = ByteBuffer.allocateDirect(bufferBytes);
                buf.put(0, (byte) 1);
                retained.add(buf);
                totalBytes += bufferBytes;
            } catch (Throwable t) {
                c.report("native_direct_request_error", 1);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "directBuffers", retained.size(),
                    "totalMiB", totalBytes / (double) MIB,
                    "bufferBytes", bufferBytes);
        }
    }

    /** Утечка MappedByteBuffer: разные регионы файла удерживаются навсегда. */
    public static final class MappedBufferStepLeak implements Mechanism {
        private final List<MappedByteBuffer> retained = new ArrayList<>();
        private int unitMiB = 6;
        private int periodSec = 120;
        private int delaySec = 0;
        private int maxRegions = 16;
        private Path file;
        private long startNs = -1;
        private long regionsDone = 0;

        @Override
        public void start(Ctx c) {
            unitMiB = Math.max(1, c.paramI("unitMiB", unitMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxRegions = Math.max(1, c.paramI("maxRegions", maxRegions));
            try {
                file = Files.createTempFile("leaklab-native-map-", ".bin");
                file.toFile().deleteOnExit();
                try (RandomAccessFile raf = new RandomAccessFile(file.toFile(), "rw")) {
                    raf.setLength((long) unitMiB * MIB * maxRegions);
                }
            } catch (Throwable t) {
                file = null;
                c.report("native_mmap_setup_error", 1);
            }
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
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
                long size = unitMiB * MIB;
                try (FileChannel ch = FileChannel.open(file,
                        StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                    MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE, offset, size);
                    touch(mb, size);
                    retained.add(mb);
                    regionsDone++;
                } catch (Throwable t) {
                    c.report("native_mmap_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "mappedRegions", regionsDone,
                    "totalMiB", regionsDone * unitMiB,
                    "maxRegions", maxRegions);
        }
    }

    /** Benign: фиксированный пул direct-буферов, переиспользуемый запросами. */
    public static final class DirectBufferPoolBenign implements Mechanism {
        private final List<ByteBuffer> pool = new ArrayList<>();
        private int poolSize = 12;
        private int bufferMiB = 1;
        private long requests = 0;

        @Override
        public void start(Ctx c) {
            poolSize = Math.max(1, c.paramI("poolSize", poolSize));
            bufferMiB = Math.max(1, c.paramI("bufferMiB", bufferMiB));
            for (int i = 0; i < poolSize; i++) {
                ByteBuffer b = ByteBuffer.allocateDirect(bufferMiB * (int) MIB);
                b.put(0, (byte) 1);
                pool.add(b);
            }
            Mechanism.hold(pool);
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
            ByteBuffer b = pool.get((int) (requests % pool.size()));
            b.put(0, (byte) (requests & 0x7f));
            requests++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "poolSize", pool.size(),
                    "totalMiB", pool.size() * (double) bufferMiB,
                    "requests", requests);
        }
    }

    /** Benign: короткоживущие direct-буферы без удержания (только churn). */
    public static final class DirectBufferChurnBenign implements Mechanism {
        private int bufferKiB = 24;
        private long allocated = 0;

        @Override
        public void start(Ctx c) {
            bufferKiB = Math.max(1, c.paramI("bufferKiB", bufferKiB));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
            ByteBuffer b = ByteBuffer.allocateDirect(bufferKiB * 1024);
            b.put(0, (byte) 1);
            if (b.get(0) == 42) {
                c.report("unreachable", 1);
            }
            allocated++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "allocatedDirectBuffers", allocated,
                    "bufferKiB", bufferKiB);
        }
    }

    /** Benign: периодический временный mmap, предыдущий регион освобождается. */
    public static final class MappedBufferPeriodicBenign implements Mechanism {
        private int mapMiB = 8;
        private int periodSec = 180;
        private Path file;
        private MappedByteBuffer current;
        private long startNs = -1;
        private long cyclesDone = 0;

        @Override
        public void start(Ctx c) {
            mapMiB = Math.max(1, c.paramI("mapMiB", mapMiB));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            try {
                file = Files.createTempFile("leaklab-native-benign-map-", ".bin");
                file.toFile().deleteOnExit();
                try (RandomAccessFile raf = new RandomAccessFile(file.toFile(), "rw")) {
                    raf.setLength((long) mapMiB * MIB);
                }
            } catch (Throwable t) {
                file = null;
                c.report("native_benign_mmap_setup_error", 1);
            }
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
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
            while (cyclesDone < due) {
                long size = (long) mapMiB * MIB;
                try (FileChannel ch = FileChannel.open(file,
                        StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                    MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE, 0, size);
                    touch(mb, size);
                    current = mb; // предыдущая mapping становится недостижимой
                    cyclesDone++;
                } catch (Throwable t) {
                    c.report("native_benign_mmap_error", 1);
                    return;
                }
            }
            Mechanism.hold(current);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "mappingCycles", cyclesDone,
                    "mapMiB", mapMiB,
                    "periodSec", periodSec);
        }
    }
}
