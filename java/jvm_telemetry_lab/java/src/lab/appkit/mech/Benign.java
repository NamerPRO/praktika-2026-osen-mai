package lab.appkit.mech;

import java.lang.ref.SoftReference;
import java.lang.ref.WeakReference;
import java.nio.ByteBuffer;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Библиотека доброкачественных механизмов: реалистичное нормальное поведение
 * без непланируемого постоянного удержания объектов (§7 задания). Каждый механизм
 * либо сразу стабилен, либо стабилизируется после прогрева, либо освобождает
 * временные ресурсы. Общее свойство — долгосрочное потребление ограничено сверху.
 *
 * <p>Эти механизмы служат источником ложноположительных срабатываний (FPR) для
 * детектора: рост в пределах прогрева и заполнения ограниченного кэша не должен
 * считаться утечкой.</p>
 */
public final class Benign {

    private Benign() {
    }

    private static final AtomicLong COUNTER = new AtomicLong();

    // =====================================================================
    // Стабильная работа и прогрев
    // =====================================================================

    /** Короткоживущие объекты, постоянный рабочий набор. */
    public static final class StableWork implements Mechanism {
        private volatile long lastHash;
        private volatile int inFlight;

        @Override
        public void onRequest(Ctx c) {
            int kib = c.paramI("workingKiB", 16);
            byte[] buf = new byte[kib * 1024];
            buf[0] = (byte) c.rng().nextInt(256);
            lastHash = System.identityHashCode(buf) ^ buf[0];
            Mechanism.hold(lastHash);
            inFlight = Math.min(inFlight + 1, 1_000_000);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("workingKiB", 16, "lastHash", lastHash);
        }
    }

    /** Прогрев: интенсивная аллокация первые N секунд, затем выход на плато. */
    public static final class WarmupThenStable implements Mechanism {
        private final long startNs = System.nanoTime();
        private long warmupMs = 20_000;
        private volatile boolean warm;
        private volatile long stableHash;

        @Override
        public void start(Ctx c) {
            warmupMs = (long) c.param("warmupSec", 20.0) * 1000;
        }

        @Override
        public void onRequest(Ctx c) {
            long elapsed = (System.nanoTime() - startNs) / 1_000_000;
            warm = elapsed < warmupMs;
            int kib = warm ? c.paramI("warmKiB", 512) : c.paramI("stableKiB", 4);
            byte[] buf = new byte[kib * 1024];
            buf[0] = (byte) elapsed;
            stableHash = System.identityHashCode(buf);
            Mechanism.hold(stableHash);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("warm", warm, "stableHash", stableHash);
        }
    }

    /** Заполнение кэша до фиксированного размера, затем стабилизация. */
    public static final class BoundedLruCache implements Mechanism {
        private final Map<String, byte[]> cache;
        private volatile int maxEntries = 4096;
        private volatile int valueKiB = 32;

        public BoundedLruCache() {
            this.cache = new LinkedHashMap<>(16, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(Map.Entry<String, byte[]> eldest) {
                    return size() > maxEntries;
                }
            };
        }

        @Override
        public void start(Ctx c) {
            maxEntries = c.paramI("maxEntries", 4096);
            valueKiB = c.paramI("valueKiB", 32);
        }

        @Override
        public void onRequest(Ctx c) {
            String key = "k-" + Math.floorMod(c.rng().nextLong(), c.paramI("keySpace", 20_000));
            byte[] v = new byte[valueKiB * 1024];
            v[0] = 1;
            synchronized (cache) {
                cache.put(key, v);
            }
            Mechanism.hold(v);
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (cache) {
                return Map.of("cacheEntries", cache.size(), "maxEntries", maxEntries);
            }
        }
    }

    /** Ограниченный кэш с TTL: записи истекают и удаляются. */
    public static final class BoundedTtlCache implements Mechanism {
        private static final class Entry {
            final byte[] value;
            final long expiresAtMs;

            Entry(byte[] value, long expiresAtMs) {
                this.value = value;
                this.expiresAtMs = expiresAtMs;
            }
        }

        private final ConcurrentHashMap<String, Entry> cache = new ConcurrentHashMap<>();
        private volatile long ttlMs = 30_000;

        @Override
        public void start(Ctx c) {
            ttlMs = (long) c.param("ttlSec", 30.0) * 1000;
        }

        @Override
        public void onRequest(Ctx c) {
            String key = "s-" + Math.floorMod(c.rng().nextLong(), c.paramI("keySpace", 50_000));
            cache.put(key, new Entry(new byte[c.paramI("valueKiB", 8) * 1024], c.now() + ttlMs));
            Mechanism.hold(key);
        }

        @Override
        public void step(Ctx c) {
            long now = c.now();
            cache.entrySet().removeIf(e -> e.getValue().expiresAtMs < now);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("cacheEntries", cache.size());
        }

        @Override
        public void stop() {
            cache.clear();
        }
    }

    /** Легитимный рост кэша до проектного размера, затем плато. */
    public static final class LegitCacheGrowthPlateau implements Mechanism {
        private final Map<String, byte[]> cache = new ConcurrentHashMap<>();
        private volatile int plateauEntries = 60_000;

        @Override
        public void start(Ctx c) {
            plateauEntries = c.paramI("plateauEntries", 60_000);
        }

        @Override
        public void onRequest(Ctx c) {
            if (cache.size() >= plateauEntries) {
                return;   // проектная ёмкость достигнута — рост прекращается
            }
            cache.put("p-" + Math.floorMod(c.rng().nextLong(), plateauEntries * 2),
                    new byte[c.paramI("valueKiB", 4) * 1024]);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("cacheEntries", cache.size(), "plateau", plateauEntries);
        }
    }

    // =====================================================================
    // Нагрузка и периодика
    // =====================================================================

    /** Память не зависит от нагрузки: постоянное аллоцирование и освобождение. */
    public static final class LoadChangeNoLeak implements Mechanism {
        private volatile long acc;

        @Override
        public void onRequest(Ctx c) {
            byte[] buf = new byte[c.paramI("perRequestKiB", 8) * 1024];
            acc += buf.length;
            Mechanism.hold(buf[0]);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("totalKiB", acc / 1024);
        }
    }

    /** Периодический рабочий набор: аллокация и освобождение каждый период. */
    public static final class PeriodicWorkingSet implements Mechanism {
        private volatile byte[] current;
        private final long startMs = System.currentTimeMillis();
        private volatile long periodMs = 15_000;

        @Override
        public void start(Ctx c) {
            periodMs = (long) c.param("periodSec", 15.0) * 1000;
        }

        @Override
        public void step(Ctx c) {
            long phase = (System.currentTimeMillis() - startMs) % periodMs;
            if (phase < periodMs / 2) {
                if (current == null) {
                    current = new byte[c.paramI("windowMiB", 16) * 1024 * 1024];
                    Mechanism.hold(current[0]);
                }
            } else {
                current = null;   // окно освобождается
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("windowActive", current != null);
        }
    }

    /** Временный пик heap с последующим освобождением. */
    public static final class TempSpikeThenRelease implements Mechanism {
        private final List<byte[]> spike = new ArrayList<>();
        private volatile long lastSpikeMs;
        private volatile long cooldownMs = 20_000;

        @Override
        public void start(Ctx c) {
            cooldownMs = (long) c.param("cooldownSec", 20.0) * 1000;
        }

        @Override
        public void step(Ctx c) {
            long now = System.currentTimeMillis();
            if (now - lastSpikeMs < cooldownMs) {
                return;
            }
            int mib = c.paramI("spikeMiB", 64);
            spike.clear();
            for (int i = 0; i < mib; i++) {
                byte[] b = new byte[1024 * 1024];
                b[0] = (byte) i;
                spike.add(b);
            }
            Mechanism.hold(spike.size());
            // пик удерживается недолго и затем освобождается
            spike.clear();
            lastSpikeMs = now;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("spikeMiB", 0, "spikeHeld", spike.size());
        }
    }

    /** Интенсивный аллокационный цикл, объекты умирают молодыми. */
    public static final class AllocationChurn implements Mechanism {
        private volatile long sink;

        @Override
        public void onRequest(Ctx c) {
            int n = c.paramI("objects", 200);
            int bytes = c.paramI("objectBytes", 2048);
            long h = 0;
            for (int i = 0; i < n; i++) {
                byte[] b = new byte[bytes];
                b[0] = (byte) i;
                h += System.identityHashCode(b);
            }
            sink = h;
            Mechanism.hold(sink);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("churnSink", sink);
        }
    }

    // =====================================================================
    // Ресурсы, соединения, потоки
    // =====================================================================

    /** Нормальный пул потоков с ограниченной очередью и корректным завершением. */
    public static final class ThreadPoolNormal implements Mechanism {
        private volatile ExecutorService pool;

        @Override
        public void start(Ctx c) {
            int n = c.paramI("poolSize", 4);
            pool = Executors.newFixedThreadPool(n, r -> {
                Thread t = new Thread(r, "benign-pool");
                t.setDaemon(true);
                return t;
            });
        }

        @Override
        public void onRequest(Ctx c) {
            ExecutorService p = pool;
            if (p == null) {
                return;
            }
            int kib = c.paramI("taskKiB", 16);
            p.execute(() -> Mechanism.hold(new byte[kib * 1024].length));
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("poolActive", pool != null);
        }

        @Override
        public void stop() {
            ExecutorService p = pool;
            if (p != null) {
                p.shutdownNow();
            }
        }
    }

    /** Соединения берутся и гарантированно возвращаются в пул. */
    public static final class ConnectionPoolNormal implements Mechanism {
        private final ArrayDeque<byte[]> free = new ArrayDeque<>();
        private volatile int poolSize = 64;
        private volatile int bufferKiB = 64;

        @Override
        public void start(Ctx c) {
            poolSize = c.paramI("poolSize", 64);
            bufferKiB = c.paramI("connBufferKiB", 64);
            synchronized (free) {
                for (int i = 0; i < poolSize; i++) {
                    free.add(new byte[bufferKiB * 1024]);
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            byte[] conn;
            synchronized (free) {
                conn = free.poll();
            }
            if (conn == null) {
                return;   // пул исчерпан — корректный отказ, без утечки
            }
            conn[0] = (byte) (conn[0] + 1);
            synchronized (free) {
                free.add(conn);   // гарантированный возврат (аналог try/finally)
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (free) {
                return Map.of("poolAvailable", free.size(), "poolSize", poolSize);
            }
        }
    }

    /** Ограниченная очередь: потребители не отстают от производителей. */
    public static final class BoundedQueue implements Mechanism {
        private final ArrayBlockingQueue<byte[]> queue = new ArrayBlockingQueue<>(256);

        @Override
        public void onRequest(Ctx c) {
            byte[] item = new byte[c.paramI("payloadKiB", 8) * 1024];
            if (!queue.offer(item)) {
                return;   // очередь полна — предложение отклоняется (back-pressure)
            }
            byte[] out = queue.poll();
            if (out != null) {
                Mechanism.hold(out.length);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("queueDepth", queue.size(), "capacity", queue.remainingCapacity() + queue.size());
        }
    }

    /** Нормальное использование прямых буферов: ограниченный пул и освобождение. */
    public static final class DirectBufferPool implements Mechanism {
        private final ArrayDeque<ByteBuffer> pool = new ArrayDeque<>();
        private volatile int poolSize = 32;

        @Override
        public void start(Ctx c) {
            poolSize = c.paramI("poolSize", 32);
            int mib = c.paramI("bufferMiB", 2);
            synchronized (pool) {
                for (int i = 0; i < poolSize; i++) {
                    pool.add(ByteBuffer.allocateDirect(mib * 1024 * 1024));
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            ByteBuffer b;
            synchronized (pool) {
                b = pool.poll();
            }
            if (b == null) {
                return;
            }
            b.put(0, (byte) 1);
            synchronized (pool) {
                pool.add(b);   // буфер возвращается в пул, объём ограничен
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (pool) {
                return Map.of("poolAvailable", pool.size(), "poolSize", poolSize);
            }
        }
    }

    /** Ограниченные отображаемые регионы: освобождаются через Cleaner. */
    public static final class MappedBufferReleased implements Mechanism {
        private volatile ByteBuffer current;
        private volatile int mapMiB = 4;

        @Override
        public void start(Ctx c) {
            mapMiB = c.paramI("mapMiB", 4);
        }

        @Override
        public void step(Ctx c) {
            ByteBuffer old = current;
            current = ByteBuffer.allocateDirect(mapMiB * 1024 * 1024);
            current.put(0, (byte) 1);
            if (old != null) {
                Leaks.Direct.free(old);   // предыдущий регион освобождается
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("currentMiB", mapMiB);
        }
    }

    // =====================================================================
    // Ссылки и кэши
    // =====================================================================

    /** WeakReference: объекты освобождаются, как только исчезает сильная ссылка. */
    public static final class WeakRefUsage implements Mechanism {
        // ДОКУМЕНТИРОВАННЫЙ ДЕФЕКТ (EXPERIMENT-1.md §2.2, прогоны 23–24.11.2026):
        // голый ArrayList при конкурентных add/trim/итерации из рабочих потоков
        // давал тысячи ConcurrentModificationException (например, BENIGN_037 —
        // 4144), т.е. сценарий не выполнял заявленную benign-нагрузку.
        // ConcurrentLinkedDeque: add/trim без блокировок, итерация слабо
        // консистентна (без CME). Поведение памяти не меняется.
        private final java.util.concurrent.ConcurrentLinkedDeque<WeakReference<byte[]>> refs =
                new java.util.concurrent.ConcurrentLinkedDeque<>();
        private final java.util.concurrent.atomic.AtomicInteger size =
                new java.util.concurrent.atomic.AtomicInteger();
        private volatile long collected;

        @Override
        public void onRequest(Ctx c) {
            byte[] v = new byte[c.paramI("valueKiB", 16) * 1024];
            refs.addLast(new WeakReference<>(v));
            size.incrementAndGet();
            if (size.get() > 10_000) {
                // та же политика усечения, что раньше (subList(0, 5000).clear())
                int removed = 0;
                while (removed < 5_000 && refs.pollFirst() != null) {
                    removed++;
                }
                size.addAndGet(-removed);
            }
            long gc = 0;
            for (WeakReference<byte[]> r : refs) {
                if (r.get() == null) {
                    gc++;
                }
            }
            collected = gc;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("trackedRefs", size.get(), "collected", collected);
        }
    }

    /** SoftReference-кэш: значения освобождаются под давлением памяти. */
    public static final class SoftRefRelease implements Mechanism {
        private final Map<String, SoftReference<byte[]>> cache = new ConcurrentHashMap<>();

        @Override
        public void onRequest(Ctx c) {
            String key = "sr-" + Math.floorMod(c.rng().nextLong(), 20_000);
            cache.put(key, new SoftReference<>(new byte[c.paramI("valueKiB", 32) * 1024]));
            Mechanism.hold(key);
        }

        @Override
        public void step(Ctx c) {
            cache.entrySet().removeIf(e -> e.getValue().get() == null);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("softEntries", cache.size());
        }
    }

    /** Идемпотентность с TTL: окно дедупликации ограничено по времени. */
    public static final class IdempotencyCacheTtl implements Mechanism {
        private final ConcurrentHashMap<String, Long> seen = new ConcurrentHashMap<>();
        private volatile long ttlMs = 60_000;

        @Override
        public void start(Ctx c) {
            ttlMs = (long) c.param("ttlSec", 60.0) * 1000;
        }

        @Override
        public void onRequest(Ctx c) {
            seen.put("id-" + Math.floorMod(c.rng().nextLong(), 1_000_000), c.now() + ttlMs);
        }

        @Override
        public void step(Ctx c) {
            long now = c.now();
            seen.entrySet().removeIf(e -> e.getValue() < now);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("seenKeys", seen.size());
        }
    }

    // =====================================================================
    // Метрики, таймеры, наблюдатели
    // =====================================================================

    /** Метрики с ограниченным набором значений тегов (без роста кардинальности). */
    public static final class MetricsBoundedTags implements Mechanism {
        private static final String[] STATUS = {"200", "400", "404", "500"};
        private final ConcurrentHashMap<String, double[]> registry = new ConcurrentHashMap<>();

        @Override
        public void onRequest(Ctx c) {
            String status = STATUS[c.rng().nextInt(STATUS.length)];
            registry.computeIfAbsent("api.requests|status=" + status, k -> new double[]{0})[0]++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("metricSeries", registry.size());
        }
    }

    /** Периодические задачи создаются и корректно отменяются. */
    public static final class TimerTaskCancelled implements Mechanism {
        private ScheduledThreadPoolExecutor scheduler;
        // ДОКУМЕНТИРОВАННЫЙ ДЕФЕКТ (EXPERIMENT-1.md §2.2): голый ArrayList при
        // конкурентных add/removeIf давал NPE/AIOOBE (BENIGN_089 — 32663 NPE).
        // CopyOnWriteArrayList: и add, и removeIf безопасны при конкуренции;
        // темп нагрузки здесь мал (десятки задач/с, список <=~200), копии дёшевы.
        private final java.util.concurrent.CopyOnWriteArrayList<ScheduledFuture<?>> tasks =
                new java.util.concurrent.CopyOnWriteArrayList<>();

        @Override
        public void start(Ctx c) {
            scheduler = new ScheduledThreadPoolExecutor(2, r -> {
                Thread t = new Thread(r, "benign-timer");
                t.setDaemon(true);
                return t;
            });
            scheduler.setRemoveOnCancelPolicy(true);
        }

        @Override
        public void onRequest(Ctx c) {
            ScheduledThreadPoolExecutor s = scheduler;
            if (s == null) {
                return;
            }
            byte[] payload = new byte[c.paramI("payloadKiB", 16) * 1024];
            ScheduledFuture<?> f = s.schedule(() -> Mechanism.hold(payload.length), 100, TimeUnit.MILLISECONDS);
            tasks.add(f);
            if (tasks.size() > 200) {
                // все ссылки давно завершены — список чист
                tasks.removeIf(java.util.concurrent.Future::isDone);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("pendingTasks", tasks.size());
        }

        @Override
        public void stop() {
            for (ScheduledFuture<?> f : tasks) {
                f.cancel(true);   // задачи отменяются при остановке
            }
            tasks.clear();
            if (scheduler != null) {
                scheduler.shutdownNow();
            }
        }
    }

    /** Наблюдатель подключается и снимается — без захвата. */
    public static final class ObserverListenerRemoved implements Mechanism {
        private final List<Runnable> active = new ArrayList<>();
        private volatile int attached;

        @Override
        public void onRequest(Ctx c) {
            byte[] state = new byte[c.paramI("stateKiB", 8) * 1024];
            Runnable listener = () -> Mechanism.hold(state.length);
            synchronized (active) {
                active.add(listener);   // аналог addListener
                attached = active.size();
                active.remove(listener); // аналог removeListener в том же запросе
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("attachedListeners", attached);
        }
    }

    // =====================================================================
    // ThreadLocal и виртуальные потоки
    // =====================================================================

    /** ThreadLocal очищается через remove() в конце каждого запроса. */
    public static final class ThreadLocalRemoved implements Mechanism {
        private static final ThreadLocal<byte[]> CTX = new ThreadLocal<>();

        @Override
        public void onRequest(Ctx c) {
            CTX.set(new byte[c.paramI("contextKiB", 64) * 1024]);
            try {
                Mechanism.hold(CTX.get());
            } finally {
                CTX.remove();   // обязательно на пулах потоков
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("threadLocalClean", CTX.get() == null);
        }
    }

    /** Виртуальные потоки завершаются и не закрепляются. */
    public static final class VirtualThreadsFinish implements Mechanism {
        private final List<Thread> running = new ArrayList<>();
        private volatile long completed;

        @Override
        public void onRequest(Ctx c) {
            Thread t = Thread.ofVirtual().start(() -> {
                byte[] schema = new byte[c.paramI("schemaKiB", 32) * 1024];
                Mechanism.hold(schema.length);
                // поток завершается — его данные освобождаются
            });
            synchronized (running) {
                running.add(t);
                completed++;
                if (running.size() > 500) {
                    running.removeIf(x -> !x.isAlive());
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("completedVirtualThreads", completed);
        }
    }

    // =====================================================================
    // Потоковая обработка и внешний ввод
    // =====================================================================

    /** Потоковая обработка больших данных по чанкам без удержания всего входа. */
    public static final class StreamingParse implements Mechanism {
        private volatile long processed;

        @Override
        public void onRequest(Ctx c) {
            int chunks = c.paramI("chunks", 32);
            int chunkKiB = c.paramI("chunkKiB", 8);
            long sum = 0;
            for (int i = 0; i < chunks; i++) {
                // каждый чанк обрабатывается и сразу становится недостижим
                byte[] chunk = new byte[chunkKiB * 1024];
                chunk[0] = (byte) i;
                sum += System.identityHashCode(chunk);
            }
            processed++;
            Mechanism.hold(sum);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("processedRequests", processed);
        }
    }

    /** Батчевая обработка с периодической очисткой списка. */
    public static final class BatchProcessingClear implements Mechanism {
        private final List<Object> batch = new ArrayList<>();
        private volatile int batchSize = 64_000;

        @Override
        public void start(Ctx c) {
            batchSize = c.paramI("batchSize", 64_000);
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (batch) {
                batch.add(new byte[c.paramI("itemKiB", 1) * 1024]);
                if (batch.size() >= batchSize) {
                    batch.clear();   // пакет обработан — очистка
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (batch) {
                return Map.of("batchSize", batch.size(), "batchLimit", batchSize);
            }
        }
    }

    /** Разбор «научных» чисел с валидацией диапазона до разбора. */
    public static final class NumberParseBounded implements Mechanism {
        private volatile String retained = "";
        private volatile int maxExponent = 1000;

        @Override
        public void start(Ctx c) {
            maxExponent = c.paramI("maxExponent", 1000);
        }

        @Override
        public void onRequest(Ctx c) {
            int exp = c.rng().nextInt(2000);
            if (Math.abs(exp) > maxExponent) {
                retained = "rejected";   // вход отклоняется до разбора
                return;
            }
            retained = java.math.BigDecimal.ONE.scaleByPowerOfTen(exp).toPlainString();
            if (retained.length() > 100_000) {
                retained = retained.substring(0, 100_000);
            }
            Mechanism.hold(retained.length());
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("lastLength", retained.length());
        }
    }

    /** Скользящее окно на ArrayDeque фиксированного размера. */
    public static final class SlidingWindowDeque implements Mechanism {
        private final Deque<byte[]> window = new ArrayDeque<>();
        private volatile int maxWindow = 64;

        @Override
        public void start(Ctx c) {
            maxWindow = c.paramI("maxWindow", 64);
        }

        @Override
        public void onRequest(Ctx c) {
            byte[] e = new byte[c.paramI("eventKiB", 4) * 1024];
            synchronized (window) {
                window.addLast(e);
                while (window.size() > maxWindow) {
                    window.removeFirst();
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (window) {
                return Map.of("windowSize", window.size(), "maxWindow", maxWindow);
            }
        }
    }

    /** Генерация отчёта с последующим освобождением промежуточных структур. */
    public static final class ReportGeneration implements Mechanism {
        private volatile int reportBytes;

        @Override
        public void onRequest(Ctx c) {
            int rows = c.paramI("rows", 5_000);
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < rows; i++) {
                sb.append("row").append(i).append(';');
            }
            reportBytes = sb.length();
            Mechanism.hold(sb.length());   // отчёт уходит наружу, структуры становятся недостижимы
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("reportChars", reportBytes);
        }
    }

    /** Нормальная работа с HTTP-клиентом: один переиспользуемый клиент. */
    public static final class ReusedHttpClient implements Mechanism {
        private volatile java.net.http.HttpClient client;
        private volatile int uses;

        @Override
        public void start(Ctx c) {
            // единственный клиент на всё приложение
            client = java.net.http.HttpClient.newBuilder()
                    .connectTimeout(java.time.Duration.ofSeconds(1)).build();
        }

        @Override
        public void onRequest(Ctx c) {
            if (client != null) {
                uses++;
                Mechanism.hold(uses);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("clientUses", uses, "singleClient", client != null);
        }
    }

    /** Раздувание с ограничением: данные проверяются и отбрасываются. */
    public static final class InputValidated implements Mechanism {
        // Счётчики — AtomicLong: инкремент volatile long из рабочих потоков
        // терял обновления (поймано тестом MechanismConcurrencyTest: 467 из
        // 8000 инкрементов при 4 потоках).
        private final java.util.concurrent.atomic.AtomicLong rejected =
                new java.util.concurrent.atomic.AtomicLong();
        private final java.util.concurrent.atomic.AtomicLong accepted =
                new java.util.concurrent.atomic.AtomicLong();

        @Override
        public void onRequest(Ctx c) {
            // ДОКУМЕНТИРОВАННЫЙ ДЕФЕКТ (EXPERIMENT-1.md §2.2): прежняя выборка
            // int sizeKiB = c.rng().nextInt(maxInputKiB * 2) давала sizeKiB = 0 с
            // вероятностью 1/(2*max), после чего new byte[0] и payload[0] = 1
            // бросали ArrayIndexOutOfBoundsException (BENIGN_100 — 126 раз).
            // Фикс: нижняя граница 1; семантика валидации/отбраковки сохранена.
            int maxKiB = c.paramI("maxInputKiB", 256);
            int sizeKiB = 1 + c.rng().nextInt(Math.max(1, maxKiB * 2 - 1));
            if (sizeKiB > maxKiB) {
                rejected.incrementAndGet();   // слишком большой вход отклоняется
                return;
            }
            byte[] payload = new byte[sizeKiB * 1024];
            payload[0] = 1;
            accepted.incrementAndGet();
            Mechanism.hold(payload[0]);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("accepted", accepted.get(), "rejected", rejected.get());
        }
    }

    /** Классы загружаются один раз при старте, далее Metaspace стабильна. */
    public static final class StartupClassloadStable implements Mechanism {
        private volatile int loaded;
        private final List<Class<?>> classes = new ArrayList<>();

        @Override
        public void start(Ctx c) {
            String[] names = {"java.lang.String", "java.util.ArrayList", "java.util.HashMap",
                    "java.util.concurrent.ConcurrentHashMap", "java.nio.ByteBuffer"};
            for (String n : names) {
                try {
                    classes.add(Class.forName(n));
                    loaded++;
                } catch (Throwable ignored) {
                    // класс недоступен — не ошибка сценария
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            Mechanism.hold(loaded);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("startupClasses", loaded);
        }
    }

    /** Чтение и запись файла с корректным закрытием дескрипторов. */
    public static final class FileRoundTrip implements Mechanism {
        private volatile long bytes;
        private java.nio.file.Path tmp;

        @Override
        public void start(Ctx c) {
            try {
                tmp = java.nio.file.Files.createTempFile("benign-io-", ".bin");
            } catch (Exception e) {
                tmp = null;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            if (tmp == null) {
                return;
            }
            int kib = c.paramI("chunkKiB", 16);
            byte[] buf = new byte[kib * 1024];
            buf[0] = 1;
            try (java.nio.channels.FileChannel ch = java.nio.channels.FileChannel.open(tmp,
                    java.nio.file.StandardOpenOption.WRITE, java.nio.file.StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer bb = ByteBuffer.wrap(buf);
                ch.write(bb);   // канал закрывается try-with-resources
            } catch (Exception e) {
                c.report("file_io_error", 1);
                return;
            }
            bytes += buf.length;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("writtenKiB", bytes / 1024);
        }
    }
}
