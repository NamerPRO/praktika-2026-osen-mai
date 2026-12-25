package apps.a_bullet_reverse_f6_stress_20261222;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedList;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Metaspace retention variants for the reverse-F6 corpus. Generated classes
 * (unique loader / loader batches / shared defining loader) are retained
 * strongly while the request path carries a large transient heap churn. The
 * class-loading schedule is time-based (200 ms scheduler tick, elapsed from
 * the first active onRequest/step) and reaches its target count before 1800 s.
 */
final class MetaLeakMech implements Mechanism {

    private final int variant;
    private final String tag;
    private boolean init;
    private int churnBytes;
    private int targetClasses;
    private int payloadBytes;
    private String schedule;
    private String storage;
    private double onsetSec;
    private double endSpanSec;
    private long startNs = -1L;
    private int defined;
    private int chunkPos;
    private int inBatch;
    private final int batchSize = 400;

    private DefiningLoader sharedLoader;
    private DefiningLoader batchLoader;
    private ArrayList<DefiningLoader> batchLoaders;
    private ArrayList<Class<?>> arr;
    private LinkedList<Class<?>> llist;
    private HashMap<Integer, Class<?>> hmap;
    private ArrayList<Class<?>[]> chunks;
    private Class<?>[] curChunk;

    MetaLeakMech(int variant, String tag) {
        this.variant = variant;
        this.tag = tag;
    }

    private void ensureInit(Ctx c) {
        if (init) {
            return;
        }
        init = true;
        churnBytes = Math.max(0, c.paramI("churnBytes", 30000));
        targetClasses = Math.max(1, c.paramI("targetClasses", 5000));
        payloadBytes = Math.max(64, c.paramI("payloadBytes", 3000));
        schedule = c.paramS("schedule", "linear");
        storage = c.paramS("storage", "arraylist");
        onsetSec = c.param("onsetSec", 0.0);
        endSpanSec = Math.max(60.0, c.param("endSpanSec", 1770.0));
        startNs = System.nanoTime();
        switch (storage) {
            case "arraylist":
            case "per_class_loader":
            case "loader_batches":
                arr = new ArrayList<>(Math.min(2048, targetClasses + 1));
                if ("loader_batches".equals(storage)) {
                    batchLoaders = new ArrayList<>();
                }
                break;
            case "linkedlist":
                llist = new LinkedList<>();
                break;
            case "hashmap":
                hmap = new HashMap<>(Math.min(16384, targetClasses * 2 + 1));
                break;
            case "chunked_arrays":
                chunks = new ArrayList<>();
                curChunk = new Class<?>[256];
                chunks.add(curChunk);
                break;
            default:
                throw new IllegalStateException("unknown metaspace storage " + storage);
        }
        if (!"per_class_loader".equals(storage) && !"loader_batches".equals(storage)) {
            sharedLoader = new DefiningLoader();
        }
    }

    private void store(Class<?> cls) {
        switch (storage) {
            case "arraylist":
            case "per_class_loader":
            case "loader_batches":
                arr.add(cls);
                break;
            case "linkedlist":
                llist.add(cls);
                break;
            case "hashmap":
                hmap.put(defined, cls);
                break;
            case "chunked_arrays":
                if (chunkPos >= 256) {
                    curChunk = new Class<?>[256];
                    chunks.add(curChunk);
                    chunkPos = 0;
                }
                curChunk[chunkPos++] = cls;
                break;
            default:
                break;
        }
    }

    private void defineOne() {
        String internal = "gen/L" + tag + "_" + defined;
        byte[] bytes = ClassGen.generate(internal, payloadBytes);
        String binary = internal.replace('/', '.');
        Class<?> cls;
        switch (storage) {
            case "per_class_loader": {
                DefiningLoader l = new DefiningLoader();
                cls = l.define(binary, bytes);
                break;
            }
            case "loader_batches": {
                if (batchLoader == null || inBatch >= batchSize) {
                    batchLoader = new DefiningLoader();
                    batchLoaders.add(batchLoader);
                    inBatch = 0;
                }
                cls = batchLoader.define(binary, bytes);
                inBatch++;
                break;
            }
            default:
                cls = sharedLoader.define(binary, bytes);
                break;
        }
        store(cls);
        defined++;
    }

    private double progress(double elapsed, double u) {
        switch (schedule) {
            case "delayed": {
                if (elapsed <= onsetSec) {
                    return 0.0;
                }
                return Math.min(1.0, (elapsed - onsetSec) / Math.max(1.0, endSpanSec - onsetSec));
            }
            case "bursts4":
                return Math.min(1.0, Math.ceil(u * 4.0) / 4.0);
            case "steps5":
                return Math.min(1.0, Math.ceil(u * 5.0) / 5.0);
            case "front":
                return 1.0 - (1.0 - u) * (1.0 - u);
            case "back":
                return u * u;
            case "sine":
                return u + 0.06 * Math.sin(4.0 * Math.PI * u);
            case "sawtooth_net": {
                double pos = u * endSpanSec;
                double block = 300.0;
                int full = (int) Math.floor(pos / block);
                double local = (pos - full * block) / block;
                double within;
                if (local < 0.5) {
                    within = local * block * 1.6;
                } else {
                    within = 0.5 * block * 1.6 + (local - 0.5) * block * 0.4;
                }
                return Math.min(1.0, (full * block + within) / endSpanSec);
            }
            default:
                return u;
        }
    }

    @Override
    public synchronized void onRequest(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        Churn.transientChurn(churnBytes);
    }

    @Override
    public synchronized void step(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        long now = System.nanoTime();
        double elapsed = (now - startNs) / 1e9;
        double u = Math.max(0.0, Math.min(1.0, elapsed / endSpanSec));
        double p = progress(elapsed, u);
        int want = (int) Math.floor(p * targetClasses + 1e-9);
        if (elapsed >= endSpanSec) {
            want = targetClasses;
        }
        if (want > targetClasses) {
            want = targetClasses;
        }
        while (defined < want) {
            defineOne();
        }
    }

    @Override
    public synchronized Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("variant", variant);
        m.put("targetClasses", targetClasses);
        m.put("definedClasses", defined);
        m.put("targetPayloadBytes", payloadBytes);
        m.put("schedule", schedule);
        m.put("storage", storage);
        return m;
    }
}
