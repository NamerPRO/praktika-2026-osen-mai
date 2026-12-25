package lab.appkit.mech;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.SoftReference;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedList;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.Queue;
import java.util.Set;
import java.util.Timer;
import java.util.TimerTask;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Библиотека механизмов утечек и истощений ресурсов, воспроизводящих сценарии из
 * документа «виды-утечек.docx». Каждый класс — самостоятельный воспроизводимый
 * механизм; приложения комбинируют их с различными параметрами и профилями.
 *
 * <p>Классификация сохраняет терминологию исходного документа и различает:
 * удержание ненужных объектов, неограниченный рост структур, утечки потоков и
 * ресурсов, накопление вне-кучных объектов, фрагментацию, входные данные и
 * истощение ресурсов (не являющееся утечкой памяти).</p>
 */
public final class Leaks {

    private Leaks() {
    }

    private static final AtomicLong COUNTER = new AtomicLong();

    // =====================================================================
    // 2. Удержание объектов на стеке и в области видимости
    // =====================================================================

    /** 2.1 Долгоживущий стековый фрейм (Long Stack Frame). */
    public static final class LongStackFrame implements Mechanism {
        private static final List<Object> SINK = new ArrayList<>();
        private volatile long bigBytes = 8L * 1024 * 1024;
        private volatile long slowMs = 400;

        @Override
        public void start(Ctx c) {
            bigBytes = (long) c.param("dtoMiB", 8.0) * 1024 * 1024;
            slowMs = (long) c.param("slowMs", 400.0);
        }

        @Override
        public void onRequest(Ctx c) {
            Object dto = new byte[(int) Math.min(Integer.MAX_VALUE, bigBytes)];
            // Используются лишь пара полей — но ссылка живёт до выхода из метода.
            Modulation.touch(dto);
            if (slowMs > 0) {
                try {
                    Thread.sleep(slowMs);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
            SINK.add(String.valueOf(Modulation.hash(dto)));
            if (SINK.size() > 64) {
                SINK.remove(0);
            }
            Mechanism.hold(dto);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("inFlightSink", SINK.size());
        }
    }

    /** 2.2 Неявная ссылка нестатического внутреннего класса (Inner Class Reference). */
    public static final class InnerClassReference implements Mechanism {
        private static final List<Object> RETAINED = new ArrayList<>();
        private int dataBytes = 32 * 1024 * 1024;

        public final class Picker {
            public String pick(long id) {
                // v9: ОБРАЩЕНИЕ к внешнему экземпляру => javac сгенерирует this$0.
                // Без этого (Java 18+) поле this$0 отсутствует и outer не удерживается.
                return "picked-" + id + ":" + (catalog.length & 0x1);
            }
        }

        private final byte[] catalog;

        public InnerClassReference() {
            this.catalog = new byte[0];
        }

        private InnerClassReference(int dataBytes) {
            this.catalog = new byte[Math.max(1, dataBytes)];
        }

        @Override
        public void start(Ctx c) {
            int b = c.paramI("warehouseBytes", -1);
            if (b >= 0) {
                dataBytes = Math.max(1, b);
            } else {
                int kib = c.paramI("warehouseKiB", -1);
                dataBytes = kib >= 0 ? kib * 1024 : c.paramI("warehouseMiB", 32) * 1024 * 1024;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            InnerClassReference outer = new InnerClassReference(dataBytes);
            Picker p = outer.new Picker();     // неявно держит this$0 -> catalog
            RETAINED.add(p);
            Modulation.touch(outer.catalog);
            Mechanism.hold(RETAINED);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retainedPickers", RETAINED.size());
        }
    }

    /** 2.3 Завершающие хуки JVM (Shutdown Hook). */
    public static final class ShutdownHookLeak implements Mechanism {
        private static final AtomicInteger HOOKS = new AtomicInteger();

        @Override
        public void onRequest(Ctx c) {
            int bytes = c.paramI("cacheBytes", -1);
            int kib = c.paramI("cacheKiB", -1);
            byte[] cache = bytes >= 0 ? new byte[Math.max(1, bytes)]
                    : kib >= 0 ? new byte[Math.max(1, kib) * 1024]
                    : new byte[c.paramI("cacheMiB", 24) * 1024 * 1024];
            Modulation.touch(cache);
            try {
                Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                    int n = cache.length;
                    Mechanism.hold(n);
                }, "hook-" + COUNTER.incrementAndGet()));
                HOOKS.incrementAndGet();
            } catch (IllegalStateException e) {
                // JVM уже завершается — регистрация хука невозможна.
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("registeredHooks", HOOKS.get());
        }
    }

    // =====================================================================
    // 3. Коллекции и структуры данных
    // =====================================================================

    /** 3.1 Представление subList (SubList View). */
    public static final class SubListView implements Mechanism {
        private static final List<Object> VIEWS = new ArrayList<>();
        private final List<byte[]> allEvents = new ArrayList<>();
        private int eventKiB = 8;

        @Override
        public void start(Ctx c) {
            eventKiB = c.paramI("eventKiB", 8);
        }

        @Override
        public void onRequest(Ctx c) {
            int perRequest = c.paramI("eventsPerRequest", 4);
            for (int i = 0; i < perRequest; i++) {
                allEvents.add(new byte[eventKiB * 1024]);
            }
            int size = allEvents.size();
            int from = Math.max(0, size - 10);
            List<byte[]> last10 = allEvents.subList(from, size);   // VIEW держит ВЕСЬ allEvents
            VIEWS.add(last10);
            if (VIEWS.size() > 4096) {
                VIEWS.remove(0);
            }
            Mechanism.hold(last10);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("views", VIEWS.size(), "retainedParentLists", VIEWS.size());
        }
    }

    /** 3.2 Узлы DOM-дерева (XML DOM Nodes). */
    public static final class XmlDomNodes implements Mechanism {
        private static final List<Object> NODES = new ArrayList<>();
        private int nodesPerRequest = 50;

        @Override
        public void start(Ctx c) {
            nodesPerRequest = c.paramI("nodesPerRequest", 50);
        }

        @Override
        public void onRequest(Ctx c) {
            // Синтетическое «дерево»: список узлов держит родителя (весь документ).
            // Размер документа — реальный «рычаг» утечки; documentKiB/documentBytes
            // добавлены для калибровки (по умолчанию 400 KiB).
            int docBytes = c.paramI("documentBytes", -1);
            int docKiB = c.paramI("documentKiB", -1);
            int docSize = docBytes >= 0 ? Math.max(1, docBytes)
                    : docKiB >= 0 ? Math.max(1, docKiB) * 1024 : 400 * 1024;
            XmlNode document = new XmlNode("document", docSize);
            for (int i = 0; i < nodesPerRequest; i++) {
                XmlNode child = new XmlNode("sku", 0);
                child.parent = document;
                NODES.add(child);   // узел удерживает родителя -> весь документ
            }
            if (NODES.size() > 200_000) {
                NODES.remove(0);
            }
        }

        private static final class XmlNode {
            final String name;
            final byte[] payload;
            XmlNode parent;

            XmlNode(String name, int payloadBytes) {
                this.name = name;
                this.payload = new byte[payloadBytes];
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retainedNodes", NODES.size());
        }
    }

    /** 3.3 Неограниченная коллекция ключей (Unbounded Key Set). */
    public static final class UnboundedKeySet implements Mechanism {
        private static final Set<String> SEEN = new HashSet<>();

        @Override
        public void onRequest(Ctx c) {
            int n = c.paramI("keysPerRequest", 20);
            int keyChars = c.paramI("keyChars", 0);
            for (int i = 0; i < n; i++) {
                String key = "req-" + c.rng().nextLong() + "-" + COUNTER.incrementAndGet();
                if (keyChars > key.length()) {
                    key = key + "x".repeat(keyChars - key.length());
                }
                SEEN.add(key);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("keys", SEEN.size());
        }
    }

    // =====================================================================
    // 4. ThreadLocal и пулы потоков
    // =====================================================================

    /** 4.1 ThreadLocal на переиспользуемых потоках. */
    public static final class ThreadLocalReused implements Mechanism {
        private static final ThreadLocal<byte[]> CTX = new ThreadLocal<>();

        @Override
        public void onRequest(Ctx c) {
            int kib = c.paramI("contextKiB", 256);
            byte[] prev = CTX.get();
            if (prev == null || c.rng().nextInt(10) == 0) {
                CTX.set(new byte[kib * 1024]);   // remove() не вызывается (§docx 4.1)
            }
            Mechanism.hold(CTX.get());
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("threadLocalHeldKiB", 256);
        }
    }

    /** 4.2 ThreadLocal-кэш в библиотеке и виртуальные потоки. */
    public static final class ThreadLocalVirtualThreads implements Mechanism {
        private static final ThreadLocal<byte[]> SCHEMA = new ThreadLocal<>();
        private final List<Thread> keptAlive = new ArrayList<>();

        @Override
        public void start(Ctx c) {
            int threads = c.paramI("threads", 200);
            for (int i = 0; i < threads; i++) {
                Thread t = Thread.ofVirtual().name("vt-" + i).start(() -> {
                    SCHEMA.set(new byte[c.paramI("schemaKiB", 100) * 1024]);
                    Mechanism.hold(SCHEMA.get());
                    while (!Thread.currentThread().isInterrupted()) {
                        try {
                            Thread.sleep(50);
                        } catch (InterruptedException e) {
                            return;
                        }
                    }
                });
                keptAlive.add(t);
            }
        }

        @Override
        public void onRequest(Ctx c) {
            // Каждый запрос порождает новый виртуальный поток со своей «схемой».
            Thread.ofVirtual().start(() -> {
                SCHEMA.set(new byte[c.paramI("schemaKiB", 100) * 1024]);
                Mechanism.hold(SCHEMA.get());
                try {
                    Thread.sleep(20);
                } catch (InterruptedException ignored) {
                    Thread.currentThread().interrupt();
                }
            });
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("pinnedThreads", keptAlive.size());
        }
    }

    /** 4.3 Утечка потоков пула (Thread Leak). */
    public static final class ThreadLeak implements Mechanism {
        private static final List<Object> POOLS = new ArrayList<>();
        private long reqCounter = 0;
        private long createdThreads = 0;

        @Override
        public void onRequest(Ctx c) {
            int everyN = Math.max(1, c.paramI("everyNRequests", 1));
            if ((reqCounter++ % everyN) != 0) {
                return;
            }
            int n = c.paramI("threadsPerRequest", 4);
            int maxThreads = Math.max(1, c.paramI("maxThreads", 100000));
            if (createdThreads + n > maxThreads) {
                return;
            }
            createdThreads += n;
            var pool = Executors.newFixedThreadPool(n, r -> {
                Thread t = new Thread(r, "leaked-" + COUNTER.incrementAndGet());
                t.setDaemon(false);
                return t;
            });
            for (int i = 0; i < n; i++) {
                pool.submit(() -> {
                    while (true) {
                        try {
                            Thread.sleep(1000);
                        } catch (InterruptedException e) {
                            return;
                        }
                    }
                });
            }
            // shutdown() забыт — потоки остаются жить (§docx 4.3).
            POOLS.add(pool);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("leakedPools", POOLS.size(),
                    "threads", Thread.activeCount());
        }
    }

    // =====================================================================
    // 5. Асинхронность и конкурентность
    // =====================================================================

    /** 5.1 Очередь асинхронных задач (Unbounded Async Queue). */
    public static final class UnboundedAsyncQueue implements Mechanism {
        private static final Queue<byte[]> QUEUE = new LinkedList<>();
        private static final AtomicInteger CONSUMERS = new AtomicInteger();
        private volatile boolean started;
        private volatile double consumerFrac = 0.2;
        private volatile long consumerMs = 5;

        @Override
        public void start(Ctx c) {
            consumerFrac = c.param("consumerFrac", 0.2);
            consumerMs = (long) c.param("consumerMs", 5.0);
            if (started) {
                return;
            }
            started = true;
            int consumers = c.paramI("consumers", 2);
            for (int i = 0; i < consumers; i++) {
                Thread t = new Thread(() -> {
                    while (!Thread.currentThread().isInterrupted()) {
                        synchronized (QUEUE) {
                            QUEUE.poll();
                        }
                        try {
                            Thread.sleep(Math.max(1, consumerMs));
                        } catch (InterruptedException e) {
                            return;
                        }
                    }
                }, "queue-consumer-" + i);
                t.setDaemon(true);
                t.start();
                CONSUMERS.incrementAndGet();
            }
        }

        @Override
        public void onRequest(Ctx c) {
            int bytes = c.paramI("payloadBytes", -1);
            if (bytes < 0) {
                int kib = c.paramI("payloadKiB", -1);
                bytes = kib >= 0 ? kib * 1024 : c.paramI("payloadMiB", 10) * 1024 * 1024;
            }
            int produced = (int) Math.max(1, Math.round(1.0 / Math.max(1e-6, consumerFrac)));
            for (int i = 0; i < produced; i++) {
                byte[] payload = new byte[bytes];
                Modulation.touch(payload);
                synchronized (QUEUE) {
                    QUEUE.add(payload);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("queueDepth", QUEUE.size(), "consumers", CONSUMERS.get());
        }
    }

    /** 5.2 Взаимная блокировка через synchronized (Deadlock). */
    public static final class Deadlock implements Mechanism {
        private final Object lockA = new Object();
        private final Object lockB = new Object();
        private final List<byte[]> held = new ArrayList<>();
        private volatile boolean started;

        @Override
        public void start(Ctx c) {
            if (started) {
                return;
            }
            started = true;
            held.add(new byte[c.paramI("heldMiB", 8) * 1024 * 1024]);
            Thread a = new Thread(() -> {
                synchronized (lockA) {
                    sleep(50);
                    synchronized (lockB) {
                        Mechanism.hold(lockB);
                    }
                }
            }, "deadlock-a");
            Thread b = new Thread(() -> {
                synchronized (lockB) {
                    sleep(50);
                    synchronized (lockA) {
                        Mechanism.hold(lockA);
                    }
                }
            }, "deadlock-b");
            a.setDaemon(true);
            b.setDaemon(true);
            a.start();
            b.start();
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("deadlockedThreads", 2);
        }
    }

    /** 5.3 Дедлок в ConcurrentHashMap.compute (Deadlock Pro). */
    public static final class ConcurrentHashMapComputeDeadlock implements Mechanism {
        private final ConcurrentHashMap<String, String> cacheA = new ConcurrentHashMap<>();
        private final ConcurrentHashMap<String, String> cacheB = new ConcurrentHashMap<>();
        private volatile boolean started;

        @Override
        public void start(Ctx c) {
            if (started) {
                return;
            }
            started = true;
            Thread t1 = new Thread(() -> cacheA.compute("k", (k, v) ->
                    cacheB.compute("k", (k2, v2) -> expensive(k))), "chm-deadlock-1");
            Thread t2 = new Thread(() -> cacheB.compute("k", (k, v) ->
                    cacheA.compute("k", (k2, v2) -> expensive(k))), "chm-deadlock-2");
            t1.setDaemon(true);
            t2.setDaemon(true);
            t1.start();
            t2.start();
        }

        private static String expensive(String k) {
            sleep(10);
            return k + "-v";
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("stuckThreads", 2);
        }
    }

    /** 5.4 Истощение пула потоков (Thread Starvation). */
    public static final class ThreadStarvation implements Mechanism {
        private volatile int longOps = 4;

        @Override
        public void start(Ctx c) {
            longOps = c.paramI("longOps", 4);
        }

        @Override
        public void onRequest(Ctx c) {
            for (int i = 0; i < longOps; i++) {
                try {
                    Thread.sleep(c.paramI("slowMs", 3000));
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("longOpsPerRequest", longOps);
        }
    }

    /** 5.5 Самоподчинение задачи пулу (Thread Pool Self-Submit). */
    public static final class ThreadPoolSelfSubmit implements Mechanism {
        private volatile java.util.concurrent.ExecutorService pool;
        private volatile boolean started;

        @Override
        public void start(Ctx c) {
            if (started) {
                return;
            }
            started = true;
            int n = c.paramI("poolSize", 3);
            pool = Executors.newFixedThreadPool(n, r -> {
                Thread t = new Thread(r, "self-submit");
                t.setDaemon(true);
                return t;
            });
        }

        @Override
        public void onRequest(Ctx c) {
            if (pool == null) {
                return;
            }
            int sub = c.paramI("subtasks", 2);
            List<java.util.concurrent.Future<?>> futures = new ArrayList<>();
            for (int i = 0; i < sub; i++) {
                futures.add(pool.submit(() -> {
                    try {
                        Thread.sleep(500);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                    return "done";
                }));   // подзадачи в тот же пул — свободных потоков нет
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("stuckSubtasks", true);
        }
    }

    // =====================================================================
    // 6. Кэширование
    // =====================================================================

    /** 6.1 DIY-кэш без вытеснения (Home-made Cache). */
    public static final class DiyCache implements Mechanism {
        private static final Map<String, byte[]> CACHE = new HashMap<>();

        @Override
        public void onRequest(Ctx c) {
            int valueKiB = c.paramI("valueKiB", 512);
            int keySpace = c.paramI("keySpace", 1_000_000);
            String key = DataKey.of(c.rng(), keySpace);
            byte[] value = new byte[valueKiB * 1024];
            Modulation.touch(value);
            synchronized (CACHE) {
                CACHE.put(key, value);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("cacheEntries", CACHE.size());
        }
    }

    /** 6.2 Проблемы ключей кэша (Cache Key Problems). */
    public static final class CacheKeyProblems implements Mechanism {
        private static final Map<MutableKey, byte[]> CACHE = new HashMap<>();

        @Override
        public void onRequest(Ctx c) {
            int valueKiB = c.paramI("valueKiB", 256);
            MutableKey key = new MutableKey(c.rng().nextInt(c.paramI("bucket", 10_000)));
            byte[] value = new byte[valueKiB * 1024];
            synchronized (CACHE) {
                CACHE.put(key, value);   // ключ мутирует -> дубликаты не читаются
                key.bucket = key.bucket + 1;
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("cacheEntries", CACHE.size());
        }

        private static final class MutableKey {
            int bucket;

            MutableKey(int bucket) {
                this.bucket = bucket;
            }

            @Override
            public int hashCode() {
                return bucket;
            }

            @Override
            public boolean equals(Object o) {
                return o instanceof MutableKey && ((MutableKey) o).bucket == bucket;
            }
        }
    }

    /** 6.3 Высококардинальные метки метрик (High-Cardinality Tags). */
    public static final class HighCardinalityTags implements Mechanism {
        private static final Map<String, double[]> REGISTRY = new ConcurrentHashMap<>();

        @Override
        public void onRequest(Ctx c) {
            int series = c.paramI("seriesPerRequest", 50);
            for (int i = 0; i < series; i++) {
                String tag = UUID.randomUUID().toString();
                REGISTRY.put("api.requests|request_id=" + tag, new double[]{1});
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("metricSeries", REGISTRY.size());
        }
    }

    /** 6.4 Незавершённые периодические задачи (Timer / SSE Leak). */
    public static final class TimerSseLeak implements Mechanism {
        private static final ScheduledExecutorService SCHED =
                Executors.newScheduledThreadPool(4, r -> {
                    Thread t = new Thread(r, "sse-scheduler");
                    t.setDaemon(true);
                    return t;
                });
        private static final List<ScheduledFuture<?>> ZOMBIES = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            final byte[] emitter = new byte[c.paramI("payloadKiB", 128) * 1024];
            ScheduledFuture<?> f = SCHED.scheduleAtFixedRate(() -> {
                // соединение уже закрыто, ошибка игнорируется — задача не отменяется
                Mechanism.hold(emitter);
            }, 0, c.paramI("periodMs", 1000), TimeUnit.MILLISECONDS);
            ZOMBIES.add(f);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("zombieTasks", ZOMBIES.size());
        }
    }

    // =====================================================================
    // 7. Управление ресурсами
    // =====================================================================

    /** 7.1 Первый уровень кэша Hibernate (Persistence Context). */
    public static final class PersistenceContext implements Mechanism {
        private static final List<Object> CONTEXT = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            int entities = c.paramI("entitiesPerTransaction", 500);
            int entityKiB = c.paramI("entityKiB", 4);
            for (int i = 0; i < entities; i++) {
                CONTEXT.add(new byte[entityKiB * 1024]);   // кэш 1-го уровня не очищается
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("contextEntities", CONTEXT.size());
        }
    }

    /** 7.2 Утечка загрузчика классов (ClassLoader Leak). */
    public static final class ClassLoaderLeak implements Mechanism {
        private static final List<Object> RETAINED = new ArrayList<>();
        private static final AtomicInteger N = new AtomicInteger();
        private Path dir;
        private JavaCompiler compiler;

        @Override
        public void start(Ctx c) {
            compiler = ToolProvider.getSystemJavaCompiler();
            try {
                dir = Files.createTempDirectory("leaklab-cl-");
            } catch (Exception e) {
                dir = null;
            }
        }

        @Override
        public void step(Ctx c) {
            if (compiler == null || dir == null) {
                return;
            }
            int perStep = c.paramI("classesPerStep", 3);
            for (int i = 0; i < perStep; i++) {
                int id = N.incrementAndGet();
                String cls = "Plugin" + id;
                Path src = dir.resolve(cls + ".java");
                try {
                    Files.writeString(src, "public class " + cls + " {"
                            + " public final byte[] data = new byte[" + (c.paramI("classPayloadKiB", 8) * 1024) + "];"
                            + " public int id(){ return " + id + "; } }",
                            StandardCharsets.UTF_8);
                    compiler.run(null, null, null, "-d", dir.toString(), src.toString());
                    URLClassLoader cl = new URLClassLoader(new URL[]{dir.toUri().toURL()}, null);
                    Class<?> k = cl.loadClass(cls);
                    Object instance = k.getDeclaredConstructor().newInstance();
                    RETAINED.add(cl);        // ClassLoader не собирается, пока жив класс/экземпляр
                    RETAINED.add(instance);
                } catch (Throwable t) {
                    c.report("classloader_leak_error", 1);
                }
            }
            Mechanism.hold(RETAINED);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retainedClassLoaders", N.get() * 2);
        }
    }

    /** Генерация классов в Metaspace (retained Class-объекты). */
    public static final class MetaspaceClassGrowth implements Mechanism {
        private static final List<Object> RETAINED = new ArrayList<>();
        private static final AtomicInteger N = new AtomicInteger();
        private Path dir;
        private JavaCompiler compiler;

        @Override
        public void start(Ctx c) {
            compiler = ToolProvider.getSystemJavaCompiler();
            try {
                dir = Files.createTempDirectory("leaklab-ms-");
            } catch (Exception e) {
                dir = null;
            }
        }

        @Override
        public void step(Ctx c) {
            if (compiler == null || dir == null) {
                return;
            }
            int perStep = c.paramI("classesPerStep", 5);
            for (int i = 0; i < perStep; i++) {
                int id = N.incrementAndGet();
                String cls = "Gen" + id;
                Path src = dir.resolve(cls + ".java");
                try {
                    Files.writeString(src, "public class " + cls + " {"
                            + " public static final int ID = " + id + "; }", StandardCharsets.UTF_8);
                    compiler.run(null, null, null, "-d", dir.toString(), src.toString());
                    URLClassLoader cl = new URLClassLoader(new URL[]{dir.toUri().toURL()}, null);
                    Class<?> k = Class.forName(cls, true, cl);
                    RETAINED.add(k);          // держим Class -> Metaspace не освобождается
                    RETAINED.add(cl);
                } catch (Throwable t) {
                    c.report("metaspace_growth_error", 1);
                }
            }
            Mechanism.hold(RETAINED);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retainedClasses", N.get());
        }
    }

    /** 7.3 Утечка соединений (Connection Leak). */
    public static final class ConnectionLeak implements Mechanism {
        private static final List<Connection> PENDING = new ArrayList<>();
        private static final AtomicInteger OPEN = new AtomicInteger();
        private final FakeDataSource ds = new FakeDataSource();
        private volatile boolean started;

        @Override
        public void start(Ctx c) {
            if (started) {
                return;
            }
            started = true;
            ds.init(c.paramI("poolSize", 256), c.paramI("connBufferKiB", 128));
        }

        @Override
        public void onRequest(Ctx c) {
            if (c.rng().nextDouble() < c.param("failureRate", 0.5)) {
                // ветка исключения: close() не вызывается
                Connection conn = ds.borrow();
                if (conn != null) {
                    PENDING.add(conn);     // соединение не возвращается в пул
                }
            } else {
                Connection conn = ds.borrow();
                if (conn != null) {
                    ds.giveBack(conn);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("openConnections", OPEN.get(), "poolAvailable", ds.available());
        }

        private static final class Connection {
            final byte[] socketBuffer;

            Connection(int bufferKiB) {
                this.socketBuffer = new byte[bufferKiB * 1024];
                OPEN.incrementAndGet();
            }
        }

        private static final class FakeDataSource {
            private final Queue<Connection> free = new LinkedList<>();
            private int bufferKiB = 128;

            void init(int poolSize, int bufKiB) {
                bufferKiB = bufKiB;
                for (int i = 0; i < poolSize; i++) {
                    free.add(new Connection(bufferKiB));
                }
            }

            synchronized Connection borrow() {
                return free.poll();
            }

            synchronized void giveBack(Connection c) {
                free.add(c);
            }

            synchronized int available() {
                return free.size();
            }
        }
    }

    /** 7.4 Http-клиент на каждый запрос (HttpClient Leak). */
    public static final class HttpClientLeak implements Mechanism {
        private static final List<Object> CLIENTS = new ArrayList<>();
        private volatile boolean enabled = true;
        private long reqCounter = 0;

        @Override
        public void start(Ctx c) {
            enabled = c.param("enabled", 1.0) > 0;
        }

        @Override
        public void onRequest(Ctx c) {
            if (!enabled) {
                return;
            }
            // everyNRequests — калибровочный throttle: один клиент на N запросов.
            // По умолчанию 1 (поведение v9 не меняется).
            int everyN = Math.max(1, c.paramI("everyNRequests", 1));
            if ((reqCounter++ % everyN) != 0) {
                return;
            }
            int perRequest = c.paramI("clientsPerRequest", 2);
            for (int i = 0; i < perRequest; i++) {
                // Каждый клиент поднимает собственный пул потоков и NIO-селектор.
                Object client = java.net.http.HttpClient.newBuilder()
                        .connectTimeout(java.time.Duration.ofSeconds(1)).build();
                CLIENTS.add(client);
            }
            Mechanism.hold(CLIENTS);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("clients", CLIENTS.size());
        }
    }

    /** Ретенция потоков через Timer, который никогда не отменяется. */
    public static final class TimerRetention implements Mechanism {
        private static final List<Timer> TIMERS = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            byte[] payload = new byte[c.paramI("payloadKiB", 64) * 1024];
            Timer timer = new Timer("retained-timer-" + COUNTER.incrementAndGet(), true);
            timer.scheduleAtFixedRate(new TimerTask() {
                @Override
                public void run() {
                    Mechanism.hold(payload);
                }
            }, 1000, 1000);
            TIMERS.add(timer);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("timers", TIMERS.size());
        }
    }

    // =====================================================================
    // 8. Вне-кучная память
    // =====================================================================

    /** 8.1 Прямые буферы (Direct ByteBuffer). */
    public static final class DirectByteBufferLeak implements Mechanism {
        private static final List<ByteBuffer> BUFFERS = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            int bytes = c.paramI("bufferBytes", -1);
            int kib = c.paramI("bufferKiB", -1);
            int mib = c.paramI("bufferMiB", 4);
            int size = bytes >= 0 ? Math.max(1, bytes)
                    : kib >= 0 ? Math.max(1, kib) * 1024
                    : Math.max(1, mib) * 1024 * 1024;
            ByteBuffer buf = ByteBuffer.allocateDirect(size);
            buf.put(0, (byte) 1);
            BUFFERS.add(buf);
            Mechanism.hold(buf);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("directBuffers", BUFFERS.size());
        }
    }

    /** 8.2 Фрагментация нативной памяти (Native Fragmentation). */
    public static final class NativeFragmentation implements Mechanism {
        private static final List<ByteBuffer> LIVE = new ArrayList<>();
        private static final AtomicLong ALLOCATED = new AtomicLong();
        private static final AtomicLong FREED = new AtomicLong();

        @Override
        public void step(Ctx c) {
            int ops = c.paramI("opsPerStep", 40);
            int minKiB = c.paramI("minKiB", 16);
            int maxKiB = c.paramI("maxKiB", 4096);
            for (int i = 0; i < ops; i++) {
                int sz = minKiB + c.rng().nextInt(Math.max(1, maxKiB - minKiB));
                ByteBuffer buf = ByteBuffer.allocateDirect(sz * 1024);
                ALLOCATED.addAndGet(sz * 1024L);
                synchronized (LIVE) {
                    LIVE.add(buf);
                    if (LIVE.size() > c.paramI("liveLimit", 2000)) {
                        ByteBuffer old = LIVE.remove(c.rng().nextInt(LIVE.size()));
                        Direct.free(old);
                        FREED.incrementAndGet();
                    }
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("liveBuffers", LIVE.size(), "freedCount", FREED.get());
        }
    }

    /** MappedByteBuffer: файловая отображаемая память, удерживаемая ссылкой. */
    public static final class MappedBufferLeak implements Mechanism {
        private static final List<MappedByteBuffer> MAPPED = new ArrayList<>();
        private Path file;

        @Override
        public void start(Ctx c) {
            try {
                file = Files.createTempFile("leaklab-mmap-", ".bin");
            } catch (Exception e) {
                file = null;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            if (file == null) {
                return;
            }
            int bytes = c.paramI("mapBytes", -1);
            int kib = c.paramI("mapKiB", -1);
            int mib = c.paramI("mapMiB", 8);
            long size = bytes >= 0 ? Math.max(1, bytes)
                    : kib >= 0 ? Math.max(1, kib) * 1024L
                    : Math.max(1, mib) * 1024L * 1024L;
            try (FileChannel ch = FileChannel.open(file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                MappedByteBuffer mb = ch.map(FileChannel.MapMode.READ_WRITE, 0, size);
                MAPPED.add(mb);
                Mechanism.hold(mb);
            } catch (Exception e) {
                c.report("mmap_error", 1);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("mappedRegions", MAPPED.size());
        }
    }

    // =====================================================================
    // 9. Внешний ввод и безопасность
    // =====================================================================

    /** 9.1 XML-бомба (Billion Laughs) — управляемая извне. */
    public static final class XmlBillionLaughs implements Mechanism {
        private static byte[] expandedTotal = new byte[0];

        @Override
        public void step(Ctx c) {
            int depth = c.paramI("depth", 8);
            int perLevel = c.paramI("perLevel", 10);
            int leafKiB = c.paramI("leafKiB", 32);
            // Рекурсивное «разворачивание сущностей»: крошечный вход -> большой объём.
            List<byte[]> level = new ArrayList<>();
            for (int i = 0; i < perLevel; i++) {
                level.add(new byte[leafKiB * 1024]);
            }
            for (int d = 0; d < depth; d++) {
                List<byte[]> next = new ArrayList<>(level.size() * perLevel / 4 + 1);
                for (int i = 0; i < level.size() && next.size() < c.paramI("expansionCap", 20000); i++) {
                    for (int j = 0; j < perLevel; j++) {
                        next.add(level.get(i));
                    }
                }
                level = next;
            }
            expandedTotal = String.valueOf(level.size()).getBytes(StandardCharsets.UTF_8);
            Mechanism.hold(expandedTotal);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("expanded", new String(expandedTotal, StandardCharsets.UTF_8));
        }
    }

    /** 9.2 Раздувание структур при парсинге чисел (Number Parse). */
    public static final class NumberParse implements Mechanism {
        private static volatile Object retained;

        @Override
        public void onRequest(Ctx c) {
            int exponent = c.paramI("exponent", 999_999);
            int capChars = c.paramI("capChars", 5_000_000);
            java.math.BigDecimal bd = new java.math.BigDecimal("1E" + exponent);
            String s = bd.toPlainString();
            if (s.length() > capChars) {
                s = s.substring(0, capChars);
            }
            retained = s;
            Mechanism.hold(s);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("chars", retained == null ? 0 : ((String) retained).length());
        }
    }

    /** Накопление «сырых входных данных» из запросов без ограничения. */
    public static final class InputRetention implements Mechanism {
        private static final List<byte[]> INPUTS = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            int kib = c.paramI("inputKiB", 64);
            byte[] payload = new byte[kib * 1024];
            Modulation.touch(payload);
            INPUTS.add(payload);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retainedInputs", INPUTS.size());
        }
    }

    // =====================================================================
    // 10. Наблюдатели и GUI
    // =====================================================================

    /** 10.1 Утечка слушателей (Observer Leak). */
    public static final class ObserverLeak implements Mechanism {
        private static final List<Object> WINDOWS = new ArrayList<>();
        private static final List<Object> LISTENERS = new ArrayList<>();
        private final Object mainWindow = new Object();

        @Override
        public void onRequest(Ctx c) {
            int bytes = c.paramI("stateBytes", -1);
            int kib = c.paramI("stateKiB", -1);
            byte[] state = bytes >= 0 ? new byte[Math.max(1, bytes)]
                    : kib >= 0 ? new byte[Math.max(1, kib) * 1024]
                    : new byte[c.paramI("stateMiB", 4) * 1024 * 1024];
            Object child = new Object();
            Runnable listener = () -> Mechanism.hold(state);   // захватывает state
            LISTENERS.add(listener);      // слушатель на долгоживущем окне не снимается
            WINDOWS.add(child);
            Mechanism.hold(listener);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("listeners", LISTENERS.size());
        }
    }

    /** Цепочка PropertyChangeListener без отписки. */
    public static final class ListenerChain implements Mechanism {
        private static final List<Object> LISTENERS = new ArrayList<>();
        private static final AtomicLong SEQ = new AtomicLong();

        @Override
        public void onRequest(Ctx c) {
            byte[] payload = new byte[c.paramI("payloadKiB", 256) * 1024];
            LISTENERS.add(new java.beans.PropertyChangeListener() {
                @Override
                public void propertyChange(java.beans.PropertyChangeEvent evt) {
                    Mechanism.hold(payload);
                    SEQ.incrementAndGet();
                }
            });
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("listeners", LISTENERS.size());
        }
    }

    // =====================================================================
    // 11. Сессии и состояние
    // =====================================================================

    /** 11.1 Раздувание HTTP-сессии (Session Bloat). */
    public static final class SessionBloat implements Mechanism {
        private static final Map<String, Map<String, byte[]>> SESSIONS = new ConcurrentHashMap<>();

        @Override
        public void onRequest(Ctx c) {
            String id = "session-" + UUID.randomUUID();
            Map<String, byte[]> attrs = new HashMap<>();
            int n = c.paramI("attrs", 100);
            int size = c.paramI("attrKiB", 1);
            for (int i = 0; i < n; i++) {
                attrs.put("pref" + i, new byte[size * 1024]);
            }
            SESSIONS.put(id, attrs);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("sessions", SESSIONS.size());
        }
    }

    // =====================================================================
    // Дополнительные механизмы
    // =====================================================================

    /** Заблокированная очередь ReferenceQueue (референсы не вычитываются). */
    public static final class ReferenceQueueBacklog implements Mechanism {
        private static final ReferenceQueue<Object> QUEUE = new ReferenceQueue<>();
        private static final List<Object> REFS = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            int n = c.paramI("refsPerRequest", 500);
            for (int i = 0; i < n; i++) {
                Object referent = new byte[c.paramI("referentBytes", 256)];
                REFS.add(new WeakReference<>(referent, QUEUE));
            }
            Mechanism.hold(QUEUE);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("refs", REFS.size());
        }
    }

    /** SoftReference-кэш без вытеснения (рост под давлением). */
    public static final class SoftRefCacheAbuse implements Mechanism {
        private static final Map<String, SoftReference<byte[]>> CACHE = new HashMap<>();

        @Override
        public void onRequest(Ctx c) {
            int kib = c.paramI("valueKiB", 256);
            String key = "k" + c.rng().nextLong();
            byte[] v = new byte[kib * 1024];
            synchronized (CACHE) {
                CACHE.put(key, new SoftReference<>(v));
            }
            Mechanism.hold(v);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("softEntries", CACHE.size());
        }
    }

    /** Статическая коллекция с постоянным ростом. */
    public static final class StaticCollectionGrowth implements Mechanism {
        private static final List<Object> LIST = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            int n = c.paramI("perRequest", 64);
            int bytes = c.paramI("bytes", 4096);
            for (int i = 0; i < n; i++) {
                LIST.add(new byte[bytes]);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("size", LIST.size());
        }
    }

    /** WeakHashMap, ключи которого сильно удерживаются в другом месте. */
    public static final class WeakHashMapMisuse implements Mechanism {
        private static final List<Object> STRONG = new ArrayList<>();
        private static final java.util.WeakHashMap<Object, byte[]> MAP = new java.util.WeakHashMap<>();

        @Override
        public void onRequest(Ctx c) {
            Object key = new Object();
            STRONG.add(key);              // сильная ссылка -> запись никогда не вытесняется
            synchronized (MAP) {
                MAP.put(key, new byte[c.paramI("valueKiB", 64) * 1024]);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("mapSize", MAP.size());
        }
    }

    /** Незакрытый ByteArrayOutputStream, который только дописывается. */
    public static final class ByteArrayOutputStreamGrowth implements Mechanism {
        private static final ByteArrayOutputStream OUT = new ByteArrayOutputStream();

        @Override
        public void onRequest(Ctx c) {
            int kib = c.paramI("chunkKiB", 32);
            byte[] chunk = new byte[kib * 1024];
            synchronized (OUT) {
                OUT.write(chunk, 0, chunk.length);   // reset() не вызывается
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("streamBytes", OUT.size());
        }
    }

    /** Рост пула потоков на каждый запрос с удержанием задач в очереди. */
    public static final class ExecutorQueueGrowth implements Mechanism {
        private static final List<Object> EXECUTORS = new ArrayList<>();
        private long reqCounter = 0;

        @Override
        public void onRequest(Ctx c) {
            int everyN = Math.max(1, c.paramI("executorEveryN", 1));
            if ((reqCounter++ % everyN) != 0) {
                return;
            }
            var ex = Executors.newFixedThreadPool(1, r -> {
                Thread t = new Thread(r, "slow-exec");
                t.setDaemon(false);
                return t;
            });
            int tasks = c.paramI("tasksPerRequest", 100);
            int payloadKib = c.paramI("payloadKiB", 64);
            for (int i = 0; i < tasks; i++) {
                byte[] payload = new byte[payloadKib * 1024];
                ex.execute(() -> {
                    try {
                        Thread.sleep(5000);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                    Mechanism.hold(payload);
                });
            }
            EXECUTORS.add(ex);   // shutdown() не вызывается
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("executors", EXECUTORS.size());
        }
    }

    /** Ретенция «старых» массивов при перевыделении (Array Resize). */
    public static final class ArrayResizeLeak implements Mechanism {
        private static final List<byte[]> OLD = new ArrayList<>();
        private byte[] current = new byte[1024];

        @Override
        public void onRequest(Ctx c) {
            int grow = c.paramI("growBytes", 65536);
            byte[] next = new byte[current.length + grow];
            System.arraycopy(current, 0, next, 0, current.length);
            OLD.add(current);            // старый массив забыт, но удержан
            current = next;
            if (OLD.size() > c.paramI("oldLimit", 100_000)) {
                OLD.remove(0);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("currentBytes", current.length, "oldArrays", OLD.size());
        }
    }

    /** Незакрытые Input/OutputStream-буферы. */
    public static final class StreamLeak implements Mechanism {
        private static final List<Object> STREAMS = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            int kib = c.paramI("bufferKiB", 256);
            byte[] buffer = new byte[kib * 1024];
            Modulation.touch(buffer);
            // Вместо try-with-resources поток остаётся «открытым» и удерживается.
            STREAMS.add(new FakeInputStream(buffer));
        }

        private static final class FakeInputStream {
            final byte[] buffer;

            FakeInputStream(byte[] buffer) {
                this.buffer = buffer;
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("openStreams", STREAMS.size());
        }
    }

    /** Накопление свойств в долгоживущем Properties (неограниченный рост). */
    public static final class PropertiesGrowth implements Mechanism {
        private static final Properties PROPS = new Properties();
        private static final AtomicLong N = new AtomicLong();

        @Override
        public void onRequest(Ctx c) {
            int n = c.paramI("perRequest", 200);
            int valueLen = c.paramI("valueChars", 512);
            StringBuilder sb = new StringBuilder(valueLen);
            for (int i = 0; i < valueLen; i++) {
                sb.append('x');
            }
            String v = sb.toString();
            synchronized (PROPS) {
                for (int i = 0; i < n; i++) {
                    PROPS.setProperty("key-" + N.incrementAndGet(), v);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("properties", PROPS.size());
        }
    }

    /** Пул интернированных строк с сильными ссылками (ручной interner). */
    public static final class InternerGrowth implements Mechanism {
        private static final Map<String, String> POOL = new ConcurrentHashMap<>();

        @Override
        public void onRequest(Ctx c) {
            int n = c.paramI("perRequest", 100);
            int len = c.paramI("len", 256);
            for (int i = 0; i < n; i++) {
                StringBuilder sb = new StringBuilder(len);
                for (int j = 0; j < len; j++) {
                    sb.append((char) ('a' + c.rng().nextInt(26)));
                }
                String s = sb.toString();
                POOL.putIfAbsent(s, s);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("interned", POOL.size());
        }
    }

    /** Утечка через статический список, удерживающий крупные результатные наборы. */
    public static final class ResultSetLeak implements Mechanism {
        private static final List<Object> RESULTS = new ArrayList<>();

        @Override
        public void onRequest(Ctx c) {
            int rows = c.paramI("rows", 10_000);
            int rowBytes = c.paramI("rowBytes", 512);
            List<byte[]> rowsList = new ArrayList<>(rows);
            for (int i = 0; i < rows; i++) {
                rowsList.add(new byte[rowBytes]);
            }
            RESULTS.add(rowsList);   // «ResultSet» не закрыт
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("openResultSets", RESULTS.size());
        }
    }

    // =====================================================================
    // Вспомогательные классы
    // =====================================================================

    /** Детерминированная генерация ключей кэша без коллизий по диапазону. */
    static final class DataKey {
        static String of(java.util.Random rng, int keySpace) {
            int bound = Math.max(1, keySpace);
            return "key-" + Math.floorMod(rng.nextLong(), bound);
        }
    }

    /** Ожидание без проброса InterruptedException (для внутренних демонстраций). */
    static void sleep(long ms) {
        try {
            Thread.sleep(Math.max(1, ms));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    /** Утилиты для детерминированной работы с данными без устранения кода JIT. */
    static final class Modulation {
        static void touch(Object o) {
            if (o instanceof byte[] b && b.length > 0) {
                b[0] = (byte) (b[0] + 1);
                Mechanism.hold(b[0]);
            }
        }

        static int hash(Object o) {
            return System.identityHashCode(o);
        }
    }

    /** Освобождение прямой памяти через Cleaner (best-effort). */
    static final class Direct {
        private static Method invokeCleaner;

        static {
            try {
                Class<?> unsafe = Class.forName("sun.misc.Unsafe");
                Field f = unsafe.getDeclaredField("theUnsafe");
                f.setAccessible(true);
                Object theUnsafe = f.get(null);
                invokeCleaner = unsafe.getMethod("invokeCleaner", ByteBuffer.class);
                invokeCleaner.setAccessible(true);
                HOLDER = theUnsafe;
            } catch (Throwable t) {
                invokeCleaner = null;
            }
        }

        private static Object HOLDER;

        static void free(ByteBuffer b) {
            try {
                if (invokeCleaner != null) {
                    invokeCleaner.invoke(HOLDER, b);
                }
            } catch (Throwable ignored) {
                // если Cleaner недоступен, буфер будет освобождён GC
            }
        }
    }
}
