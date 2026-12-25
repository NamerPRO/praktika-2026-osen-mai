package apps.a_bullet_reverse_f6_stress_20261222;

import java.lang.ref.SoftReference;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Bounded metaspace mechanism for benign scenarios. Class generation is capped
 * and placed into fixed-size rings / LRU / pools with eviction; the total
 * number of generated classes per scenario is also bounded (<= ~1200), so
 * metaspace reaches a plateau even if class unloading is delayed by the JVM.
 * The allocation-rate load is produced by transient heap churn only.
 */
final class MetaBenignMech implements Mechanism {

    private final int variant;
    private final String tag;
    private boolean init;
    private int churnBytes;
    private int classPayloadBytes;
    private int cap;
    private int everyN;
    private int rotateEveryN;
    private int batch;
    private int classesPerLoader;
    private int coreCount;
    private double refreshSec;
    private double definePeriodSec;
    private long reqCount;
    private long seq;
    private long classesDefined;
    private long startNs = -1L;
    private long lastRefreshNs;
    private double nextTickSec;
    private int idx;
    private int slotIdx;

    private Class<?>[] ring;
    private ArrayList<Class<?>> list;
    private LinkedHashMap<Integer, Class<?>> lru;
    private ArrayDeque<Class<?>> deque;
    private DefiningLoader[] loaderSlots;
    private Class<?>[][] slotClasses;
    private ArrayList<Class<?>> listA;
    private ArrayList<Class<?>> listB;
    private boolean aCurrent = true;
    private SoftReference<Class<?>>[] softRing;
    private ArrayList<Class<?>> core;

    MetaBenignMech(int variant, String tag) {
        this.variant = variant;
        this.tag = tag;
    }

    private Class<?> defineInto(DefiningLoader loader) {
        String internal = "gen/B" + tag + "_" + (seq++);
        byte[] bytes = ClassGen.generate(internal, classPayloadBytes);
        Class<?> cls = loader.define(internal.replace('/', '.'), bytes);
        classesDefined++;
        return cls;
    }

    private Class<?> defineFresh() {
        return defineInto(new DefiningLoader());
    }

    private void rotateSlot() {
        DefiningLoader l = new DefiningLoader();
        Class<?>[] cs = new Class<?>[classesPerLoader];
        for (int i = 0; i < classesPerLoader; i++) {
            cs[i] = defineInto(l);
        }
        loaderSlots[slotIdx] = l;
        slotClasses[slotIdx] = cs;
        slotIdx = (slotIdx + 1) % cap;
    }

    private void refreshBatch() {
        list.clear();
        for (int i = 0; i < batch; i++) {
            list.add(defineFresh());
        }
    }

    private void ensureInit(Ctx c) {
        if (init) {
            return;
        }
        init = true;
        churnBytes = Math.max(0, c.paramI("churnBytes", 17000));
        classPayloadBytes = Math.max(64, c.paramI("classPayloadBytes", 700));
        cap = Math.max(2, c.paramI("cap", 64));
        everyN = Math.max(1, c.paramI("everyN", 150));
        rotateEveryN = Math.max(1, c.paramI("rotateEveryN", 600));
        batch = Math.max(1, c.paramI("batch", 40));
        classesPerLoader = Math.max(1, c.paramI("classesPerLoader", 4));
        coreCount = Math.max(1, c.paramI("coreCount", 16));
        refreshSec = Math.max(1.0, c.param("refreshSec", 120.0));
        definePeriodSec = Math.max(0.5, c.param("definePeriodSec", 6.0));
        startNs = System.nanoTime();
        lastRefreshNs = startNs;
        nextTickSec = definePeriodSec;
        switch (variant) {
            case 1:
            case 2:
            case 15:
                ring = new Class<?>[cap];
                break;
            case 3:
            case 4:
            case 7:
            case 13:
            case 14:
                list = new ArrayList<>(cap + 2);
                break;
            case 5:
                lru = new LinkedHashMap<Integer, Class<?>>(cap * 2, 0.75f, true) {
                    @Override
                    protected boolean removeEldestEntry(Map.Entry<Integer, Class<?>> eldest) {
                        return size() > cap;
                    }
                };
                break;
            case 6:
                deque = new ArrayDeque<>(cap + 1);
                break;
            case 8:
                loaderSlots = new DefiningLoader[cap];
                @SuppressWarnings("unchecked")
                Class<?>[][] sc = (Class<?>[][]) new Class<?>[cap][];
                slotClasses = sc;
                for (int i = 0; i < cap; i++) {
                    rotateSlot();
                }
                slotIdx = 0;
                break;
            case 9:
                listA = new ArrayList<>(cap + 1);
                listB = new ArrayList<>(cap + 1);
                break;
            case 10:
                list = new ArrayList<>(batch + 2);
                refreshBatch();
                break;
            case 11:
                core = new ArrayList<>(coreCount + 1);
                for (int i = 0; i < coreCount; i++) {
                    core.add(defineFresh());
                }
                lru = new LinkedHashMap<Integer, Class<?>>(cap * 2, 0.75f, true) {
                    @Override
                    protected boolean removeEldestEntry(Map.Entry<Integer, Class<?>> eldest) {
                        return size() > cap;
                    }
                };
                break;
            case 12:
                @SuppressWarnings("unchecked")
                SoftReference<Class<?>>[] sr =
                        (SoftReference<Class<?>>[]) new SoftReference<?>[cap];
                softRing = sr;
                break;
            default:
                throw new IllegalStateException("unknown meta benign variant " + variant);
        }
        if (variant == 3 || variant == 4 || variant == 14) {
            for (int i = 0; i < cap; i++) {
                list.add(defineFresh());
            }
        }
    }

    @Override
    public synchronized void onRequest(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        Churn.transientChurn(churnBytes);
        reqCount++;
        switch (variant) {
            case 1:
            case 2:
                if (reqCount % everyN == 0) {
                    ring[idx] = defineFresh();
                    idx = (idx + 1) % cap;
                }
                break;
            case 3:
            case 4:
            case 14:
                break;
            case 5:
                if (reqCount % everyN == 0) {
                    lru.put((int) reqCount, defineFresh());
                }
                break;
            case 6:
                if (reqCount % everyN == 0) {
                    if (deque.size() >= cap) {
                        deque.removeFirst();
                    }
                    deque.addLast(defineFresh());
                }
                break;
            case 7:
                if (reqCount % everyN == 0) {
                    if (list.size() >= cap) {
                        list.clear();
                    }
                    list.add(defineFresh());
                }
                break;
            case 8:
                if (reqCount % rotateEveryN == 0) {
                    rotateSlot();
                }
                break;
            case 9:
                if (reqCount % everyN == 0) {
                    ArrayList<Class<?>> cur = aCurrent ? listA : listB;
                    if (cur.size() >= cap) {
                        cur.clear();
                        aCurrent = !aCurrent;
                        cur = aCurrent ? listA : listB;
                    }
                    cur.add(defineFresh());
                }
                break;
            case 10:
                break;
            case 11:
                if (reqCount % everyN == 0) {
                    lru.put((int) reqCount, defineFresh());
                }
                break;
            case 12:
                if (reqCount % everyN == 0) {
                    softRing[idx] = new SoftReference<>(defineFresh());
                    idx = (idx + 1) % cap;
                }
                break;
            case 13:
                if (reqCount % everyN == 0) {
                    if (list.size() >= cap) {
                        int half = Math.max(1, cap / 2);
                        list.subList(0, half).clear();
                    }
                    list.add(defineFresh());
                }
                break;
            case 15:
                break;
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
        if (variant == 10) {
            if (now - lastRefreshNs >= (long) (refreshSec * 1e9)) {
                lastRefreshNs = now;
                refreshBatch();
            }
        } else if (variant == 15) {
            double elapsed = (now - startNs) / 1e9;
            while (elapsed >= nextTickSec) {
                ring[idx] = defineFresh();
                idx = (idx + 1) % cap;
                nextTickSec += definePeriodSec;
            }
        }
    }

    @Override
    public synchronized Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("variant", variant);
        m.put("bounded", true);
        m.put("cap", cap);
        m.put("classesDefinedTotal", classesDefined);
        m.put("requestsSeen", reqCount);
        return m;
    }
}
