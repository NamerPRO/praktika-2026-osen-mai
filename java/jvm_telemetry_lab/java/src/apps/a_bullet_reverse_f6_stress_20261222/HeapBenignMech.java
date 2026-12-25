package apps.a_bullet_reverse_f6_stress_20261222;

import java.lang.ref.SoftReference;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.PriorityQueue;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Bounded / plateau heap mechanism for benign scenarios (reverse-F6 corpus).
 *
 * <p>Each request allocates a payload of {@code churnBytes} (or transient churn
 * for fixed-pool variants); the payload is placed into a strictly bounded
 * structure with eviction/clearing, so heap occupancy reaches a plateau and no
 * unbounded retention exists. No SoftReference is the sole retention of the
 * churn: soft-ring variant only stores soft refs and never holds strongly.</p>
 */
final class HeapBenignMech implements Mechanism {

    private final int variant;
    private boolean init;
    private int churnBytes;
    private int cap;
    private long seq;
    private long startNs = -1L;
    private long lastResetNs;
    private int idx;

    private byte[][] ring;
    private long[][] longRing;
    private LinkedHashMap<Integer, byte[]> lru;
    private ArrayDeque<byte[]> deque;
    private SoftReference<byte[]>[] softRing;
    private HashMap<Integer, byte[]> clearMap;
    private byte[][] fixedPool;
    private Rec[] recRing;
    private PriorityQueue<Rec> pq;
    private HashSet<byte[]> hashSet;
    private byte[][] slots;
    private byte[] arena;
    private LinkedHashMap<Integer, TtlEntry> ttl;
    private ArrayList<byte[]> listA;
    private ArrayList<byte[]> listB;
    private boolean aCurrent = true;

    private static final class Rec {
        final byte[] data;

        Rec(byte[] data) {
            this.data = data;
        }
    }

    private static final class TtlEntry {
        final byte[] data;
        final long ts;

        TtlEntry(byte[] data, long ts) {
            this.data = data;
            this.ts = ts;
        }
    }

    HeapBenignMech(int variant) {
        this.variant = variant;
    }

    private void ensureInit(Ctx c) {
        if (init) {
            return;
        }
        init = true;
        churnBytes = Math.max(256, c.paramI("churnBytes", 16384));
        cap = Math.max(2, c.paramI("cap", 64));
        startNs = System.nanoTime();
        lastResetNs = startNs;
        switch (variant) {
            case 1:
                ring = new byte[cap][];
                break;
            case 2:
                lru = new LinkedHashMap<Integer, byte[]>(cap * 2, 0.75f, true) {
                    @Override
                    protected boolean removeEldestEntry(Map.Entry<Integer, byte[]> eldest) {
                        return size() > cap;
                    }
                };
                break;
            case 3:
                deque = new ArrayDeque<>(cap + 1);
                break;
            case 4:
                @SuppressWarnings("unchecked")
                SoftReference<byte[]>[] sr = (SoftReference<byte[]>[]) new SoftReference<?>[cap];
                softRing = sr;
                break;
            case 5:
                clearMap = new HashMap<>(cap * 2);
                break;
            case 6:
                fixedPool = new byte[cap][];
                for (int i = 0; i < cap; i++) {
                    fixedPool[i] = Churn.allocTouched(churnBytes);
                }
                break;
            case 7:
                recRing = new Rec[cap];
                break;
            case 8:
                pq = new PriorityQueue<>(Math.max(1, cap),
                        (a, b) -> Integer.compare(System.identityHashCode(a), System.identityHashCode(b)));
                break;
            case 9:
                hashSet = new HashSet<>(cap * 2);
                break;
            case 10:
                slots = new byte[2][];
                break;
            case 11:
                longRing = new long[cap][];
                break;
            case 12: {
                int ab = Math.max(churnBytes, c.paramI("arenaBytes", 1048576));
                arena = new byte[ab];
                Churn.touch(arena);
                break;
            }
            case 13:
                ttl = new LinkedHashMap<>(cap * 2, 0.75f, false);
                break;
            case 14:
                listA = new ArrayList<>(cap);
                listB = new ArrayList<>(cap);
                break;
            case 15:
                ring = new byte[cap][];
                break;
            default:
                throw new IllegalStateException("unknown heap benign variant " + variant);
        }
    }

    @Override
    public synchronized void onRequest(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        seq++;
        switch (variant) {
            case 1:
            case 15: {
                byte[] b = Churn.allocTouched(churnBytes);
                ring[idx] = b;
                idx = (idx + 1) % cap;
                break;
            }
            case 2: {
                byte[] b = Churn.allocTouched(churnBytes);
                lru.put((int) seq, b);
                break;
            }
            case 3: {
                byte[] b = Churn.allocTouched(churnBytes);
                if (deque.size() >= cap) {
                    deque.removeFirst();
                }
                deque.addLast(b);
                break;
            }
            case 4: {
                byte[] b = Churn.allocTouched(churnBytes);
                softRing[idx] = new SoftReference<>(b);
                idx = (idx + 1) % cap;
                break;
            }
            case 5: {
                byte[] b = Churn.allocTouched(churnBytes);
                if (clearMap.size() >= cap) {
                    clearMap.clear();
                }
                clearMap.put((int) seq, b);
                break;
            }
            case 6: {
                idx = (idx + 1) % cap;
                Churn.touch(fixedPool[idx]);
                Churn.transientChurn(churnBytes);
                break;
            }
            case 7: {
                byte[] b = Churn.allocTouched(churnBytes);
                recRing[idx] = new Rec(b);
                idx = (idx + 1) % cap;
                break;
            }
            case 8: {
                byte[] b = Churn.allocTouched(churnBytes);
                if (pq.size() >= cap) {
                    pq.poll();
                }
                pq.add(new Rec(b));
                break;
            }
            case 9: {
                byte[] b = Churn.allocTouched(churnBytes);
                if (hashSet.size() >= cap) {
                    hashSet.clear();
                }
                hashSet.add(b);
                break;
            }
            case 10: {
                byte[] b = Churn.allocTouched(churnBytes);
                slots[(int) (seq & 1L)] = b;
                break;
            }
            case 11: {
                int len = Math.max(16, churnBytes >>> 3);
                long[] a = new long[len];
                for (int i = 0; i < len; i += 64) {
                    a[i] = seq + i;
                }
                longRing[idx] = a;
                idx = (idx + 1) % cap;
                break;
            }
            case 12: {
                int off = (int) ((seq * 4096L) % Math.max(1, arena.length - 128));
                for (int k = 0; k < 96 && off + k < arena.length; k += 8) {
                    arena[off + k] = (byte) seq;
                }
                Churn.transientChurn(churnBytes);
                break;
            }
            case 13: {
                byte[] b = Churn.allocTouched(churnBytes);
                ttl.put((int) seq, new TtlEntry(b, c.now()));
                if (ttl.size() > cap) {
                    Iterator<Map.Entry<Integer, TtlEntry>> it = ttl.entrySet().iterator();
                    if (it.hasNext()) {
                        it.next();
                        it.remove();
                    }
                }
                break;
            }
            case 14: {
                byte[] b = Churn.allocTouched(churnBytes);
                ArrayList<byte[]> cur = aCurrent ? listA : listB;
                int half = Math.max(1, cap / 2);
                if (cur.size() >= half) {
                    cur.clear();
                    aCurrent = !aCurrent;
                    cur = aCurrent ? listA : listB;
                }
                cur.add(b);
                break;
            }
            default:
                break;
        }
    }

    @Override
    public synchronized void step(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        long now = System.nanoTime();
        if (variant == 13) {
            long wall = c.now();
            Iterator<Map.Entry<Integer, TtlEntry>> it = ttl.entrySet().iterator();
            while (it.hasNext()) {
                Map.Entry<Integer, TtlEntry> e = it.next();
                if (wall - e.getValue().ts > 60000L) {
                    it.remove();
                } else {
                    break;
                }
            }
        } else if (variant == 15) {
            if (now - lastResetNs >= 30_000_000_000L) {
                lastResetNs = now;
                int half = Math.max(1, cap / 2);
                for (int i = 0; i < half; i++) {
                    ring[(idx + i) % cap] = null;
                }
            }
        }
    }

    @Override
    public synchronized Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("variant", variant);
        m.put("bounded", true);
        m.put("cap", cap);
        m.put("churnBytes", churnBytes);
        m.put("requestsSeen", seq);
        return m;
    }
}
