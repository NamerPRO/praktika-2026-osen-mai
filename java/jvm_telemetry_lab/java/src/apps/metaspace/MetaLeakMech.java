package apps.metaspace;

import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Механизмы для отдельного пакета сценариев Metaspace.
 *
 * <p>Все механизмы работают только со стандартными API JDK, не вызывают
 * System.gc()/Full GC, не компилируют Java-исходники во время прогона и не
 * создают временных файлов. Байткод {@link MetaTemplate} читается из classpath
 * один раз и переиспользуется. Это даёт чистый сигнал в Metaspace при
 * стабильной куче.</p>
 */
public final class MetaLeakMech {

    private static final String TEMPLATE_NAME = "apps.metaspace.MetaTemplate";
    private static final String TEMPLATE_RESOURCE = "MetaTemplate.class";

    private MetaLeakMech() {
    }

    private static byte[] loadTemplate(Ctx c) {
        try (InputStream in = MetaTemplate.class.getResourceAsStream(TEMPLATE_RESOURCE)) {
            if (in == null) {
                c.report("metaspace_template_missing", 1);
                return null;
            }
            return in.readAllBytes();
        } catch (Throwable t) {
            c.report("metaspace_template_error", 1);
            return null;
        }
    }

    private static void churn(Ctx c) {
        int kib = c.paramI("churnKiB", 24);
        if (kib > 0) {
            byte[] b = new byte[kib * 1024];
            b[0] = (byte) 1;
            Mechanism.hold(b);
        }
    }

    /** Дочерний загрузчик, определяющий ровно один класс шаблона. */
    private static final class RetainingLoader extends ClassLoader {
        RetainingLoader() {
            super(ClassLoader.getPlatformClassLoader());
        }

        Class<?> defineTemplate(byte[] bytes) {
            Class<?> cls = defineClass(TEMPLATE_NAME, bytes, 0, bytes.length);
            resolveClass(cls);
            return cls;
        }
    }

    /**
     * Утечка ClassLoader: каждый шаг создаёт новый дочерний загрузчик с
     * загруженным классом, который навсегда остаётся в списке удержания.
     */
    public static final class ClassLoaderLeak implements Mechanism {
        private final List<Object> retained = new ArrayList<>();
        private byte[] template;
        private int classesPerSec = 10;
        private int delaySec = 0;
        private int burstPeriodSec = 0;
        private int burstSec = 0;
        private int burstMultiplier = 1;
        private int maxClasses = 60000;
        private long startNs = -1;
        private long batchesDone = 0;
        private long classesDone = 0;

        @Override
        public void start(Ctx c) {
            template = loadTemplate(c);
            classesPerSec = Math.max(1, c.paramI("classesPerSec", classesPerSec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            burstPeriodSec = Math.max(0, c.paramI("burstPeriodSec", burstPeriodSec));
            burstSec = Math.max(0, c.paramI("burstSec", burstSec));
            burstMultiplier = Math.max(1, c.paramI("burstMultiplier", burstMultiplier));
            maxClasses = Math.max(1, c.paramI("maxClasses", maxClasses));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
        }

        @Override
        public void step(Ctx c) {
            if (template == null) {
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
            long due = (long) Math.floor(elapsed - delaySec) + 1;
            while (batchesDone < due && classesDone < maxClasses) {
                int batch = classesPerSec;
                if (burstPeriodSec > 0 && burstSec > 0) {
                    double phase = (elapsed - delaySec) % burstPeriodSec;
                    if (phase < burstSec) {
                        batch = classesPerSec * burstMultiplier;
                    }
                }
                int remaining = (int) Math.min(Integer.MAX_VALUE, maxClasses - classesDone);
                batch = Math.min(batch, remaining);
                for (int i = 0; i < batch; i++) {
                    try {
                        RetainingLoader loader = new RetainingLoader();
                        Class<?> cls = loader.defineTemplate(template);
                        Class.forName(TEMPLATE_NAME, true, loader);
                        retained.add(loader);
                        retained.add(cls);
                        classesDone++;
                    } catch (Throwable t) {
                        c.report("metaspace_classloader_error", 1);
                        return;
                    }
                }
                batchesDone++;
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "classes", classesDone,
                    "loaders", retained.size() / 2,
                    "delaySec", delaySec,
                    "maxClasses", maxClasses);
        }
    }

    /**
     * Утечка hidden-классов (аналог удержания lambda/proxy-классов):
     * MethodHandles.Lookup.defineHiddenClass создаёт новый класс на каждый
     * вызов; удерживаем Class-объекты, поэтому метаданные не выгружаются.
     */
    public static final class HiddenClassLeak implements Mechanism {
        private final List<Class<?>> retained = new ArrayList<>();
        private byte[] template;
        private MethodHandles.Lookup lookup;
        private int baseClassesPerBatch = 8;
        private double growthPerBatch = 0.0;
        private int batchEverySec = 1;
        private int delaySec = 0;
        private int maxPerBatch = 2000;
        private int maxClasses = 60000;
        private long startNs = -1;
        private long batchesDone = 0;
        private long classesDone = 0;

        @Override
        public void start(Ctx c) {
            template = loadTemplate(c);
            lookup = MethodHandles.lookup();
            baseClassesPerBatch = Math.max(0, c.paramI("baseClassesPerBatch", baseClassesPerBatch));
            growthPerBatch = c.param("growthPerBatch", growthPerBatch);
            batchEverySec = Math.max(1, c.paramI("batchEverySec", batchEverySec));
            delaySec = Math.max(0, c.paramI("delaySec", delaySec));
            maxPerBatch = Math.max(1, c.paramI("maxPerBatch", maxPerBatch));
            maxClasses = Math.max(1, c.paramI("maxClasses", maxClasses));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
        }

        @Override
        public void step(Ctx c) {
            if (template == null || lookup == null) {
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
            long due = (long) Math.floor((elapsed - delaySec) / batchEverySec) + 1;
            while (batchesDone < due && classesDone < maxClasses) {
                double raw = baseClassesPerBatch + growthPerBatch * batchesDone;
                int batch = (int) Math.round(Math.max(0.0, Math.min(maxPerBatch, raw)));
                int remaining = (int) Math.min(Integer.MAX_VALUE, maxClasses - classesDone);
                batch = Math.min(batch, remaining);
                for (int i = 0; i < batch; i++) {
                    try {
                        Class<?> hidden = lookup.defineHiddenClass(template, true).lookupClass();
                        retained.add(hidden);
                        classesDone++;
                    } catch (Throwable t) {
                        c.report("metaspace_hidden_error", 1);
                        return;
                    }
                }
                batchesDone++;
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "hiddenClasses", classesDone,
                    "batches", batchesDone,
                    "delaySec", delaySec,
                    "maxClasses", maxClasses);
        }
    }

    /**
     * Benign-прогрев: ограниченное число классов создаётся за первые
     * warmupSec секунд, затем загрузка прекращается и Metaspace выходит на
     * плато. Классы удерживаются, чтобы исключить ложный рост после плато.
     */
    public static final class BoundedWarmup implements Mechanism {
        private final List<Class<?>> retained = new ArrayList<>();
        private byte[] template;
        private MethodHandles.Lookup lookup;
        private int totalClasses = 256;
        private int warmupSec = 120;
        private long startNs = -1;
        private long classesDone = 0;

        @Override
        public void start(Ctx c) {
            template = loadTemplate(c);
            lookup = MethodHandles.lookup();
            totalClasses = Math.max(0, c.paramI("totalClasses", totalClasses));
            warmupSec = Math.max(1, c.paramI("warmupSec", warmupSec));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
        }

        @Override
        public void step(Ctx c) {
            if (template == null || lookup == null || classesDone >= totalClasses) {
                return;
            }
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = Math.min(totalClasses,
                    (long) Math.floor(elapsed * totalClasses / warmupSec) + 1);
            while (classesDone < due) {
                try {
                    Class<?> hidden = lookup.defineHiddenClass(template, true).lookupClass();
                    retained.add(hidden);
                    classesDone++;
                } catch (Throwable t) {
                    c.report("metaspace_warmup_error", 1);
                    return;
                }
            }
            Mechanism.hold(retained);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "hiddenClasses", classesDone,
                    "totalClasses", totalClasses,
                    "warmupSec", warmupSec);
        }
    }

    /**
     * Benign-кэш загрузчиков: всего создаётся не более totalLoaders, а в
     * LRU-кэше одновременно удерживается не более cacheCapacity. После
     * исчерпания totalLoaders новые классы не создаются.
     */
    public static final class BoundedLoaderCache implements Mechanism {
        private final Deque<RetainingLoader> cache = new ArrayDeque<>();
        private byte[] template;
        private int cacheCapacity = 16;
        private int totalLoaders = 64;
        private int loadersPerSec = 4;
        private long startNs = -1;
        private long batchesDone = 0;
        private long created = 0;
        private long evicted = 0;

        @Override
        public void start(Ctx c) {
            template = loadTemplate(c);
            cacheCapacity = Math.max(1, c.paramI("cacheCapacity", cacheCapacity));
            totalLoaders = Math.max(0, c.paramI("totalLoaders", totalLoaders));
            loadersPerSec = Math.max(1, c.paramI("loadersPerSec", loadersPerSec));
        }

        @Override
        public void onRequest(Ctx c) {
            churn(c);
        }

        @Override
        public void step(Ctx c) {
            if (template == null || created >= totalLoaders) {
                return;
            }
            long now = System.nanoTime();
            if (startNs < 0) {
                startNs = now;
            }
            double elapsed = (now - startNs) / 1_000_000_000.0;
            long due = (long) Math.floor(elapsed) + 1;
            while (batchesDone < due && created < totalLoaders) {
                int batch = (int) Math.min(loadersPerSec, totalLoaders - created);
                for (int i = 0; i < batch; i++) {
                    try {
                        RetainingLoader loader = new RetainingLoader();
                        loader.defineTemplate(template);
                        Class.forName(TEMPLATE_NAME, true, loader);
                        cache.addLast(loader);
                        created++;
                        while (cache.size() > cacheCapacity) {
                            cache.removeFirst();
                            evicted++;
                        }
                    } catch (Throwable t) {
                        c.report("metaspace_cache_error", 1);
                        return;
                    }
                }
                batchesDone++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of(
                    "createdLoaders", created,
                    "cachedLoaders", cache.size(),
                    "evictedLoaders", evicted,
                    "cacheCapacity", cacheCapacity,
                    "totalLoaders", totalLoaders);
        }
    }

    /** Benign-контроль: новых классов нет, только короткоживущий heap-churn. */
    public static final class StableClasses implements Mechanism {
        private long requests = 0;

        @Override
        public void onRequest(Ctx c) {
            churn(c);
            requests++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("requests", requests);
        }
    }
}
