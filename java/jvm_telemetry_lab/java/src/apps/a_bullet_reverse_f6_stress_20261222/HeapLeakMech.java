package apps.a_bullet_reverse_f6_stress_20261222;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedList;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Strong-reference heap leak variants for the reverse-F6 corpus. Every request
 * also performs a large transient churn allocation, so the leak group has a
 * substantially higher allocation rate (F6) than the benign group while still
 * retaining a slowly growing heap structure (24..60 MiB net over 1800 s).
 */
final class HeapLeakMech implements Mechanism {

    private final int variant;
    private boolean init;
    private int churnBytes;
    private double retainMiB;
    private double baseRps;
    private double meanFactor;
    private boolean stepDriven;
    private long targetBytes;
    private long retainedBytes;
    private long units;
    private long seq;
    private int unitBytes;
    private long startNs = -1L;
    private long lastNs;
    private double acc;
    private double bytesPerReq;

    private ArrayList<byte[]> arr;
    private LinkedList<byte[]> linked;
    private HashMap<Integer, byte[]> hmap;
    private ConcurrentHashMap<Integer, byte[]> cmap;
    private ArrayList<long[]> longs;
    private ArrayList<HeapObj> objs;
    private ArrayDeque<byte[]> deque;
    private TreeMap<Integer, byte[]> tmap;
    private PriorityQueue<HeapObj> pq;
    private HashSet<HeapObj> hset;
    private ArrayList<String> strings;
    private ArrayList<HeapObj> graph;
    private ArrayList<HeapObj> tagged;
    private HeapObj lastNode;

    static final class HeapObj implements Comparable<HeapObj> {
        final byte[] data;
        final long id;
        final String tag;
        HeapObj prev;
        HeapObj next;

        HeapObj(byte[] data, long id, String tag) {
            this.data = data;
            this.id = id;
            this.tag = tag;
        }

        @Override
        public int compareTo(HeapObj o) {
            return Long.compare(id, o.id);
        }
    }

    HeapLeakMech(int variant) {
        this.variant = variant;
    }

    private void ensureInit(Ctx c) {
        if (init) {
            return;
        }
        init = true;
        churnBytes = Math.max(0, c.paramI("churnBytes", 30000));
        retainMiB = c.param("retainMiB", 30.0);
        baseRps = Math.max(1.0, c.param("baseRps", 100.0));
        meanFactor = Math.max(0.05, c.param("profileMeanFactor", 1.0));
        stepDriven = c.paramI("stepDriven", 0) == 1;
        targetBytes = Math.round(retainMiB * 1048576.0);
        switch (variant) {
            case 1:
            case 9:
            case 14:
                unitBytes = variant == 1 ? 65536 : (variant == 9 ? 131072 : 262144);
                arr = new ArrayList<>();
                break;
            case 2:
                unitBytes = 65536;
                linked = new LinkedList<>();
                break;
            case 3:
                unitBytes = 32768;
                hmap = new HashMap<>();
                break;
            case 4:
                unitBytes = 32768;
                cmap = new ConcurrentHashMap<>();
                break;
            case 5:
                unitBytes = 16384;
                longs = new ArrayList<>();
                break;
            case 6:
                unitBytes = 4096;
                objs = new ArrayList<>();
                break;
            case 7:
                unitBytes = 49152;
                deque = new ArrayDeque<>();
                break;
            case 8:
                unitBytes = 32768;
                tmap = new TreeMap<>();
                break;
            case 10:
                unitBytes = 4096;
                pq = new PriorityQueue<>();
                break;
            case 11:
                unitBytes = 4096;
                hset = new HashSet<>();
                break;
            case 12:
                unitBytes = 16384;
                strings = new ArrayList<>();
                break;
            case 13:
                unitBytes = 2048;
                graph = new ArrayList<>();
                break;
            case 15:
                unitBytes = 4096;
                tagged = new ArrayList<>();
                break;
            default:
                throw new IllegalStateException("unknown heap leak variant " + variant);
        }
        startNs = System.nanoTime();
        lastNs = startNs;
        if (!stepDriven) {
            // Reach the full retention target by ~1750 s inside the 1800 s window.
            bytesPerReq = targetBytes / (1750.0 * baseRps * meanFactor);
        }
    }

    private void retain(int bytes) {
        if (bytes <= 0) {
            return;
        }
        switch (variant) {
            case 1:
            case 9:
            case 14:
                arr.add(Churn.allocTouched(bytes));
                break;
            case 2:
                linked.add(Churn.allocTouched(bytes));
                break;
            case 3:
                hmap.put((int) seq, Churn.allocTouched(bytes));
                break;
            case 4:
                cmap.put((int) seq, Churn.allocTouched(bytes));
                break;
            case 5: {
                long[] a = new long[Math.max(1, bytes >>> 3)];
                for (int i = 0; i < a.length; i += 64) {
                    a[i] = seq + i;
                }
                longs.add(a);
                break;
            }
            case 6: {
                HeapObj n = new HeapObj(Churn.allocTouched(bytes), seq, null);
                n.prev = lastNode;
                if (lastNode != null) {
                    lastNode.next = n;
                }
                lastNode = n;
                objs.add(n);
                break;
            }
            case 7:
                deque.addLast(Churn.allocTouched(bytes));
                break;
            case 8:
                tmap.put((int) seq, Churn.allocTouched(bytes));
                break;
            case 10:
                pq.add(new HeapObj(Churn.allocTouched(bytes), seq, null));
                break;
            case 11:
                hset.add(new HeapObj(Churn.allocTouched(bytes), seq, null));
                break;
            case 12: {
                char[] cs = new char[Math.max(1, bytes >>> 1)];
                cs[0] = '\u0416';
                for (int i = 1; i < cs.length; i += 512) {
                    cs[i] = (char) (0x0410 + (i & 0x3f));
                }
                strings.add(new String(cs));
                break;
            }
            case 13: {
                HeapObj n = new HeapObj(Churn.allocTouched(bytes), seq, null);
                n.prev = lastNode;
                if (lastNode != null) {
                    lastNode.next = n;
                }
                lastNode = n;
                graph.add(n);
                break;
            }
            case 15: {
                tagged.add(new HeapObj(Churn.allocTouched(bytes), seq, "chunk-" + seq));
                break;
            }
            default:
                break;
        }
        seq++;
        units++;
        retainedBytes += bytes;
    }

    @Override
    public synchronized void onRequest(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        Churn.transientChurn(churnBytes);
        if (!stepDriven && retainedBytes < targetBytes) {
            acc += bytesPerReq;
            while (acc >= unitBytes && retainedBytes < targetBytes) {
                int chunk = (int) Math.min(unitBytes, targetBytes - retainedBytes);
                acc -= unitBytes;
                retain(chunk);
            }
            if (retainedBytes >= targetBytes) {
                acc = 0;
            }
        }
    }

    @Override
    public synchronized void step(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        if (!stepDriven || retainedBytes >= targetBytes) {
            return;
        }
        long now = System.nanoTime();
        double dt = (now - lastNs) / 1e9;
        lastNs = now;
        double elapsed = (now - startNs) / 1e9;
        acc += (targetBytes / 1750.0) * Math.max(0.0, dt);
        while (acc >= unitBytes && retainedBytes < targetBytes) {
            int chunk = (int) Math.min(unitBytes, targetBytes - retainedBytes);
            acc -= unitBytes;
            retain(chunk);
        }
        if (elapsed >= 1750.0 && retainedBytes < targetBytes) {
            while (retainedBytes < targetBytes) {
                int chunk = (int) Math.min(unitBytes, targetBytes - retainedBytes);
                retain(chunk);
            }
            acc = 0;
        }
    }

    @Override
    public synchronized Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("variant", variant);
        m.put("targetMiB", retainMiB);
        m.put("retainedMiB", Math.round(retainedBytes / 10485.76) / 100.0);
        m.put("units", units);
        m.put("driver", stepDriven ? "step" : "request");
        return m;
    }
}
