package apps.a_bullet_straight_to_the_heart_controlling_stake;

import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Metaspace-domain mechanisms for the ABSTH controlling-stake corpus.
 *
 * Uses only a local template class ({@link AbsthMetaTemplate} and
 * {@link AbsthMetaTemplate2}) packaged in this same package. Leaks retain
 * child ClassLoaders and/or hidden Class objects strongly; benign variants
 * stop at a fixed class budget, rotate a bounded pool, or use an LRU cache.
 * None of the classes calls System.gc()/Runtime.gc().
 */
public final class AbsthMetaMech {

    private static final String NAME_A =
            "apps.a_bullet_straight_to_the_heart_controlling_stake.AbsthMetaTemplate";
    private static final String NAME_B =
            "apps.a_bullet_straight_to_the_heart_controlling_stake.AbsthMetaTemplate2";

    private AbsthMetaMech() {
    }

    private static byte[] loadTemplate(String which, Ctx c) {
        try {
            if ("B".equalsIgnoreCase(which)) {
                try (InputStream in = AbsthMetaTemplate2.class.getResourceAsStream("AbsthMetaTemplate2.class")) {
                    if (in == null) {
                        c.report("meta_template_b_missing", 1);
                        return null;
                    }
                    return in.readAllBytes();
                }
            }
            try (InputStream in = AbsthMetaTemplate.class.getResourceAsStream("AbsthMetaTemplate.class")) {
                if (in == null) {
                    c.report("meta_template_a_missing", 1);
                    return null;
                }
                return in.readAllBytes();
            }
        } catch (Throwable t) {
            c.report("meta_template_error", 1);
            return null;
        }
    }

    private static final class RetainingLoader extends ClassLoader {
        RetainingLoader() {
            super(ClassLoader.getPlatformClassLoader());
        }

        Class<?> define(String name, byte[] bytes) {
            Class<?> cls = defineClass(name, bytes, 0, bytes.length);
            resolveClass(cls);
            return cls;
        }
    }

    // -------------------------------------------------------- metaspace leaks

    /** Steady/delayed/bursty/accelerating hidden-class retention via defineHiddenClass. */
    public static final class HiddenLeak implements Mechanism {
        private final ArrayList<Class<?>> retained = new ArrayList<>();
        private byte[] template;
        private MethodHandles.Lookup lookup;
        private double ratePerSec = 3.0;
        private double burstRatePerSec = 0.0;
        private double growthPerSec2 = 0.0;
        private int delaySec = 0;
        private int burstPeriodSec = 0;
        private int burstSec = 0;
        private int maxClasses = 12000;
        private long startNs = -1;
        private long lastNs = 0;
        private long classesDone = 0;
        private double pending = 0.0;

        @Override
        public void start(Ctx c) {
            String templateName = c.paramS("template", "A");
            template = loadTemplate(templateName, c);
            lookup = MethodHandles.lookup();
            ratePerSec = Math.max(0.0, c.param("ratePerSec", c.param("classesPerSec", ratePerSec)));
            burstRatePerSec = Math.max(0.0, c.param("burstRatePerSec", burstRatePerSec));
            growthPerSec2 = Math.max(0.0, c.param("growthPerSec2", growthPerSec2));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            burstPeriodSec = Math.max(0, c.paramI("burstPeriodSec", burstPeriodSec));
            burstSec = Math.max(0, c.paramI("burstSec", burstSec));
            maxClasses = Math.max(1, c.paramI("maxClasses", maxClasses));
            startNs = -1;
            lastNs = 0;
            classesDone = 0;
            pending = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if (template == null || lookup == null) {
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
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                pending = 0.0;
                return;
            }
            if (classesDone >= maxClasses) {
                Mechanism.hold(retained);
                return;
            }
            double active = elapsed - delaySec;
            double rate = ratePerSec + growthPerSec2 * active;
            if (burstPeriodSec > 0 && burstSec > 0) {
                double phase = active % burstPeriodSec;
                if (phase < burstSec) {
                    rate = burstRatePerSec + growthPerSec2 * active;
                }
            }
            if (rate <= 0.0) {
                return;
            }
            pending += rate * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 8) {
                n = 8;
            }
            pending -= n;
            for (int i = 0; i < n && classesDone < maxClasses; i++) {
                try {
                    Class<?> hidden = lookup.defineHiddenClass(template, true).lookupClass();
                    retained.add(hidden);
                    classesDone++;
                } catch (Throwable t) {
                    c.report("meta_hidden_leak_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("hiddenClasses", classesDone, "delaySec", delaySec,
                    "ratePerSec", ratePerSec);
        }
    }

    /** Retained child ClassLoaders defining template class(es) A and/or B. */
    public static final class ClassLoaderLeak implements Mechanism {
        private final ArrayList<Object> retained = new ArrayList<>();
        private byte[] bytesA;
        private byte[] bytesB;
        private double ratePerSec = 2.0;
        private double burstRatePerSec = 0.0;
        private double growthPerSec2 = 0.0;
        private int delaySec = 0;
        private int burstPeriodSec = 0;
        private int burstSec = 0;
        private int classesPerLoader = 2;
        private int maxLoaders = 6000;
        private String templateMode = "AB";
        private long startNs = -1;
        private long lastNs = 0;
        private long loadersDone = 0;
        private long classesDone = 0;
        private double pending = 0.0;

        @Override
        public void start(Ctx c) {
            templateMode = c.paramS("template", "AB");
            if (templateMode.contains("A")) {
                bytesA = loadTemplate("A", c);
            }
            if (templateMode.contains("B")) {
                bytesB = loadTemplate("B", c);
            }
            ratePerSec = Math.max(0.0, c.param("ratePerSec", c.param("loadersPerSec", ratePerSec)));
            burstRatePerSec = Math.max(0.0, c.param("burstRatePerSec", burstRatePerSec));
            growthPerSec2 = Math.max(0.0, c.param("growthPerSec2", growthPerSec2));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            burstPeriodSec = Math.max(0, c.paramI("burstPeriodSec", burstPeriodSec));
            burstSec = Math.max(0, c.paramI("burstSec", burstSec));
            classesPerLoader = Math.max(1, Math.min(2, c.paramI("classesPerLoader", classesPerLoader)));
            maxLoaders = Math.max(1, c.paramI("maxLoaders", maxLoaders));
            startNs = -1;
            lastNs = 0;
            loadersDone = 0;
            classesDone = 0;
            pending = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if (bytesA == null && bytesB == null) {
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
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed < delaySec) {
                pending = 0.0;
                return;
            }
            if (loadersDone >= maxLoaders) {
                Mechanism.hold(retained);
                return;
            }
            double active = elapsed - delaySec;
            double rate = ratePerSec + growthPerSec2 * active;
            if (burstPeriodSec > 0 && burstSec > 0) {
                double phase = active % burstPeriodSec;
                if (phase < burstSec) {
                    rate = burstRatePerSec + growthPerSec2 * active;
                }
            }
            if (rate <= 0.0) {
                return;
            }
            pending += rate * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 4) {
                n = 4;
            }
            pending -= n;
            for (int i = 0; i < n && loadersDone < maxLoaders; i++) {
                try {
                    RetainingLoader loader = new RetainingLoader();
                    int defined = 0;
                    if (classesPerLoader >= 2) {
                        if (bytesA != null) {
                            Class<?> ca = loader.define(NAME_A, bytesA);
                            retained.add(ca);
                            defined++;
                        }
                        if (bytesB != null) {
                            Class<?> cb = loader.define(NAME_B, bytesB);
                            retained.add(cb);
                            defined++;
                        }
                    } else if (bytesA != null) {
                        Class<?> ca = loader.define(NAME_A, bytesA);
                        retained.add(ca);
                        defined++;
                    } else if (bytesB != null) {
                        Class<?> cb = loader.define(NAME_B, bytesB);
                        retained.add(cb);
                        defined++;
                    }
                    if (defined == 0) {
                        return;
                    }
                    retained.add(loader);
                    loadersDone++;
                    classesDone += defined;
                } catch (Throwable t) {
                    c.report("meta_classloader_leak_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("loaders", loadersDone, "classes", classesDone,
                    "retainedEntries", retained.size(), "delaySec", delaySec,
                    "ratePerSec", ratePerSec);
        }
    }

    /** Mixed hidden + ClassLoader leak. */
    public static final class MixedLeak implements Mechanism {
        private final ArrayList<Object> retained = new ArrayList<>();
        private byte[] bytesA;
        private byte[] bytesB;
        private MethodHandles.Lookup lookup;
        private double hiddenRatePerSec = 2.0;
        private double loadersPerSec = 1.0;
        private int classesPerLoader = 2;
        private int maxClasses = 12000;
        private long startNs = -1;
        private long lastNs = 0;
        private long hiddenDone = 0;
        private long loadersDone = 0;
        private long classesDone = 0;
        private double pendingHidden = 0.0;
        private double pendingLoaders = 0.0;

        @Override
        public void start(Ctx c) {
            bytesA = loadTemplate("A", c);
            bytesB = loadTemplate("B", c);
            lookup = MethodHandles.lookup();
            hiddenRatePerSec = Math.max(0.0, c.param("hiddenRatePerSec", hiddenRatePerSec));
            loadersPerSec = Math.max(0.0, c.param("loadersPerSec", loadersPerSec));
            classesPerLoader = Math.max(1, Math.min(2, c.paramI("classesPerLoader", classesPerLoader)));
            maxClasses = Math.max(1, c.paramI("maxClasses", maxClasses));
            startNs = -1;
            lastNs = 0;
            hiddenDone = 0;
            loadersDone = 0;
            classesDone = 0;
            pendingHidden = 0.0;
            pendingLoaders = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if (bytesA == null || lookup == null) {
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
            if (classesDone >= maxClasses) {
                Mechanism.hold(retained);
                return;
            }
            pendingHidden += hiddenRatePerSec * dt;
            pendingLoaders += loadersPerSec * dt;
            int nh = (int) Math.floor(pendingHidden);
            if (nh > 8) {
                nh = 8;
            }
            pendingHidden -= nh;
            for (int i = 0; i < nh && classesDone < maxClasses; i++) {
                try {
                    Class<?> hidden = lookup.defineHiddenClass(bytesA, true).lookupClass();
                    retained.add(hidden);
                    hiddenDone++;
                    classesDone++;
                } catch (Throwable t) {
                    c.report("meta_mixed_hidden_error", 1);
                    pendingHidden = 0.0;
                    return;
                }
            }
            int nl = (int) Math.floor(pendingLoaders);
            if (nl > 4) {
                nl = 4;
            }
            pendingLoaders -= nl;
            for (int i = 0; i < nl && classesDone < maxClasses; i++) {
                try {
                    RetainingLoader loader = new RetainingLoader();
                    Class<?> ca = loader.define(NAME_A, bytesA);
                    retained.add(ca);
                    classesDone++;
                    if (classesPerLoader >= 2 && bytesB != null) {
                        Class<?> cb = loader.define(NAME_B, bytesB);
                        retained.add(cb);
                        classesDone++;
                    }
                    retained.add(loader);
                    loadersDone++;
                } catch (Throwable t) {
                    c.report("meta_mixed_loader_error", 1);
                    pendingLoaders = 0.0;
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("hiddenClasses", hiddenDone, "loaders", loadersDone,
                    "totalClasses", classesDone);
        }
    }

    // ------------------------------------------------------ metaspace benign

    /** Bounded hidden-class warm-up: totalClasses created over warmupSec, then flat. */
    public static final class BoundedHiddenWarmup implements Mechanism {
        private final ArrayList<Class<?>> retained = new ArrayList<>();
        private byte[] template;
        private MethodHandles.Lookup lookup;
        private int totalClasses = 2500;
        private int warmupSec = 600;
        private long startNs = -1;
        private long lastNs = 0;
        private long classesDone = 0;
        private double pending = 0.0;

        @Override
        public void start(Ctx c) {
            template = loadTemplate(c.paramS("template", "A"), c);
            lookup = MethodHandles.lookup();
            totalClasses = Math.max(0, c.paramI("totalClasses", totalClasses));
            warmupSec = Math.max(1, c.paramI("warmupSec", warmupSec));
            startNs = -1;
            lastNs = 0;
            classesDone = 0;
            pending = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if (template == null || lookup == null || classesDone >= totalClasses) {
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
            double rate = totalClasses / (double) warmupSec;
            pending += rate * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 8) {
                n = 8;
            }
            pending -= n;
            for (int i = 0; i < n && classesDone < totalClasses; i++) {
                try {
                    Class<?> hidden = lookup.defineHiddenClass(template, true).lookupClass();
                    retained.add(hidden);
                    classesDone++;
                } catch (Throwable t) {
                    c.report("meta_warmup_hidden_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("hiddenClasses", classesDone, "totalClasses", totalClasses,
                    "warmupSec", warmupSec);
        }
    }

    /** Bounded ClassLoader warm-up: fixed number of loaders, then flat. */
    public static final class BoundedLoaderWarmup implements Mechanism {
        private final ArrayList<Object> retained = new ArrayList<>();
        private byte[] bytesA;
        private byte[] bytesB;
        private int totalLoaders = 1200;
        private int classesPerLoader = 2;
        private int warmupSec = 600;
        private String templateMode = "A";
        private long startNs = -1;
        private long lastNs = 0;
        private long loadersDone = 0;
        private double pending = 0.0;

        @Override
        public void start(Ctx c) {
            templateMode = c.paramS("template", "A");
            if (templateMode.contains("A")) {
                bytesA = loadTemplate("A", c);
            }
            if (templateMode.contains("B")) {
                bytesB = loadTemplate("B", c);
            }
            totalLoaders = Math.max(0, c.paramI("totalLoaders", totalLoaders));
            classesPerLoader = Math.max(1, Math.min(2, c.paramI("classesPerLoader", classesPerLoader)));
            warmupSec = Math.max(1, c.paramI("warmupSec", warmupSec));
            startNs = -1;
            lastNs = 0;
            loadersDone = 0;
            pending = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if ((bytesA == null && bytesB == null) || loadersDone >= totalLoaders) {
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
            double rate = totalLoaders / (double) warmupSec;
            pending += rate * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 4) {
                n = 4;
            }
            pending -= n;
            for (int i = 0; i < n && loadersDone < totalLoaders; i++) {
                try {
                    RetainingLoader loader = new RetainingLoader();
                    if (classesPerLoader >= 2) {
                        if (bytesA != null) {
                            retained.add(loader.define(NAME_A, bytesA));
                        }
                        if (bytesB != null) {
                            retained.add(loader.define(NAME_B, bytesB));
                        }
                    } else if (bytesA != null) {
                        retained.add(loader.define(NAME_A, bytesA));
                    } else if (bytesB != null) {
                        retained.add(loader.define(NAME_B, bytesB));
                    }
                    retained.add(loader);
                    loadersDone++;
                } catch (Throwable t) {
                    c.report("meta_warmup_loader_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("loaders", loadersDone, "totalLoaders", totalLoaders,
                    "classesPerLoader", classesPerLoader, "warmupSec", warmupSec);
        }
    }

    /** Bounded ClassLoader cache with FIFO eviction and a hard total creation cap. */
    public static final class BoundedLoaderCache implements Mechanism {
        private final LinkedHashMap<Long, RetainingLoader> cache = new LinkedHashMap<>();
        private byte[] bytesA;
        private int cacheCapacity = 300;
        private int totalLoaders = 3000;
        private double loadersPerSec = 8.0;
        private long startNs = -1;
        private long lastNs = 0;
        private long created = 0;
        private long evicted = 0;
        private double pending = 0.0;

        @Override
        public void start(Ctx c) {
            bytesA = loadTemplate(c.paramS("template", "A"), c);
            cacheCapacity = Math.max(1, c.paramI("cacheCapacity", cacheCapacity));
            totalLoaders = Math.max(0, c.paramI("totalLoaders", totalLoaders));
            loadersPerSec = Math.max(0.01, c.param("loadersPerSec", loadersPerSec));
            startNs = -1;
            lastNs = 0;
            created = 0;
            evicted = 0;
            pending = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if (bytesA == null || created >= totalLoaders) {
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
            pending += loadersPerSec * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 4) {
                n = 4;
            }
            pending -= n;
            for (int i = 0; i < n && created < totalLoaders; i++) {
                try {
                    RetainingLoader loader = new RetainingLoader();
                    loader.define(NAME_A, bytesA);
                    long id = created + 1;
                    cache.put(id, loader);
                    created++;
                    while (cache.size() > cacheCapacity) {
                        Iterator<Map.Entry<Long, RetainingLoader>> it = cache.entrySet().iterator();
                        if (!it.hasNext()) {
                            break;
                        }
                        it.next();
                        it.remove();
                        evicted++;
                    }
                } catch (Throwable t) {
                    c.report("meta_cache_loader_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(cache);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("created", created, "cached", cache.size(), "evicted", evicted,
                    "cacheCapacity", cacheCapacity, "totalLoaders", totalLoaders);
        }
    }

    /** No dynamic class loading beyond BaseChurn (stable class set). */
    public static final class StableClasses implements Mechanism {
        @Override
        public Map<String, Object> stats() {
            return Map.of("dynamicClasses", 0);
        }
    }

    /** Continuous bounded hidden-class pool rotation: keep only maxRetained newest classes. */
    public static final class BoundedHiddenPoolRotate implements Mechanism {
        private final ArrayDeque<Class<?>> retained = new ArrayDeque<>();
        private byte[] template;
        private MethodHandles.Lookup lookup;
        private int batchSize = 10;
        private int batchEverySec = 20;
        private int maxRetained = 100;
        private int maxBatches = 90;
        private long startNs = -1;
        private long batchesDone = 0;
        private long classesCreated = 0;

        @Override
        public void start(Ctx c) {
            template = loadTemplate(c.paramS("template", "A"), c);
            lookup = MethodHandles.lookup();
            batchSize = Math.max(1, c.paramI("batchSize", batchSize));
            batchEverySec = Math.max(1, c.paramI("batchEverySec", batchEverySec));
            maxRetained = Math.max(1, c.paramI("maxRetained", maxRetained));
            maxBatches = Math.max(1, c.paramI("maxBatches", maxBatches));
            startNs = -1;
            batchesDone = 0;
            classesCreated = 0;
        }

        @Override
        public void step(Ctx c) {
            if (template == null || lookup == null || batchesDone >= maxBatches) {
                return;
            }
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = Math.min(maxBatches, (long) Math.floor(elapsed / batchEverySec) + 1);
            while (batchesDone < due) {
                for (int i = 0; i < batchSize; i++) {
                    try {
                        Class<?> hidden = lookup.defineHiddenClass(template, true).lookupClass();
                        retained.addLast(hidden);
                        classesCreated++;
                    } catch (Throwable t) {
                        c.report("meta_rotate_error", 1);
                        return;
                    }
                }
                batchesDone++;
                while (retained.size() > maxRetained) {
                    retained.pollFirst();
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("batches", batchesDone, "classesCreated", classesCreated,
                    "retainedClasses", retained.size(), "maxRetained", maxRetained);
        }
    }

    /** Epoch-based loader set replacement; creation stops after epochs * epochPeriodSec. */
    public static final class EpochLoaderRotation implements Mechanism {
        private ArrayList<Object> current = new ArrayList<>();
        private byte[] bytesA;
        private int epochPeriodSec = 300;
        private int loadersPerEpoch = 400;
        private int epochs = 4;
        private long startNs = -1;
        private long lastNs = 0;
        private int currentEpoch = -1;
        private long createdInEpoch = 0;
        private long totalCreated = 0;
        private double pending = 0.0;

        @Override
        public void start(Ctx c) {
            bytesA = loadTemplate("A", c);
            epochPeriodSec = Math.max(10, c.paramI("epochPeriodSec", epochPeriodSec));
            loadersPerEpoch = Math.max(1, c.paramI("loadersPerEpoch", loadersPerEpoch));
            epochs = Math.max(1, c.paramI("epochs", epochs));
            startNs = -1;
            lastNs = 0;
            currentEpoch = -1;
            createdInEpoch = 0;
            totalCreated = 0;
            pending = 0.0;
            current = new ArrayList<>();
        }

        @Override
        public void step(Ctx c) {
            if (bytesA == null) {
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
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed >= (double) epochPeriodSec * epochs) {
                Mechanism.hold(current);
                return;
            }
            int epochIdx = (int) Math.floor(elapsed / epochPeriodSec);
            if (epochIdx != currentEpoch) {
                currentEpoch = epochIdx;
                current = new ArrayList<>();
                createdInEpoch = 0;
                pending = 0.0;
            }
            double rate = loadersPerEpoch / (double) epochPeriodSec;
            pending += rate * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 4) {
                n = 4;
            }
            pending -= n;
            for (int i = 0; i < n && createdInEpoch < loadersPerEpoch; i++) {
                try {
                    RetainingLoader loader = new RetainingLoader();
                    current.add(loader.define(NAME_A, bytesA));
                    current.add(loader);
                    createdInEpoch++;
                    totalCreated++;
                } catch (Throwable t) {
                    c.report("meta_epoch_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(current);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("epoch", currentEpoch, "createdInEpoch", createdInEpoch,
                    "totalCreated", totalCreated, "epochs", epochs);
        }
    }

    /** Bounded bursty warm-up: bursts x burstSize hidden classes, then flat. */
    public static final class BoundedWarmupBursty implements Mechanism {
        private final ArrayList<Class<?>> retained = new ArrayList<>();
        private byte[] template;
        private MethodHandles.Lookup lookup;
        private int bursts = 6;
        private int burstSize = 350;
        private int burstEverySec = 120;
        private int burstSpreadSec = 10;
        private long startNs = -1;
        private long lastNs = 0;
        private int currentBurst = -1;
        private int createdInBurst = 0;
        private long totalCreated = 0;
        private long targetTotal = 0;
        private double pending = 0.0;

        @Override
        public void start(Ctx c) {
            template = loadTemplate(c.paramS("template", "A"), c);
            lookup = MethodHandles.lookup();
            bursts = Math.max(1, c.paramI("bursts", bursts));
            burstSize = Math.max(1, c.paramI("burstSize", burstSize));
            burstEverySec = Math.max(2, c.paramI("burstEverySec", burstEverySec));
            burstSpreadSec = Math.max(1, Math.min(burstEverySec, c.paramI("burstSpreadSec", burstSpreadSec)));
            startNs = -1;
            lastNs = 0;
            currentBurst = -1;
            createdInBurst = 0;
            totalCreated = 0;
            targetTotal = (long) bursts * burstSize;
            pending = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if (template == null || lookup == null || totalCreated >= targetTotal) {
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
            double elapsed = (now - startNs) / 1_000_000_000.0;
            if (elapsed >= (double) bursts * burstEverySec) {
                Mechanism.hold(retained);
                return;
            }
            int idx = (int) Math.floor(elapsed / burstEverySec);
            double phase = elapsed - idx * (double) burstEverySec;
            if (idx != currentBurst) {
                currentBurst = idx;
                createdInBurst = 0;
                pending = 0.0;
            }
            if (phase >= burstSpreadSec) {
                return;
            }
            double rate = burstSize / (double) burstSpreadSec;
            pending += rate * dt;
            int n = (int) Math.floor(pending);
            if (n <= 0) {
                return;
            }
            if (n > 8) {
                n = 8;
            }
            pending -= n;
            for (int i = 0; i < n && createdInBurst < burstSize && totalCreated < targetTotal; i++) {
                try {
                    Class<?> hidden = lookup.defineHiddenClass(template, true).lookupClass();
                    retained.add(hidden);
                    createdInBurst++;
                    totalCreated++;
                } catch (Throwable t) {
                    c.report("meta_bursty_warmup_error", 1);
                    pending = 0.0;
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("burstsDone", currentBurst + 1, "totalCreated", totalCreated,
                    "targetTotal", targetTotal, "burstSize", burstSize);
        }
    }

    /** Combined bounded warm-up: hidden classes + bounded loader cache, then flat. */
    public static final class MixedWarmupCache implements Mechanism {
        private final ArrayList<Class<?>> hiddenRetained = new ArrayList<>();
        private final LinkedHashMap<Long, RetainingLoader> loaderCache = new LinkedHashMap<>();
        private byte[] bytesA;
        private MethodHandles.Lookup lookup;
        private int hiddenTotal = 1800;
        private int hiddenWarmupSec = 450;
        private int loaderTotal = 1200;
        private int loaderWarmupSec = 450;
        private int loaderCacheCapacity = 200;
        private long startNs = -1;
        private long lastNs = 0;
        private long hiddenDone = 0;
        private long loadersDone = 0;
        private long loadersEvicted = 0;
        private double pendingHidden = 0.0;
        private double pendingLoaders = 0.0;

        @Override
        public void start(Ctx c) {
            bytesA = loadTemplate("A", c);
            lookup = MethodHandles.lookup();
            hiddenTotal = Math.max(0, c.paramI("hiddenTotal", hiddenTotal));
            hiddenWarmupSec = Math.max(1, c.paramI("hiddenWarmupSec", hiddenWarmupSec));
            loaderTotal = Math.max(0, c.paramI("loaderTotal", loaderTotal));
            loaderWarmupSec = Math.max(1, c.paramI("loaderWarmupSec", loaderWarmupSec));
            loaderCacheCapacity = Math.max(1, c.paramI("loaderCacheCapacity", loaderCacheCapacity));
            startNs = -1;
            lastNs = 0;
            hiddenDone = 0;
            loadersDone = 0;
            loadersEvicted = 0;
            pendingHidden = 0.0;
            pendingLoaders = 0.0;
        }

        @Override
        public void step(Ctx c) {
            if (bytesA == null || lookup == null) {
                return;
            }
            if (hiddenDone >= hiddenTotal && loadersDone >= loaderTotal) {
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
            if (hiddenDone < hiddenTotal) {
                pendingHidden += (hiddenTotal / (double) hiddenWarmupSec) * dt;
                int nh = (int) Math.floor(pendingHidden);
                if (nh > 8) {
                    nh = 8;
                }
                pendingHidden -= nh;
                for (int i = 0; i < nh && hiddenDone < hiddenTotal; i++) {
                    try {
                        hiddenRetained.add(lookup.defineHiddenClass(bytesA, true).lookupClass());
                        hiddenDone++;
                    } catch (Throwable t) {
                        c.report("meta_mixed_warmup_hidden_error", 1);
                        pendingHidden = 0.0;
                        break;
                    }
                }
            }
            if (loadersDone < loaderTotal) {
                pendingLoaders += (loaderTotal / (double) loaderWarmupSec) * dt;
                int nl = (int) Math.floor(pendingLoaders);
                if (nl > 4) {
                    nl = 4;
                }
                pendingLoaders -= nl;
                for (int i = 0; i < nl && loadersDone < loaderTotal; i++) {
                    try {
                        RetainingLoader loader = new RetainingLoader();
                        loader.define(NAME_A, bytesA);
                        long id = loadersDone + 1;
                        loaderCache.put(id, loader);
                        loadersDone++;
                        while (loaderCache.size() > loaderCacheCapacity) {
                            Iterator<Map.Entry<Long, RetainingLoader>> it = loaderCache.entrySet().iterator();
                            if (!it.hasNext()) {
                                break;
                            }
                            it.next();
                            it.remove();
                            loadersEvicted++;
                        }
                    } catch (Throwable t) {
                        c.report("meta_mixed_warmup_loader_error", 1);
                        pendingLoaders = 0.0;
                        break;
                    }
                }
            }
            Mechanism.hold(hiddenRetained);
            Mechanism.hold(loaderCache);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("hiddenClasses", hiddenDone, "loadersCreated", loadersDone,
                    "loadersCached", loaderCache.size(), "loadersEvicted", loadersEvicted);
        }
    }
}
