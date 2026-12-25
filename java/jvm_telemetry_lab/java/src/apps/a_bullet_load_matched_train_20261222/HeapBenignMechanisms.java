package apps.a_bullet_load_matched_train_20261222;

import java.lang.ref.SoftReference;
import java.lang.ref.WeakReference;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.PriorityQueue;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * 25 bounded / benign heap mechanisms for the load-matched training corpus.
 * Every mechanism has a hard capacity/TTL/release policy and a bounded peak.
 */
public final class HeapBenignMechanisms {

    private HeapBenignMechanisms() {
    }

    private static final long MIB = 1024L * 1024L;

    public static final class BoundedLruCache implements Mechanism {
        private int maxEntries = 24576;
        private int valueBytes = 2048;
        private int keySpace = 98304;
        private long seq;
        private long missAllocs;
        private final LinkedHashMap<String, byte[]> cache = new LinkedHashMap<>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<String, byte[]> eldest) {
                return size() > maxEntries;
            }
        };

        @Override
        public void start(Ctx c) {
            maxEntries = Math.max(1, c.paramI("maxEntries", 24576));
            valueBytes = Math.max(1, c.paramI("valueBytes", 2048));
            keySpace = Math.max(1, c.paramI("keySpace", maxEntries * 4));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                String key = "k" + Pacing.index(seq++, keySpace);
                byte[] v = cache.get(key);
                if (v == null) {
                    v = new byte[valueBytes];
                    v[0] = (byte) seq;
                    cache.put(key, v);
                    missAllocs++;
                }
                Mechanism.hold(v.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", cache.size(), "maxEntries", maxEntries, "missAllocs", missAllocs);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                cache.clear();
            }
        }
    }

    public static final class BoundedFifoRing implements Mechanism {
        private final ArrayDeque<byte[]> ring = new ArrayDeque<>();
        private int maxEntries = 12288;
        private int valueBytes = 2048;
        private long seq;

        @Override
        public void start(Ctx c) {
            maxEntries = Math.max(1, c.paramI("maxEntries", 12288));
            valueBytes = Math.max(1, c.paramI("valueBytes", 2048));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                byte[] v = new byte[valueBytes];
                v[0] = (byte) (++seq);
                ring.addLast(v);
                while (ring.size() > maxEntries) {
                    ring.pollFirst();
                }
                Mechanism.hold(v.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", ring.size(), "maxEntries", maxEntries);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                ring.clear();
            }
        }
    }

    public static final class FixedBufferPool implements Mechanism {
        private final ArrayDeque<byte[]> pool = new ArrayDeque<>();
        private Pacing pacing;
        private int chunkBytes = 1048576;
        private long allocated;
        private long errors;

        @Override
        public void start(Ctx c) {
            chunkBytes = Math.max(1, c.paramI("chunkBytes", 1048576));
            long target = (long) (c.param("poolMiB", 52.0) * MIB);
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
                        byte[] b = new byte[n];
                        b[0] = 1;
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
                    byte[] b = pool.pollFirst();
                    b[0] = (byte) (b[0] + 1);
                    Mechanism.hold(b[0]);
                    pool.addLast(b);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", pool.size(), "allocatedBytes", allocated, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                pool.clear();
            }
        }
    }

    public static final class BoundedTtlCache implements Mechanism {
        private static final class Entry {
            final byte[] value;
            final long expiresAtMs;

            Entry(byte[] value, long expiresAtMs) {
                this.value = value;
                this.expiresAtMs = expiresAtMs;
            }
        }

        private final HashMap<Long, Entry> map = new HashMap<>();
        private int valueBytes = 1024;
        private int maxEntries = 4096;
        private long ttlMs = 450_000L;
        private long seq;
        private long skipped;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", 1024));
            maxEntries = Math.max(1, c.paramI("maxEntries", 4096));
            ttlMs = Math.max(1L, (long) (c.param("ttlSec", 450.0) * 1000.0));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (map.size() >= maxEntries) {
                    skipped++;
                    Mechanism.hold(skipped);
                    return;
                }
                long key = seq++;
                byte[] v = new byte[valueBytes];
                v[0] = (byte) key;
                map.put(key, new Entry(v, c.now() + ttlMs));
                Mechanism.hold(v.length);
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                long now = c.now();
                map.entrySet().removeIf(e -> e.getValue().expiresAtMs <= now);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", map.size(), "maxEntries", maxEntries, "skipped", skipped);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                map.clear();
            }
        }
    }

    public static final class BoundedWarmupCache implements Mechanism {
        private final HashMap<Integer, byte[]> cache = new HashMap<>();
        private Pacing pacing;
        private int valueBytes = 4096;
        private int maxEntries = 13824;
        private int nextKey;
        private long touches;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", 4096));
            maxEntries = Math.max(1, c.paramI("maxEntries", 13824));
            long target = (long) (c.param("plateauMiB", 54.0) * MIB);
            pacing = new Pacing(c, target, valueBytes, valueBytes);
            nextKey = 0;
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                if (n > 0 && cache.size() < maxEntries) {
                    byte[] v = new byte[n];
                    v[0] = (byte) nextKey;
                    cache.put(nextKey, v);
                    nextKey++;
                    Mechanism.hold(v.length);
                } else if (!cache.isEmpty()) {
                    byte[] v = cache.get(Pacing.index(nextKey++, cache.size()));
                    if (v != null) {
                        Mechanism.hold(v.length);
                    }
                    touches++;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", cache.size(), "maxEntries", maxEntries,
                        "allocatedBytes", pacing == null ? 0L : pacing.allocated(), "touches", touches);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                cache.clear();
            }
        }
    }

    public static final class DelayedWarmupPlateau implements Mechanism {
        private final HashMap<Integer, byte[]> cache = new HashMap<>();
        private Pacing pacing;
        private int valueBytes = 8192;
        private int maxEntries = 5760;
        private int nextKey;
        private long seq;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", 8192));
            maxEntries = Math.max(1, c.paramI("maxEntries", 5760));
            long target = (long) (c.param("plateauMiB", 45.0) * MIB);
            pacing = new Pacing(c, target, valueBytes, valueBytes);
            nextKey = 0;
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                if (n > 0 && cache.size() < maxEntries) {
                    byte[] v = new byte[n];
                    v[0] = (byte) nextKey;
                    cache.put(nextKey, v);
                    nextKey++;
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!cache.isEmpty()) {
                    byte[] v = cache.get(Pacing.index(seq++, cache.size()));
                    if (v != null) {
                        Mechanism.hold(v.length);
                    }
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", cache.size(), "maxEntries", maxEntries,
                        "allocatedBytes", pacing == null ? 0L : pacing.allocated());
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                cache.clear();
            }
        }
    }

    public static final class TempSpikeRelease implements Mechanism {
        private final ArrayList<byte[]> held = new ArrayList<>();
        private long startNs = -1L;
        private long cycleIndex = -1L;
        private long allocatedInCycle;
        private long cycles;
        private double spikeMiB = 40.0;
        private double holdSec = 90.0;
        private double periodSec = 450.0;
        private int chunkBytes = 524288;

        @Override
        public void start(Ctx c) {
            spikeMiB = c.param("spikeMiB", 40.0);
            holdSec = c.param("holdSec", 90.0);
            periodSec = c.param("periodSec", 450.0);
            chunkBytes = Math.max(1, c.paramI("chunkBytes", 524288));
        }

        private long activate() {
            if (startNs < 0L) {
                startNs = System.nanoTime();
            }
            return Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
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
                    held.clear();
                    allocatedInCycle = 0L;
                }
                long target = (long) (spikeMiB * MIB);
                if (phase < holdMs) {
                    if (allocatedInCycle < target) {
                        int n = (int) Math.min((long) chunkBytes, target - allocatedInCycle);
                        byte[] b = new byte[n];
                        b[0] = (byte) cyc;
                        held.add(b);
                        allocatedInCycle += n;
                    }
                } else if (!held.isEmpty()) {
                    held.clear();
                    allocatedInCycle = 0L;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("heldBytes", allocatedInCycle, "heldChunks", held.size(), "cycles", cycles);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                held.clear();
                allocatedInCycle = 0L;
            }
        }
    }

    public static final class WorkingSetAlternating implements Mechanism {
        private final ArrayList<byte[]> held = new ArrayList<>();
        private long startNs = -1L;
        private long cycleIndex = -1L;
        private long allocatedInCycle;
        private long cycles;
        private double workingMiB = 32.0;
        private double holdSec = 160.0;
        private double releaseSec = 140.0;
        private int chunkBytes = 524288;

        @Override
        public void start(Ctx c) {
            workingMiB = c.param("workingMiB", 32.0);
            holdSec = c.param("holdSec", 160.0);
            releaseSec = c.param("releaseSec", 140.0);
            chunkBytes = Math.max(1, c.paramI("chunkBytes", 524288));
        }

        private long activate() {
            if (startNs < 0L) {
                startNs = System.nanoTime();
            }
            return Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                long el = activate();
                long periodMs = Math.max(1L, (long) Math.round((holdSec + releaseSec) * 1000.0));
                long holdMs = Math.min(periodMs, Math.max(1L, (long) Math.round(holdSec * 1000.0)));
                long cyc = el / periodMs;
                long phase = el % periodMs;
                if (cyc != cycleIndex) {
                    if (cycleIndex >= 0L) {
                        cycles++;
                    }
                    cycleIndex = cyc;
                    held.clear();
                    allocatedInCycle = 0L;
                }
                long target = (long) (workingMiB * MIB);
                if (phase < holdMs) {
                    if (allocatedInCycle < target) {
                        int n = (int) Math.min((long) chunkBytes, target - allocatedInCycle);
                        byte[] b = new byte[n];
                        b[0] = (byte) cyc;
                        held.add(b);
                        allocatedInCycle += n;
                    }
                } else if (!held.isEmpty()) {
                    held.clear();
                    allocatedInCycle = 0L;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("heldBytes", allocatedInCycle, "heldChunks", held.size(), "cycles", cycles);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                held.clear();
                allocatedInCycle = 0L;
            }
        }
    }

    public static final class BatchBufferClear implements Mechanism {
        private final ArrayList<byte[]> batch = new ArrayList<>();
        private int itemBytes = 1024;
        private int batchItems = 24576;
        private long seq;
        private long clears;

        @Override
        public void start(Ctx c) {
            itemBytes = Math.max(1, c.paramI("itemBytes", 1024));
            batchItems = Math.max(1, c.paramI("batchItems", 24576));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                byte[] item = new byte[itemBytes];
                item[0] = (byte) (++seq);
                batch.add(item);
                if (batch.size() >= batchItems) {
                    batch.clear();
                    clears++;
                }
                Mechanism.hold(item.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", batch.size(), "batchItems", batchItems, "clears", clears);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                batch.clear();
            }
        }
    }

    public static final class StreamingChunkProcessor implements Mechanism {
        private int chunksPerRequest = 2;
        private int chunkBytes = 1024;
        private volatile long processed;
        private volatile long sink;

        @Override
        public void start(Ctx c) {
            chunksPerRequest = Math.max(1, c.paramI("chunksPerRequest", 2));
            chunkBytes = Math.max(1, c.paramI("chunkKiB", 1) * 1024);
        }

        @Override
        public void onRequest(Ctx c) {
            long h = 0L;
            for (int i = 0; i < chunksPerRequest; i++) {
                byte[] chunk = new byte[chunkBytes];
                chunk[0] = (byte) i;
                chunk[chunkBytes - 1] = (byte) (i + 1);
                h += System.identityHashCode(chunk) ^ chunk[0] ^ chunk[chunkBytes - 1];
            }
            sink = h;
            processed++;
            Mechanism.hold(h);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("processed", processed, "sink", sink);
        }
    }

    public static final class SoftRefBoundedCache implements Mechanism {
        private final HashMap<Long, SoftReference<byte[]>> cache = new HashMap<>();
        private int valueBytes = 2048;
        private int maxEntries = 20480;
        private long seq;
        private long allocs;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", 2048));
            maxEntries = Math.max(1, c.paramI("maxEntries", 20480));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                long key = Pacing.index(seq++, maxEntries);
                SoftReference<byte[]> ref = cache.get(key);
                byte[] v = ref == null ? null : ref.get();
                if (v == null) {
                    v = new byte[valueBytes];
                    v[0] = (byte) key;
                    cache.put(key, new SoftReference<>(v));
                    allocs++;
                }
                Mechanism.hold(v.length);
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                cache.entrySet().removeIf(e -> e.getValue().get() == null);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", cache.size(), "maxEntries", maxEntries, "allocs", allocs);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                cache.clear();
            }
        }
    }

    public static final class WeakRefTracker implements Mechanism {
        private final ArrayDeque<WeakReference<byte[]>> refs = new ArrayDeque<>();
        private int maxRefs = 4096;
        private int valueBytes = 1024;
        private long seq;

        @Override
        public void start(Ctx c) {
            maxRefs = Math.max(1, c.paramI("maxRefs", 4096));
            valueBytes = Math.max(1, c.paramI("valueBytes", 1024));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                byte[] v = new byte[valueBytes];
                v[0] = (byte) (++seq);
                refs.addLast(new WeakReference<>(v));
                while (refs.size() > maxRefs) {
                    refs.pollFirst();
                }
                Mechanism.hold(v.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("refs", refs.size(), "maxRefs", maxRefs);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                refs.clear();
            }
        }
    }

    public static final class ThreadLocalScratchRemoved implements Mechanism {
        private static final ThreadLocal<byte[]> TL = new ThreadLocal<>();
        private int scratchBytes = 2048;
        private volatile long processed;

        @Override
        public void start(Ctx c) {
            scratchBytes = Math.max(1, c.paramI("scratchBytes", 2048));
        }

        @Override
        public void onRequest(Ctx c) {
            byte[] b = new byte[scratchBytes];
            b[0] = (byte) 1;
            TL.set(b);
            try {
                byte[] cur = TL.get();
                Mechanism.hold(cur == null ? 0 : cur.length);
            } finally {
                TL.remove();
            }
            processed++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("processed", processed, "threadLocalClean", TL.get() == null);
        }
    }

    public static final class BoundedMetricsRegistry implements Mechanism {
        private long[][] counters;
        private int cardinality = 128;
        private long seq;

        @Override
        public void start(Ctx c) {
            cardinality = Math.max(1, c.paramI("cardinality", 128));
            counters = new long[cardinality][1];
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (counters == null) {
                    return;
                }
                counters[Pacing.index(seq++, counters.length)][0]++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                long total = 0L;
                if (counters != null) {
                    for (long[] cell : counters) {
                        total += cell[0];
                    }
                }
                return Map.of("series", cardinality, "totalUpdates", total);
            }
        }
    }

    public static final class IdempotencyTtlCache implements Mechanism {
        private static final class Entry {
            final byte[] value;
            final long expiresAtMs;

            Entry(byte[] value, long expiresAtMs) {
                this.value = value;
                this.expiresAtMs = expiresAtMs;
            }
        }

        private final HashMap<Long, Entry> map = new HashMap<>();
        private int valueBytes = 512;
        private int maxEntries = 4096;
        private long ttlMs = 600_000L;
        private long seq;
        private long skipped;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", 512));
            maxEntries = Math.max(1, c.paramI("maxEntries", 4096));
            ttlMs = Math.max(1L, (long) (c.param("ttlSec", 600.0) * 1000.0));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (map.size() >= maxEntries) {
                    skipped++;
                    Mechanism.hold(skipped);
                    return;
                }
                long key = seq++;
                byte[] v = new byte[valueBytes];
                v[0] = (byte) key;
                map.put(key, new Entry(v, c.now() + ttlMs));
                Mechanism.hold(v.length);
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                long now = c.now();
                map.entrySet().removeIf(e -> e.getValue().expiresAtMs <= now);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", map.size(), "maxEntries", maxEntries, "skipped", skipped);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                map.clear();
            }
        }
    }

    public static final class ReportBuilderRelease implements Mechanism {
        private int reportBytes = 2048;
        private volatile long lastLength;
        private volatile long processed;

        @Override
        public void start(Ctx c) {
            reportBytes = Math.max(1, c.paramI("reportBytes", 2048));
        }

        @Override
        public void onRequest(Ctx c) {
            StringBuilder sb = new StringBuilder(reportBytes + 16);
            for (int i = 0; i < reportBytes; i++) {
                sb.append('r');
            }
            lastLength = sb.length();
            processed++;
            Mechanism.hold(lastLength);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("processed", processed, "lastLength", lastLength);
        }
    }

    public static final class BoundedSessionLru implements Mechanism {
        private int maxSessions = 24576;
        private int attrsPerSession = 2;
        private int attrBytes = 1024;
        private int keySpace = 98304;
        private long seq;
        private long missAllocs;
        private final LinkedHashMap<String, byte[][]> cache = new LinkedHashMap<>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<String, byte[][]> eldest) {
                return size() > maxSessions;
            }
        };

        @Override
        public void start(Ctx c) {
            maxSessions = Math.max(1, c.paramI("maxSessions", 24576));
            attrsPerSession = Math.max(1, c.paramI("attrsPerSession", 2));
            attrBytes = Math.max(1, c.paramI("attrBytes", 1024));
            keySpace = Math.max(1, c.paramI("keySpace", maxSessions * 4));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                String key = "s" + Pacing.index(seq++, keySpace);
                byte[][] sess = cache.get(key);
                if (sess == null) {
                    sess = new byte[attrsPerSession][];
                    for (int i = 0; i < attrsPerSession; i++) {
                        byte[] a = new byte[attrBytes];
                        a[0] = (byte) (i + 1);
                        sess[i] = a;
                    }
                    cache.put(key, sess);
                    missAllocs++;
                }
                Mechanism.hold(sess.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", cache.size(), "maxSessions", maxSessions, "missAllocs", missAllocs);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                cache.clear();
            }
        }
    }

    public static final class ObjectGraphEphemeral implements Mechanism {
        private static final class Node {
            byte[] data;
            Node left;
            Node right;
        }

        private int nodes = 16;
        private int nodeBytes = 96;
        private volatile long processed;

        @Override
        public void start(Ctx c) {
            nodes = Math.max(1, c.paramI("nodes", 16));
            nodeBytes = Math.max(1, c.paramI("nodeBytes", 96));
        }

        @Override
        public void onRequest(Ctx c) {
            Node[] all = new Node[nodes];
            long h = 0L;
            for (int i = 0; i < nodes; i++) {
                Node nd = new Node();
                nd.data = new byte[nodeBytes];
                nd.data[0] = (byte) i;
                if (i > 0) {
                    Node parent = all[(i - 1) / 2];
                    if ((i & 1) == 1) {
                        parent.left = nd;
                    } else {
                        parent.right = nd;
                    }
                }
                all[i] = nd;
                h += System.identityHashCode(nd.data) ^ nd.data[0];
            }
            processed++;
            Mechanism.hold(h);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("processed", processed, "nodes", nodes, "nodeBytes", nodeBytes);
        }
    }

    public static final class PagedRingBuffer implements Mechanism {
        private final ArrayList<byte[]> pages = new ArrayList<>();
        private Pacing pacing;
        private int pageBytes = 1048576;
        private long allocated;
        private long errors;
        private int rotate;
        private long seq;

        @Override
        public void start(Ctx c) {
            pageBytes = Math.max(1, c.paramI("pageBytes", 1048576));
            long target = (long) (c.param("ringMiB", 56.0) * MIB);
            pacing = new Pacing(c, target, pageBytes, pageBytes);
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
                        byte[] p = new byte[n];
                        p[0] = (byte) (pages.size() + 1);
                        pages.add(p);
                        allocated += n;
                    } catch (Throwable t) {
                        errors++;
                    }
                } else if (!pages.isEmpty()) {
                    byte[] p = pages.get(rotate++ % pages.size());
                    p[0] = (byte) (p[0] + 1);
                    Mechanism.hold(p.length);
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!pages.isEmpty()) {
                    byte[] p = pages.get(Pacing.index(seq++, pages.size()));
                    p[0] = (byte) (p[0] + 1);
                    Mechanism.hold(p.length);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("pages", pages.size(), "allocatedBytes", allocated, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                pages.clear();
            }
        }
    }

    public static final class BoundedPriorityQueue implements Mechanism {
        private PriorityQueue<byte[]> pq = new PriorityQueue<>((byte[] a, byte[] b) -> Integer.compare(a.length, b.length));
        private int maxEntries = 12288;
        private int valueBytes = 2048;
        private long seq;

        @Override
        public void start(Ctx c) {
            maxEntries = Math.max(1, c.paramI("maxEntries", 12288));
            valueBytes = Math.max(1, c.paramI("valueBytes", 2048));
            pq = new PriorityQueue<>(Math.min(maxEntries, 1024) + 1, (byte[] a, byte[] b) -> Integer.compare(a.length, b.length));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                byte[] v = new byte[valueBytes];
                v[0] = (byte) (++seq);
                if (pq.size() >= maxEntries) {
                    pq.poll();
                }
                pq.offer(v);
                Mechanism.hold(v.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", pq.size(), "maxEntries", maxEntries);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                pq.clear();
            }
        }
    }

    public static final class StartupSlabWarmup implements Mechanism {
        private final ArrayList<byte[]> slabs = new ArrayList<>();
        private Pacing pacing;
        private int slabBytes = 1048576;
        private long allocated;
        private long errors;
        private long seq;

        @Override
        public void start(Ctx c) {
            slabBytes = Math.max(1, c.paramI("slabBytes", 1048576));
            long target = (long) (c.param("slabMiB", 48.0) * MIB);
            pacing = new Pacing(c, target, slabBytes, slabBytes);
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
                        byte[] b = new byte[n];
                        b[0] = (byte) (slabs.size() + 1);
                        b[n - 1] = (byte) 3;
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
                    byte[] b = slabs.get(Pacing.index(seq++, slabs.size()));
                    b[0] = (byte) (b[0] + 1);
                    Mechanism.hold(b[0]);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("slabs", slabs.size(), "allocatedBytes", allocated, "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                slabs.clear();
            }
        }
    }

    public static final class BatchAggregationFlush implements Mechanism {
        private final ArrayList<byte[]> items = new ArrayList<>();
        private long startNs = -1L;
        private long curCycle = -1L;
        private long allocatedInCycle;
        private long flushes;
        private double batchMiB = 30.0;
        private double cycleSec = 450.0;
        private int chunkBytes = 4096;

        @Override
        public void start(Ctx c) {
            batchMiB = c.param("batchMiB", 30.0);
            cycleSec = c.param("cycleSec", 450.0);
            chunkBytes = Math.max(1, c.paramI("chunkBytes", 4096));
        }

        private long activate() {
            if (startNs < 0L) {
                startNs = System.nanoTime();
            }
            return Math.max(0L, (System.nanoTime() - startNs) / 1_000_000L);
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                long el = activate();
                long cycleMs = Math.max(1L, (long) Math.round(cycleSec * 1000.0));
                long cyc = el / cycleMs;
                long phase = el % cycleMs;
                if (cyc != curCycle) {
                    if (curCycle >= 0L) {
                        flushes++;
                    }
                    curCycle = cyc;
                    items.clear();
                    allocatedInCycle = 0L;
                }
                long batchBytes = (long) (batchMiB * MIB);
                long desired = (long) ((double) batchBytes * ((double) phase / (double) cycleMs));
                long delta = desired - allocatedInCycle;
                if (delta >= 1024L) {
                    int n = (int) Math.min(delta, (long) chunkBytes);
                    byte[] b = new byte[n];
                    b[0] = (byte) cyc;
                    b[n - 1] = (byte) (n >>> 8);
                    items.add(b);
                    allocatedInCycle += n;
                    Mechanism.hold(b.length);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("items", items.size(), "allocatedInCycle", allocatedInCycle, "flushes", flushes);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                items.clear();
                allocatedInCycle = 0L;
            }
        }
    }

    public static final class BoundedExpiringRing implements Mechanism {
        private static final class Entry {
            final byte[] value;
            final long expiresAtMs;

            Entry(byte[] value, long expiresAtMs) {
                this.value = value;
                this.expiresAtMs = expiresAtMs;
            }
        }

        private final ArrayDeque<Entry> ring = new ArrayDeque<>();
        private int maxEntries = 14336;
        private int valueBytes = 1024;
        private long ttlMs = 450_000L;
        private long seq;
        private long expired;

        @Override
        public void start(Ctx c) {
            maxEntries = Math.max(1, c.paramI("maxEntries", 14336));
            valueBytes = Math.max(1, c.paramI("valueBytes", 1024));
            ttlMs = Math.max(1L, (long) (c.param("ttlSec", 450.0) * 1000.0));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                byte[] v = new byte[valueBytes];
                v[0] = (byte) (++seq);
                ring.addLast(new Entry(v, c.now() + ttlMs));
                while (ring.size() > maxEntries) {
                    ring.pollFirst();
                }
                Mechanism.hold(v.length);
            }
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                long now = c.now();
                while (!ring.isEmpty() && ring.peekFirst().expiresAtMs <= now) {
                    ring.pollFirst();
                    expired++;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", ring.size(), "maxEntries", maxEntries, "expired", expired);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                ring.clear();
            }
        }
    }

    public static final class ByteBudgetLruCache implements Mechanism {
        private int valueBytes = 2048;
        private int keySpace = 73728;
        private long budgetBytes = 48L * MIB;
        private long totalBytes;
        private long seq;
        private long evictions;
        private long rejected;
        private String hotKey;
        private final LinkedHashMap<String, byte[]> cache = new LinkedHashMap<>(16, 0.75f, true);

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", 2048));
            keySpace = Math.max(1, c.paramI("keySpace", 73728));
            budgetBytes = Math.max(1L, (long) (c.param("budgetMiB", 48.0) * MIB));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                String key = "b" + Pacing.index(seq++, keySpace);
                byte[] v = cache.get(key);
                if (v == null) {
                    if (totalBytes + (long) valueBytes > budgetBytes) {
                        rejected++;
                        if (hotKey != null) {
                            byte[] h = cache.get(hotKey);
                            if (h != null) {
                                Mechanism.hold(h.length);
                            }
                        }
                        return;
                    }
                    v = new byte[valueBytes];
                    v[0] = (byte) seq;
                    cache.put(key, v);
                    totalBytes += v.length;
                    hotKey = key;
                }
                Mechanism.hold(v.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("entries", cache.size(), "totalBytes", totalBytes,
                        "rejected", rejected, "evictions", evictions);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                cache.clear();
                totalBytes = 0L;
                hotKey = null;
            }
        }
    }

    public static final class ReusableStringBuilderPool implements Mechanism {
        private int poolSize = 12;
        private int maxChars = 262144;
        private int appendChars = 8192;
        private StringBuilder[] pool;
        private char[] template;
        private int rr;
        private volatile long sink;

        @Override
        public void start(Ctx c) {
            poolSize = Math.max(1, c.paramI("poolSize", 12));
            maxChars = Math.max(16, c.paramI("maxChars", 262144));
            appendChars = Math.max(1, Math.min(maxChars, c.paramI("appendChars", 8192)));
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (pool == null) {
                    pool = new StringBuilder[poolSize];
                    for (int i = 0; i < poolSize; i++) {
                        pool[i] = new StringBuilder(maxChars + 16);
                    }
                    template = new char[4096];
                    for (int i = 0; i < template.length; i++) {
                        template[i] = 'x';
                    }
                }
                int idx = rr;
                if (idx < 0 || idx >= pool.length) {
                    idx = 0;
                }
                rr = idx + 1;
                StringBuilder sb = pool[idx];
                sb.setLength(0);
                int rem = appendChars;
                while (rem > 0) {
                    int k = Math.min(rem, template.length);
                    sb.append(template, 0, k);
                    rem -= k;
                }
                sink = sb.length();
                Mechanism.hold(sink);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("poolSize", poolSize, "maxChars", maxChars, "lastLength", sink);
        }

        @Override
        public void stop() {
            synchronized (this) {
                pool = null;
                template = null;
            }
        }
    }
}
