package apps.a_bullet_straight_to_the_heart_controlling_stake;

import java.lang.ref.SoftReference;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Heap-domain mechanisms for the ABSTH controlling-stake corpus.
 *
 * Leak mechanisms retain strong references without any intended release path
 * and grow slowly during the 1800 s recording window. Benign mechanisms keep
 * an explicit bound or release path (LRU/FIFO, TTL, ring, fixed pool, soft
 * references, periodic clear). Base per-request churn is handled separately by
 * {@link AbsthBaseChurn}.
 */
public final class AbsthHeapMech {

    private AbsthHeapMech() {
    }

    static byte[] payload(int bytes, long seed) {
        int n = Math.max(1, bytes);
        byte[] b = new byte[n];
        b[0] = (byte) (seed ^ (seed >>> 8));
        if (n > 1) {
            b[n - 1] = (byte) (seed * 31L);
        }
        if (n >= 8192) {
            for (int i = 4096; i < n; i += 4096) {
                b[i] = (byte) (seed + i);
            }
        }
        return b;
    }

    static byte[] payloadPages(int bytes, long seed) {
        int n = Math.max(1, bytes);
        byte[] b = new byte[n];
        byte v = (byte) (seed ^ (seed >>> 8));
        for (int i = 0; i < n; i += 4096) {
            b[i] = v;
        }
        b[n - 1] = (byte) (v + 1);
        return b;
    }

    // ------------------------------------------------------------- heap leaks

    /** Simple strongly referenced list; optional delayed start. */
    public static final class ListRetention implements Mechanism {
        private final ArrayList<byte[]> retained = new ArrayList<>();
        private int payloadBytes = 768;
        private int delaySec = 0;
        private int maxEntries = 2_000_000;
        private long startNs = -1;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxEntries = Math.max(1, c.paramI("maxEntries", maxEntries));
        }

        @Override
        public void onRequest(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            seq++;
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec || retained.size() >= maxEntries) {
                return;
            }
            byte[] b = payload(payloadBytes, seq);
            retained.add(b);
            retainedBytes += b.length;
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", retained.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0),
                    "delaySec", delaySec, "payloadBytes", payloadBytes);
        }
    }

    /** HashMap with unique never-reused string keys. */
    public static final class MapUniqueKeyRetention implements Mechanism {
        private final HashMap<String, byte[]> map = new HashMap<>();
        private int payloadBytes = 640;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            String key = "req-" + seq + "-" + Long.toHexString(seq * 0x9E3779B97F4A7C15L);
            byte[] b = payload(payloadBytes, seq);
            map.put(key, b);
            retainedBytes += b.length;
            Mechanism.hold(map);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", map.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }
    }

    /** Versioned snapshots: every version keeps payload, tag and previous pointer. */
    public static final class VersionChainRetention implements Mechanism {
        private final ArrayList<VersionNode> roots = new ArrayList<>();
        private int payloadBytes = 576;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            VersionNode old = roots.isEmpty() ? null : roots.get(roots.size() - 1);
            byte[] b = payload(payloadBytes, seq);
            VersionNode node = new VersionNode(seq, b, old, "v" + seq);
            roots.add(node);
            retainedBytes += b.length;
            Mechanism.hold(roots);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("versions", roots.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }

        private static final class VersionNode {
            final long id;
            final byte[] payload;
            final VersionNode previous;
            final String tag;

            VersionNode(long id, byte[] payload, VersionNode previous, String tag) {
                this.id = id;
                this.payload = payload;
                this.previous = previous;
                this.tag = tag;
            }
        }
    }

    /** Broken LRU: declared capacity is never enforced, every entry stays reachable. */
    public static final class BadLruCacheLeak implements Mechanism {
        private final LinkedHashMap<Long, byte[]> cache =
                new LinkedHashMap<>(1024, 0.75f, true);
        private int payloadBytes = 640;
        private int declaredCapacity = 1024;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
            declaredCapacity = Math.max(1, c.paramI("declaredCapacity", declaredCapacity));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            byte[] b = payload(payloadBytes, seq);
            // BUG (intentional): removeEldestEntry is not overridden and no
            // explicit eviction is performed, so cache grows without a bound.
            cache.put(seq, b);
            retainedBytes += b.length;
            Mechanism.hold(cache);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", cache.size(), "declaredCapacity", declaredCapacity,
                    "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }
    }

    /** Pending futures/callback queue whose payloads never complete. */
    public static final class PendingFutureLeak implements Mechanism {
        private final ArrayList<PendingOp> pending = new ArrayList<>();
        private int payloadBytes = 576;
        private long seq = 0;
        private long retainedBytes = 0;
        private volatile long sink = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            final long id = seq;
            final byte[] p = payload(payloadBytes, id);
            CompletableFuture<byte[]> future = new CompletableFuture<>();
            future.whenComplete((v, err) -> {
                if (v != null) {
                    sink ^= v.length + id;
                }
            });
            Runnable callback = () -> sink += p[0] + id;
            pending.add(new PendingOp(id, future, callback, p));
            retainedBytes += p.length;
            Mechanism.hold(pending);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("pending", pending.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0),
                    "sink", sink);
        }

        private static final class PendingOp {
            final long id;
            final CompletableFuture<byte[]> future;
            final Runnable callback;
            final byte[] request;

            PendingOp(long id, CompletableFuture<byte[]> future, Runnable callback, byte[] request) {
                this.id = id;
                this.future = future;
                this.callback = callback;
                this.request = request;
            }
        }
    }

    /** Archive of diagnostic exceptions and contexts. Stack traces are off to bound overhead. */
    public static final class ExceptionArchiveLeak implements Mechanism {
        private final ArrayList<DiagRecord> archive = new ArrayList<>();
        private int payloadBytes = 640;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            String context = "tenant=" + (seq % 97) + ";op=decode;req=" + seq
                    + ";route=/api/v1/items/" + seq;
            DiagnosticException failure = new DiagnosticException("decode failed: " + seq);
            byte[] p = payload(payloadBytes, seq);
            archive.add(new DiagRecord(seq, failure, context, p));
            retainedBytes += p.length;
            Mechanism.hold(archive);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("archived", archive.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }

        private static final class DiagnosticException extends RuntimeException {
            DiagnosticException(String message) {
                super(message, null, false, false);
            }
        }

        private static final class DiagRecord {
            final long id;
            final Throwable error;
            final String context;
            final byte[] payload;

            DiagRecord(long id, Throwable error, String context, byte[] payload) {
                this.id = id;
                this.error = error;
                this.context = context;
                this.payload = payload;
            }
        }
    }

    /** Per-worker ThreadLocal lists retain long-lived cached payloads. */
    public static final class ThreadLocalRetentionLeak implements Mechanism {
        private final ThreadLocal<ArrayList<byte[]>> local = ThreadLocal.withInitial(ArrayList::new);
        private int payloadBytes = 768;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            byte[] b = payload(payloadBytes, seq);
            local.get().add(b);
            retainedBytes += b.length;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("requests", seq, "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }
    }

    /** Positive net growth with periodic partial release (sawtooth). */
    public static final class SawtoothPartialReleaseLeak implements Mechanism {
        private final ArrayList<byte[]> retained = new ArrayList<>();
        private int payloadBytes = 1024;
        private int periodSec = 300;
        private double releaseFrac = 0.18;
        private long startNs = -1;
        private long lastPeriod = -1;
        private long seq = 0;
        private long dropped = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
            periodSec = Math.max(1, c.paramI("periodSec", periodSec));
            releaseFrac = Math.min(0.9, Math.max(0.0, c.param("releaseFrac", releaseFrac)));
            startNs = -1;
            lastPeriod = -1;
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            seq++;
            retained.add(payload(payloadBytes, seq));
            retainedBytes += payloadBytes;
            Mechanism.hold(retained);
        }

        @Override
        public synchronized void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
                return;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long period = (long) Math.floor(elapsed / periodSec);
            if (lastPeriod < 0) {
                lastPeriod = period;
                return;
            }
            if (period > lastPeriod) {
                lastPeriod = period;
                int drop = (int) Math.floor(retained.size() * releaseFrac);
                drop = Math.min(drop, retained.size());
                if (drop > 0) {
                    retained.subList(0, drop).clear();
                    dropped += drop;
                    retainedBytes = Math.max(0L, retainedBytes - (long) drop * payloadBytes);
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", retained.size(), "dropped", dropped,
                    "retainedMiB", retained.size() * (double) payloadBytes / (1024.0 * 1024.0));
        }
    }

    /** Retains only during bursts (e.g. 120 s every 300 s) with positive net growth. */
    public static final class BurstyRetentionLeak implements Mechanism {
        private final ArrayList<byte[]> retained = new ArrayList<>();
        private int payloadBytes = 1280;
        private int burstSec = 120;
        private int burstPeriodSec = 300;
        private int delaySec = 0;
        private long startNs = -1;
        private long seq = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
            burstSec = Math.max(1, c.paramI("burstSec", burstSec));
            burstPeriodSec = Math.max(burstSec + 1, c.paramI("burstPeriodSec", burstPeriodSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            startNs = -1;
        }

        @Override
        public void onRequest(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                return;
            }
            double phase = (elapsed - delaySec) % burstPeriodSec;
            if (phase < burstSec) {
                seq++;
                retained.add(payload(payloadBytes, seq));
                Mechanism.hold(retained);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("burstEntries", retained.size(),
                    "retainedMiB", retained.size() * (double) payloadBytes / (1024.0 * 1024.0),
                    "burstSec", burstSec, "burstPeriodSec", burstPeriodSec);
        }
    }

    /** Per-request retained size grows linearly with elapsed active time. */
    public static final class AcceleratingRetentionLeak implements Mechanism {
        private final ArrayList<byte[]> retained = new ArrayList<>();
        private int baseBytes = 384;
        private double growthBytesPerSec = 0.5;
        private int maxBytes = 2048;
        private int delaySec = 0;
        private long startNs = -1;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            baseBytes = Math.max(1, c.paramI("baseBytes", baseBytes));
            growthBytesPerSec = Math.max(0.0, c.param("growthBytesPerSec", growthBytesPerSec));
            maxBytes = Math.max(baseBytes, c.paramI("maxBytes", maxBytes));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            startNs = -1;
        }

        @Override
        public void onRequest(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                return;
            }
            seq++;
            int bytes = (int) Math.round(baseBytes + growthBytesPerSec * (elapsed - delaySec));
            bytes = Math.max(1, Math.min(maxBytes, bytes));
            byte[] b = payload(bytes, seq);
            retained.add(b);
            retainedBytes += b.length;
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", retained.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }
    }

    /** Retains a large array (e.g. 256 KiB) every periodSec from the scheduler. */
    public static final class LargeArrayStepLeak implements Mechanism {
        private final ArrayList<byte[]> retained = new ArrayList<>();
        private int unitKiB = 256;
        private int periodSec = 10;
        private int delaySec = 60;
        private int maxSteps = 500;
        private long startNs = -1;
        private long stepsDone = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            unitKiB = Math.max(1, c.paramI("unitKiB", unitKiB));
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
            int produced = 0;
            while (stepsDone < due && stepsDone < maxSteps && produced < 8) {
                byte[] b = payloadPages(unitKiB * 1024, stepsDone);
                retained.add(b);
                retainedBytes += b.length;
                stepsDone++;
                produced++;
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("chunks", stepsDone, "retainedMiB", retainedBytes / (1024.0 * 1024.0),
                    "delaySec", delaySec);
        }
    }

    /** Every Nth request retains a batch of many small (1 KiB) objects. */
    public static final class SmallObjectsBatchLeak implements Mechanism {
        private final ArrayList<SmallRecord> retained = new ArrayList<>();
        private int objectBytes = 1024;
        private int batchSize = 6;
        private int everyNRequests = 12;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            objectBytes = Math.max(1, c.paramI("objectBytes", objectBytes));
            batchSize = Math.max(1, c.paramI("batchSize", batchSize));
            everyNRequests = Math.max(1, c.paramI("everyNRequests", everyNRequests));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            if (seq % everyNRequests != 0) {
                return;
            }
            for (int j = 0; j < batchSize; j++) {
                byte[] b = payload(objectBytes, seq * 31 + j);
                retained.add(new SmallRecord(seq, j, b));
                retainedBytes += b.length;
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("objects", retained.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }

        private static final class SmallRecord {
            final long batch;
            final int index;
            final byte[] data;

            SmallRecord(long batch, int index, byte[] data) {
                this.batch = batch;
                this.index = index;
                this.data = data;
            }
        }
    }

    /** Mixed retention graph: map keyed by generated tenant/request key -> entry with payload, long[] and tag. */
    public static final class MixedKeyMapLeak implements Mechanism {
        private final HashMap<String, MixedEntry> map = new HashMap<>();
        private int payloadBytes = 512;
        private long seq = 0;
        private long retainedBytes = 0;

        @Override
        public void start(Ctx c) {
            payloadBytes = Math.max(1, c.paramI("payloadBytes", payloadBytes));
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            String key = "tenant-" + (seq & 63L) + ":region-" + (seq % 7) + ":req-" + seq;
            byte[] b = payload(payloadBytes, seq);
            long[] stamps = new long[] {seq, seq + 1, seq + 2, seq + 3};
            MixedEntry entry = new MixedEntry(seq, b, stamps, "tag-" + seq);
            map.put(key, entry);
            retainedBytes += b.length;
            Mechanism.hold(map);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", map.size(), "retainedMiB", retainedBytes / (1024.0 * 1024.0));
        }

        private static final class MixedEntry {
            final long id;
            final byte[] payload;
            final long[] timestamps;
            final String tag;

            MixedEntry(long id, byte[] payload, long[] timestamps, String tag) {
                this.id = id;
                this.payload = payload;
                this.timestamps = timestamps;
                this.tag = tag;
            }
        }
    }

    /** Every 300 s retains a complete 8 MiB snapshot (64 x 128 KiB arrays). */
    public static final class PeriodicSnapshotStepLeak implements Mechanism {
        private final ArrayList<byte[]> retained = new ArrayList<>();
        private int snapshotMiB = 8;
        private int everySec = 300;
        private int maxSnapshots = 6;
        private long startNs = -1;
        private long snapshotsDone = 0;

        @Override
        public void start(Ctx c) {
            snapshotMiB = Math.max(1, c.paramI("snapshotMiB", snapshotMiB));
            everySec = Math.max(1, c.paramI("everySec", everySec));
            maxSnapshots = Math.max(1, c.paramI("maxSnapshots", maxSnapshots));
            startNs = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = (long) Math.floor(elapsed / everySec) + 1;
            while (snapshotsDone < due && snapshotsDone < maxSnapshots) {
                int chunks = snapshotMiB * 1024 / 128;
                for (int i = 0; i < chunks; i++) {
                    byte[] b = payloadPages(128 * 1024, snapshotsDone * 1000L + i);
                    retained.add(b);
                }
                snapshotsDone++;
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("snapshots", snapshotsDone, "arrays", retained.size(),
                    "retainedMiB", retained.size() * 128.0 / 1024.0);
        }
    }

    // ----------------------------------------------------------- heap benign

    /** No additional work beyond BaseChurn. */
    public static final class NoRetention implements Mechanism {
        private long requests = 0;

        @Override
        public void onRequest(Ctx c) {
            requests++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("requests", requests);
        }
    }

    /** Short-lived DTO/collection graph; nothing outlives the request. */
    public static final class ShortLivedDtoWork implements Mechanism {
        private long checksum = 0;
        private long seq = 0;

        @Override
        public void onRequest(Ctx c) {
            seq++;
            ArrayList<Map<String, Object>> rows = new ArrayList<>(8);
            for (int i = 0; i < 8; i++) {
                HashMap<String, Object> row = new HashMap<>(4);
                row.put("id", i);
                row.put("seq", seq);
                row.put("payload", payload(512, seq * 17 + i));
                rows.add(row);
            }
            Mechanism.hold(rows);
            checksum += rows.size() + seq;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("requests", seq, "checksum", checksum);
        }
    }

    /** Size-bounded LRU cache (LinkedHashMap accessOrder with removeEldestEntry). */
    public static final class BoundedLinkedCache implements Mechanism {
        private LinkedHashMap<Long, byte[]> cache;
        private int valueBytes = 4096;
        private int capacityItems = 28672;
        private long seq = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            capacityItems = Math.max(1, c.paramI("capacityItems", capacityItems));
            cache = new LinkedHashMap<>(1024, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(Map.Entry<Long, byte[]> eldest) {
                    boolean evict = size() > capacityItems;
                    if (evict) {
                        evicted++;
                    }
                    return evict;
                }
            };
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            cache.put(seq, payload(valueBytes, seq));
            Mechanism.hold(cache);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", cache == null ? 0 : cache.size(), "capacityItems", capacityItems,
                    "evicted", evicted, "retainedMiB", cache == null ? 0.0 : cache.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Bounded FIFO ring of buffers with explicit eviction. */
    public static final class BoundedRing implements Mechanism {
        private final ArrayDeque<byte[]> ring = new ArrayDeque<>();
        private int valueBytes = 16384;
        private int maxEntries = 5120;
        private long seq = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxEntries = Math.max(1, c.paramI("maxEntries", maxEntries));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            ring.addLast(payload(valueBytes, seq));
            if (ring.size() > maxEntries) {
                ring.pollFirst();
                evicted++;
            }
            Mechanism.hold(ring);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", ring.size(), "evicted", evicted,
                    "retainedMiB", ring.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Fills a fixed byte budget, then accepts no more allocations (plateau). */
    public static final class BoundedFill implements Mechanism {
        private final ArrayList<byte[]> data = new ArrayList<>();
        private int valueBytes = 8192;
        private long maxBytes = 136L * 1024 * 1024;
        private long totalBytes = 0;
        private long seq = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxBytes = (long) Math.max(1.0, c.param("maxMiB", 136.0)) * 1024L * 1024L;
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            if (totalBytes + valueBytes <= maxBytes) {
                seq++;
                data.add(payload(valueBytes, seq));
                totalBytes += valueBytes;
            }
            Mechanism.hold(data);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", data.size(), "retainedMiB", totalBytes / (1024.0 * 1024.0),
                    "maxMiB", maxBytes / (1024.0 * 1024.0));
        }
    }

    /** Bounded ring of SoftReference values; GC can clear referents under pressure. */
    public static final class SoftReferenceCache implements Mechanism {
        private final ArrayDeque<SoftReference<byte[]>> refs = new ArrayDeque<>();
        private int valueBytes = 16384;
        private int maxEntries = 6000;
        private long seq = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxEntries = Math.max(1, c.paramI("maxEntries", maxEntries));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            refs.addLast(new SoftReference<>(payload(valueBytes, seq)));
            while (refs.size() > maxEntries) {
                refs.pollFirst();
            }
            Mechanism.hold(refs);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            long alive = 0;
            for (SoftReference<byte[]> r : refs) {
                if (r.get() != null) {
                    alive++;
                }
            }
            return Map.of("entries", refs.size(), "alive", alive, "maxEntries", maxEntries);
        }
    }

    /** Load transient cycles: fill bounded budget, hold, fully clear, repeat. */
    public static final class TransientCycles implements Mechanism {
        private final ArrayList<byte[]> data = new ArrayList<>();
        private int valueBytes = 8192;
        private long maxBytes = 128L * 1024 * 1024;
        private int cyclePeriodSec = 900;
        private int fillSec = 300;
        private int holdSec = 150;
        private long startNs = -1;
        private long lastClearedCycle = -1;
        private long totalBytes = 0;
        private long seq = 0;
        private long clearedCycles = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxBytes = (long) Math.max(1.0, c.param("maxMiB", 128.0)) * 1024L * 1024L;
            cyclePeriodSec = Math.max(60, c.paramI("cyclePeriodSec", cyclePeriodSec));
            fillSec = Math.max(1, c.paramI("fillSec", fillSec));
            holdSec = Math.max(0, c.paramI("holdSec", holdSec));
            startNs = -1;
            lastClearedCycle = -1;
        }

        private void clearIfNeeded(long now) {
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long cycle = (long) Math.floor(elapsed / cyclePeriodSec);
            double phase = elapsed - cycle * (double) cyclePeriodSec;
            if (cycle != lastClearedCycle && phase >= fillSec + holdSec) {
                lastClearedCycle = cycle;
                if (!data.isEmpty()) {
                    data.clear();
                    totalBytes = 0;
                    clearedCycles++;
                }
            }
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            long now = System.nanoTime();
            clearIfNeeded(now);
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long cycle = (long) Math.floor(elapsed / cyclePeriodSec);
            double phase = elapsed - cycle * (double) cyclePeriodSec;
            if (phase < fillSec && totalBytes + valueBytes <= maxBytes) {
                seq++;
                data.add(payload(valueBytes, seq));
                totalBytes += valueBytes;
            }
            Mechanism.hold(data);
        }

        @Override
        public synchronized void step(Ctx c) {
            clearIfNeeded(System.nanoTime());
            Mechanism.hold(data);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", data.size(), "retainedMiB", totalBytes / (1024.0 * 1024.0),
                    "clearedCycles", clearedCycles);
        }
    }

    /** Bounded TTL cache with insertion-order eviction and periodic expiry cleanup. */
    public static final class TtlCacheBenign implements Mechanism {
        private final LinkedHashMap<Long, TtlValue> cache = new LinkedHashMap<>();
        private int valueBytes = 4096;
        private int capItems = 22528;
        private int ttlSec = 300;
        private long seq = 0;
        private long expired = 0;
        private long lastCleanupMs = -1;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            capItems = Math.max(1, c.paramI("capItems", capItems));
            ttlSec = Math.max(1, c.paramI("ttlSec", ttlSec));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            long now = c.now();
            seq++;
            cache.put(seq, new TtlValue(payload(valueBytes, seq), now + ttlSec * 1000L));
            while (cache.size() > capItems) {
                Iterator<Map.Entry<Long, TtlValue>> it = cache.entrySet().iterator();
                if (!it.hasNext()) {
                    break;
                }
                it.next();
                it.remove();
            }
            Mechanism.hold(cache);
        }

        @Override
        public synchronized void step(Ctx c) {
            long now = c.now();
            if (lastCleanupMs < 0) {
                lastCleanupMs = now;
                return;
            }
            if (now - lastCleanupMs < 1000L) {
                return;
            }
            lastCleanupMs = now;
            Iterator<Map.Entry<Long, TtlValue>> it = cache.entrySet().iterator();
            while (it.hasNext()) {
                TtlValue v = it.next().getValue();
                if (v.expiresAt < now) {
                    it.remove();
                    expired++;
                }
            }
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", cache.size(), "capItems", capItems, "ttlSec", ttlSec,
                    "expired", expired, "retainedMiB", cache.size() * (double) valueBytes / (1024.0 * 1024.0));
        }

        private static final class TtlValue {
            final byte[] value;
            final long expiresAt;

            TtlValue(byte[] value, long expiresAt) {
                this.value = value;
                this.expiresAt = expiresAt;
            }
        }
    }

    /** Scheduler-driven bounded warm-up: adds a fixed chunk every interval until cap. */
    public static final class BoundedWarmupStep implements Mechanism {
        private final ArrayList<byte[]> chunks = new ArrayList<>();
        private int chunkKiB = 256;
        private int intervalMs = 1000;
        private int maxMiB = 96;
        private long startNs = -1;
        private long added = 0;
        private long maxChunks = 384;

        @Override
        public void start(Ctx c) {
            chunkKiB = Math.max(1, c.paramI("chunkKiB", chunkKiB));
            intervalMs = Math.max(100, c.paramI("intervalMs", intervalMs));
            maxMiB = Math.max(1, c.paramI("maxMiB", maxMiB));
            maxChunks = Math.max(1L, (long) maxMiB * 1024L / chunkKiB);
            startNs = -1;
        }

        @Override
        public void step(Ctx c) {
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            long elapsedMs = (now - startNs) / 1_000_000L;
            long due = Math.min(maxChunks, elapsedMs / intervalMs + 1);
            while (added < due) {
                chunks.add(payloadPages(chunkKiB * 1024, added));
                added++;
            }
            Mechanism.hold(chunks);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("chunks", added, "maxChunks", maxChunks,
                    "retainedMiB", chunks.size() * (double) chunkKiB / 1024.0);
        }
    }

    /** Fixed reusable pool allocated once at JVM start (before idle), no per-request retention. */
    public static final class FixedPoolReuse implements Mechanism {
        private byte[][] pool;
        private int poolCount = 80;
        private int chunkMiB = 1;
        private long seq = 0;

        @Override
        public void start(Ctx c) {
            poolCount = Math.max(1, c.paramI("poolCount", poolCount));
            chunkMiB = Math.max(1, c.paramI("chunkMiB", chunkMiB));
            pool = new byte[poolCount][];
            for (int i = 0; i < poolCount; i++) {
                pool[i] = payloadPages(chunkMiB * 1024 * 1024, i + 1L);
            }
            Mechanism.hold(pool);
        }

        @Override
        public void onRequest(Ctx c) {
            seq++;
            if (pool == null || pool.length == 0) {
                return;
            }
            byte[] b = pool[(int) (seq % pool.length)];
            int pos = (int) ((seq * 8191L) % b.length);
            b[pos] = (byte) (seq & 0x7f);
            Mechanism.hold(pool);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("poolCount", poolCount, "chunkMiB", chunkMiB,
                    "poolMiB", (double) poolCount * chunkMiB, "requests", seq);
        }
    }

    /** Cyclic-key bounded map: each key is replaced by the next payload, keeping size bounded. */
    public static final class BoundedCyclicMap implements Mechanism {
        private final LinkedHashMap<Long, byte[]> cache = new LinkedHashMap<>();
        private int capItems = 16384;
        private int valueBytes = 4096;
        private long seq = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            capItems = Math.max(1, c.paramI("capItems", capItems));
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            cache.put(seq % capItems, payload(valueBytes, seq));
            if (cache.size() > capItems) {
                Iterator<Map.Entry<Long, byte[]>> it = cache.entrySet().iterator();
                if (it.hasNext()) {
                    it.next();
                    it.remove();
                    evicted++;
                }
            }
            Mechanism.hold(cache);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", cache.size(), "capItems", capItems, "evicted", evicted,
                    "retainedMiB", cache.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Sliding batch accumulator flushed every flushIntervalSec by scheduler/request path. */
    public static final class WindowedBatchFlush implements Mechanism {
        private final ArrayList<byte[]> batch = new ArrayList<>();
        private int valueBytes = 4096;
        private int flushIntervalSec = 60;
        private long seq = 0;
        private long flushes = 0;
        private long lastFlushMs = -1;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            flushIntervalSec = Math.max(1, c.paramI("flushIntervalSec", flushIntervalSec));
            lastFlushMs = -1;
        }

        private void flushIfDue(long now) {
            if (lastFlushMs < 0) {
                lastFlushMs = now;
                return;
            }
            if (now - lastFlushMs >= flushIntervalSec * 1000L) {
                batch.clear();
                lastFlushMs = now;
                flushes++;
            }
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            long now = c.now();
            flushIfDue(now);
            seq++;
            batch.add(payload(valueBytes, seq));
            Mechanism.hold(batch);
        }

        @Override
        public synchronized void step(Ctx c) {
            flushIfDue(c.now());
            Mechanism.hold(batch);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", batch.size(), "flushes", flushes,
                    "retainedMiB", batch.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Bounded slab that drops its oldest quarter whenever it reaches maxItems (sawtooth). */
    public static final class HalfReleaseSlab implements Mechanism {
        private final ArrayList<byte[]> data = new ArrayList<>();
        private int valueBytes = 4096;
        private int maxItems = 24576;
        private double releaseFraction = 0.25;
        private long seq = 0;
        private long released = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxItems = Math.max(4, c.paramI("maxItems", maxItems));
            releaseFraction = Math.min(0.9, Math.max(0.05, c.param("releaseFraction", releaseFraction)));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            data.add(payload(valueBytes, seq));
            if (data.size() >= maxItems) {
                int drop = Math.max(1, (int) Math.floor(data.size() * releaseFraction));
                drop = Math.min(drop, data.size());
                data.subList(0, drop).clear();
                released += drop;
            }
            Mechanism.hold(data);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", data.size(), "released", released,
                    "retainedMiB", data.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Fixed slab (allocated once at start) plus a bounded evicting ring of chunks. */
    public static final class FixedSlabPlusRing implements Mechanism {
        private byte[][] slab;
        private final ArrayDeque<byte[]> ring = new ArrayDeque<>();
        private int slabChunks = 8;
        private int slabChunkMiB = 8;
        private int ringValueBytes = 16384;
        private int ringMaxEntries = 3072;
        private long seq = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            slabChunks = Math.max(1, c.paramI("slabChunks", slabChunks));
            slabChunkMiB = Math.max(1, c.paramI("slabChunkMiB", slabChunkMiB));
            ringValueBytes = Math.max(1, c.paramI("ringValueBytes", ringValueBytes));
            ringMaxEntries = Math.max(1, c.paramI("ringMaxEntries", ringMaxEntries));
            slab = new byte[slabChunks][];
            for (int i = 0; i < slabChunks; i++) {
                slab[i] = payloadPages(slabChunkMiB * 1024 * 1024, i + 3L);
            }
            Mechanism.hold(slab);
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (slab != null && slab.length > 0) {
                byte[] s = slab[(int) (seq % slab.length)];
                s[(int) ((seq * 4093L) % s.length)] = (byte) (seq & 0x7f);
            }
            ring.addLast(payload(ringValueBytes, seq));
            if (ring.size() > ringMaxEntries) {
                ring.pollFirst();
                evicted++;
            }
            Mechanism.hold(slab);
            Mechanism.hold(ring);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("slabMiB", (double) slabChunks * slabChunkMiB,
                    "ringEntries", ring.size(), "evicted", evicted,
                    "ringMiB", ring.size() * (double) ringValueBytes / (1024.0 * 1024.0));
        }
    }
}
