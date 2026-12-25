package apps.a_bullet_straight_to_the_heart_controlling_stake;

import java.lang.ref.SoftReference;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Heap benign look-alike mechanisms with bounded insertion rate (insertEveryN).
 *
 * These variants keep an explicit cache/ring/TTL/slab bound and limit the rate
 * at which new retained values are allocated, so the old-generation garbage
 * from evicted values stays small and bounded over the 1800 s window (no
 * sustained old-gen growth and no risk of approaching the safety-stop heap
 * threshold). They are separate from {@link AbsthHeapMech} so the wave-1
 * classes already loaded in running JVMs are not modified.
 */
public final class AbsthHeapSafeMech {

    private AbsthHeapSafeMech() {
    }

    private static byte[] payload(int bytes, long seed) {
        return AbsthHeapMech.payload(bytes, seed);
    }

    private static byte[] payloadPages(int bytes, long seed) {
        return AbsthHeapMech.payloadPages(bytes, seed);
    }

    /** Size-bounded LRU cache; a new value is inserted every insertEveryN-th request. */
    public static final class BoundedLinkedCache implements Mechanism {
        private LinkedHashMap<Long, byte[]> cache;
        private int valueBytes = 1024;
        private int capacityItems = 8192;
        private int insertEveryN = 8;
        private long seq = 0;
        private long inserted = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            capacityItems = Math.max(1, c.paramI("capacityItems", capacityItems));
            insertEveryN = Math.max(1, c.paramI("insertEveryN", insertEveryN));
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
            if (insertEveryN > 1 && (seq % insertEveryN) != 0) {
                return;
            }
            inserted++;
            cache.put(seq, payload(valueBytes, seq));
            Mechanism.hold(cache);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", cache == null ? 0 : cache.size(), "capacityItems", capacityItems,
                    "inserted", inserted, "evicted", evicted,
                    "retainedMiB", cache == null ? 0.0 : cache.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Bounded FIFO ring; every insertEveryN-th request appends a new value and evicts the oldest. */
    public static final class BoundedRing implements Mechanism {
        private final ArrayDeque<byte[]> ring = new ArrayDeque<>();
        private int valueBytes = 1024;
        private int maxEntries = 8192;
        private int insertEveryN = 8;
        private long seq = 0;
        private long inserted = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxEntries = Math.max(1, c.paramI("maxEntries", maxEntries));
            insertEveryN = Math.max(1, c.paramI("insertEveryN", insertEveryN));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (insertEveryN > 1 && (seq % insertEveryN) != 0) {
                return;
            }
            inserted++;
            ring.addLast(payload(valueBytes, seq));
            if (ring.size() > maxEntries) {
                ring.pollFirst();
                evicted++;
            }
            Mechanism.hold(ring);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", ring.size(), "maxEntries", maxEntries, "inserted", inserted,
                    "evicted", evicted, "retainedMiB", ring.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Bounded ring of SoftReference values; a new wrapper is added every insertEveryN-th request. */
    public static final class SoftReferenceCache implements Mechanism {
        private final ArrayDeque<SoftReference<byte[]>> refs = new ArrayDeque<>();
        private int valueBytes = 1024;
        private int maxEntries = 4096;
        private int insertEveryN = 8;
        private long seq = 0;
        private long inserted = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxEntries = Math.max(1, c.paramI("maxEntries", maxEntries));
            insertEveryN = Math.max(1, c.paramI("insertEveryN", insertEveryN));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (insertEveryN > 1 && (seq % insertEveryN) != 0) {
                return;
            }
            inserted++;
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
            return Map.of("entries", refs.size(), "alive", alive, "maxEntries", maxEntries,
                    "inserted", inserted);
        }
    }

    /** Bounded TTL cache; new entries are inserted every insertEveryN-th request. */
    public static final class TtlCacheBenign implements Mechanism {
        private final LinkedHashMap<Long, TtlValue> cache = new LinkedHashMap<>();
        private int valueBytes = 1024;
        private int capItems = 65536;
        private int ttlSec = 600;
        private int insertEveryN = 8;
        private long seq = 0;
        private long inserted = 0;
        private long expired = 0;
        private long lastCleanupMs = -1;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            capItems = Math.max(1, c.paramI("capItems", capItems));
            ttlSec = Math.max(1, c.paramI("ttlSec", ttlSec));
            insertEveryN = Math.max(1, c.paramI("insertEveryN", insertEveryN));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (insertEveryN > 1 && (seq % insertEveryN) != 0) {
                return;
            }
            inserted++;
            long now = c.now();
            cache.put(inserted, new TtlValue(payload(valueBytes, inserted), now + ttlSec * 1000L));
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
                    "inserted", inserted, "expired", expired,
                    "retainedMiB", cache.size() * (double) valueBytes / (1024.0 * 1024.0));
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

    /** Cyclic-key bounded map; new values inserted every insertEveryN-th request replace old keys. */
    public static final class BoundedCyclicMap implements Mechanism {
        private final LinkedHashMap<Long, byte[]> cache = new LinkedHashMap<>();
        private int capItems = 12288;
        private int valueBytes = 1024;
        private int insertEveryN = 8;
        private long seq = 0;
        private long inserted = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            capItems = Math.max(1, c.paramI("capItems", capItems));
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            insertEveryN = Math.max(1, c.paramI("insertEveryN", insertEveryN));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (insertEveryN > 1 && (seq % insertEveryN) != 0) {
                return;
            }
            inserted++;
            cache.put(inserted % capItems, payload(valueBytes, inserted));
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
            return Map.of("entries", cache.size(), "capItems", capItems, "inserted", inserted,
                    "evicted", evicted, "retainedMiB", cache.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Sliding batch accumulator flushed every flushIntervalSec; inserts every insertEveryN-th request. */
    public static final class WindowedBatchFlush implements Mechanism {
        private final ArrayList<byte[]> batch = new ArrayList<>();
        private int valueBytes = 1024;
        private int flushIntervalSec = 300;
        private int insertEveryN = 8;
        private long seq = 0;
        private long inserted = 0;
        private long flushes = 0;
        private long lastFlushMs = -1;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            flushIntervalSec = Math.max(1, c.paramI("flushIntervalSec", flushIntervalSec));
            insertEveryN = Math.max(1, c.paramI("insertEveryN", insertEveryN));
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
            if (insertEveryN > 1 && (seq % insertEveryN) != 0) {
                return;
            }
            inserted++;
            batch.add(payload(valueBytes, inserted));
            Mechanism.hold(batch);
        }

        @Override
        public synchronized void step(Ctx c) {
            flushIfDue(c.now());
            Mechanism.hold(batch);
        }

        @Override
        public synchronized Map<String, Object> stats() {
            return Map.of("entries", batch.size(), "flushes", flushes, "inserted", inserted,
                    "retainedMiB", batch.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Bounded slab that drops its oldest quarter when full; inserts every insertEveryN-th request. */
    public static final class HalfReleaseSlab implements Mechanism {
        private final ArrayList<byte[]> data = new ArrayList<>();
        private int valueBytes = 1024;
        private int maxItems = 8192;
        private double releaseFraction = 0.25;
        private int insertEveryN = 8;
        private long seq = 0;
        private long inserted = 0;
        private long released = 0;

        @Override
        public void start(Ctx c) {
            valueBytes = Math.max(1, c.paramI("valueBytes", valueBytes));
            maxItems = Math.max(4, c.paramI("maxItems", maxItems));
            releaseFraction = Math.min(0.9, Math.max(0.05, c.param("releaseFraction", releaseFraction)));
            insertEveryN = Math.max(1, c.paramI("insertEveryN", insertEveryN));
        }

        @Override
        public synchronized void onRequest(Ctx c) {
            seq++;
            if (insertEveryN > 1 && (seq % insertEveryN) != 0) {
                return;
            }
            inserted++;
            data.add(payload(valueBytes, inserted));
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
            return Map.of("entries", data.size(), "inserted", inserted, "released", released,
                    "retainedMiB", data.size() * (double) valueBytes / (1024.0 * 1024.0));
        }
    }

    /** Fixed slab plus bounded evicting ring; ring inserts every ringInsertEveryN-th request. */
    public static final class FixedSlabPlusRing implements Mechanism {
        private byte[][] slab;
        private final ArrayDeque<byte[]> ring = new ArrayDeque<>();
        private int slabChunks = 8;
        private int slabChunkMiB = 2;
        private int ringValueBytes = 1024;
        private int ringMaxEntries = 8192;
        private int ringInsertEveryN = 8;
        private long seq = 0;
        private long ringSeq = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            slabChunks = Math.max(1, c.paramI("slabChunks", slabChunks));
            slabChunkMiB = Math.max(1, c.paramI("slabChunkMiB", slabChunkMiB));
            ringValueBytes = Math.max(1, c.paramI("ringValueBytes", ringValueBytes));
            ringMaxEntries = Math.max(1, c.paramI("ringMaxEntries", ringMaxEntries));
            ringInsertEveryN = Math.max(1, c.paramI("ringInsertEveryN", ringInsertEveryN));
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
            ringSeq++;
            if (ringInsertEveryN <= 1 || (ringSeq % ringInsertEveryN) == 0) {
                ring.addLast(payload(ringValueBytes, ringSeq));
                if (ring.size() > ringMaxEntries) {
                    ring.pollFirst();
                    evicted++;
                }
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
