package lab.appkit;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import lab.common.Json;

/**
 * Единый рантайм экспериментального приложения (§8 задания): HTTP-контракт
 * управления, планировщик сценария, сэмплер телеметрии и запись JFR.
 *
 * <p>Все 200 приложений используют этот рантайм, отличаясь только
 * {@link AppDefinition} — составом механизмов, параметрами и профилем нагрузки.</p>
 */
public final class App {

    private final AppDefinition def;
    private final TelemetrySampler sampler;
    private final JfrController jfr = new JfrController();
    private final List<Mechanism> mechanisms = new ArrayList<>();
    private final CtxImpl ctx;
    private final ThreadPoolExecutor workers;
    private final AtomicLong requests = new AtomicLong();
    private final AtomicLong requestsWindowStart = new AtomicLong();
    /**
     * Счётчик сбоев обработки запросов (health-gate прогона, EXPERIMENT-1.md §5).
     * Любое исключение из механизма больше НЕ роняет рабочий поток: оно
     * учитывается здесь и логируется ограниченно. Прогон с request_errors > 0
     * помечается невалидным скриптом запуска — молча в выборку не попадает.
     */
    private final AtomicLong requestErrors = new AtomicLong();
    private final long startMs = System.currentTimeMillis();
    private volatile boolean scenarioRunning = false;
    private volatile boolean stopped = false;
    private volatile String scenarioState = "IDLE";
    private volatile double intensity = 1.0;
    private volatile double baseRps;
    private volatile double baseConc;
    private volatile double measuredRps = 0;
    private volatile double queueDepth = 0;
    private Thread dispatcher;
    private Thread scheduler;
    private Thread samplerThread;
    private long lastHeapHighMs = -1;
    private final boolean safetyStopEnabled;
    private final double safetyHeapFrac;

    public App(AppDefinition def) {
        this.def = def;
        this.baseRps = def.baseRps;
        this.baseConc = def.baseConc;
        int pool = Math.max(1, (int) Math.round(def.baseConc));
        this.workers = new ThreadPoolExecutor(pool, pool, 60, TimeUnit.SECONDS,
                new LinkedBlockingQueue<>(20000),
                r -> {
                    Thread t = new Thread(r, "worker");
                    t.setDaemon(true);
                    return t;
                },
                new ThreadPoolExecutor.AbortPolicy());
        this.sampler = new TelemetrySampler(5000);
        this.ctx = new CtxImpl();
        this.safetyStopEnabled = !"true".equalsIgnoreCase(env("LEAKLAB_DISABLE_SAFETY_STOP", "false"));
        this.safetyHeapFrac = parseD(env("LEAKLAB_SAFETY_HEAP_FRAC", "0.92"), 0.92);
        for (var s : def.mechanisms) {
            mechanisms.add(s.get());
        }
    }

    public static void run(AppDefinition def) {
        try {
            new App(def).serve();
        } catch (Exception e) {
            System.err.println("FATAL: " + e);
            e.printStackTrace();
            System.exit(1);
        }
    }

    // ------------------------------------------------------------------ serve

    private void serve() throws Exception {
        int port = Integer.parseInt(env("LEAKLAB_PORT", "8080"));
        String jfrFile = env("LEAKLAB_JFR_FILE", "data/jfr/app.jfr");
        long sampleMs = Long.parseLong(env("LEAKLAB_SAMPLE_MS", String.valueOf(def.sampleMs)));
        long dumpMs = Long.parseLong(env("LEAKLAB_JFR_DUMP_MS", "10000"));
        boolean autoStart = Boolean.parseBoolean(env("LEAKLAB_AUTO_START", "false"));
        long startDelaySec = Long.parseLong(env("LEAKLAB_START_DELAY_SEC", "0"));
        long durationSec = Long.parseLong(env("LEAKLAB_DURATION_SEC", "0"));

        samplerThread = daemon("sampler", () -> {
            while (!stopped) {
                try {
                    sampler.sample(Instant.now().toEpochMilli() / 1000.0);
                } catch (Throwable t) {
                    ctx.report("sampler_error", 1);
                }
                sleep(sampleMs);
            }
        });
        samplerThread.start();

        jfr.start(Path.of(jfrFile), dumpMs);
        for (Mechanism m : mechanisms) {
            m.start(ctx);
        }
        startDispatcher();
        startScheduler();

        if (autoStart) {
            Thread t = daemon("autostart", () -> {
                sleep(startDelaySec * 1000);
                startScenario();
            });
            t.start();
        }
        if (durationSec > 0) {
            Thread t = daemon("duration", () -> {
                sleep(durationSec * 1000);
                stopScenario();
            });
            t.start();
        }
        startWatchdog();

        HttpServer server = HttpServer.create(new InetSocketAddress(port), 0);
        server.createContext("/", this::handle);
        server.setExecutor(java.util.concurrent.Executors.newFixedThreadPool(4, r -> {
            Thread t = new Thread(r, "http");
            t.setDaemon(true);
            return t;
        }));
        server.start();
        System.out.println("LEAKLAB_READY scenario=" + def.scenarioId + " port=" + port
                + " jfr=" + Path.of(jfrFile).toAbsolutePath());
        System.out.flush();

        Runtime.getRuntime().addShutdownHook(new Thread(this::shutdown, "shutdown-hook"));
        while (!stopped) {
            sleep(500);
        }
        server.stop(0);
    }

    private void startDispatcher() {
        dispatcher = daemon("dispatcher", () -> {
            long last = System.currentTimeMillis();
            double acc = 0;
            long windowStart = System.currentTimeMillis();
            long windowRequests = 0;
            while (!stopped) {
                long now = System.currentTimeMillis();
                long dt = now - last;
                last = now;
                if (dt <= 0) {
                    sleep(20);
                    continue;
                }
                if (scenarioRunning) {
                    double tSec = (now - startMs) / 1000.0;
                    double prof = def.profile.at(tSec, ctx.rng(), def.seed);
                    double rps = Math.max(0, baseRps * intensity * prof);
                    acc += rps * dt / 1000.0;
                    int n = (int) acc;
                    acc -= n;
                    for (int i = 0; i < n; i++) {
                        try {
                            workers.execute(ctx::handleRequest);
                        } catch (Exception rejected) {
                            // Насыщение намеренно: сценарии истощения потока/очереди (§docx 5.4, 5.5).
                        }
                    }
                    queueDepth = workers.getQueue().size();
                }
                long rq = requests.get();
                if (now - windowStart >= 1000) {
                    measuredRps = (rq - windowRequests) * 1000.0 / (now - windowStart);
                    windowStart = now;
                    windowRequests = rq;
                }
                ctx.setLoad(measuredRps, workers.getActiveCount(), queueDepth);
                sampler.setLoad(measuredRps, workers.getActiveCount(), queueDepth);
                sleep(100);
            }
        });
        dispatcher.start();
    }

    private void startScheduler() {
        scheduler = daemon("scheduler", () -> {
            while (!stopped) {
                if (scenarioRunning) {
                    for (Mechanism m : mechanisms) {
                        try {
                            m.step(ctx);
                        } catch (OutOfMemoryError oom) {
                            handleOom(oom);
                        } catch (Throwable t) {
                            ctx.report("mechanism_error_" + m.getClass().getSimpleName(), 1);
                        }
                    }
                }
                sleep(def.tickMs);
            }
        });
        scheduler.start();
    }

    /**
     * Сторож: сценарий не должен бесконтрольно исчерпать память хоста (§6.4 задания).
     * При устойчивом приближении к потолку кучи рост останавливается (сценарий
     * переводится в состояние {@code STOPPED_SAFETY}), процесс продолжает работу.
     */
    private void startWatchdog() {
        daemon("watchdog", () -> {
            while (!stopped) {
                TelemetrySampler.Sample s = sampler.latest();
                if (s != null && s.heapHasMax && s.heapMaxMiB > 0) {
                    double frac = s.heapUsedMiB / s.heapMaxMiB;
                    long now = System.currentTimeMillis();
                    if (frac >= safetyHeapFrac) {
                        if (lastHeapHighMs < 0) {
                            lastHeapHighMs = now;
                        } else if (now - lastHeapHighMs > 15000 && safetyStopEnabled && scenarioRunning) {
                            scenarioState = "STOPPED_SAFETY";
                            scenarioRunning = false;
                            ctx.report("safety_stop", 1);
                        }
                    } else {
                        lastHeapHighMs = -1;
                    }
                }
                sleep(1000);
            }
        }).start();
    }

    private void handleOom(OutOfMemoryError oom) {
        ctx.report("out_of_memory", 1);
        scenarioState = "OOM";
        scenarioRunning = false;
        System.err.println("OutOfMemoryError in scenario: " + oom.getMessage());
    }

    private void startScenario() {
        if (scenarioRunning) {
            return;
        }
        for (Mechanism m : mechanisms) {
            m.setIntensity(intensity);
        }
        scenarioRunning = true;
        scenarioState = "RUNNING";
    }

    private void stopScenario() {
        scenarioRunning = false;
        if (!"STOPPED_SAFETY".equals(scenarioState) && !"OOM".equals(scenarioState)) {
            scenarioState = "STOPPED";
        }
        for (Mechanism m : mechanisms) {
            try {
                m.stop();
            } catch (Throwable ignored) {
                // остановка должна быть максимально надёжной
            }
        }
    }

    private void shutdown() {
        if (stopped) {
            return;
        }
        stopped = true;
        stopScenario();
        jfr.stop();
        try {
            workers.shutdownNow();
        } catch (Exception ignored) {
            // завершение воркеров не критично
        }
    }

    // ------------------------------------------------------------------ HTTP

    private void handle(HttpExchange ex) throws IOException {
        try {
            String path = ex.getRequestURI().getPath();
            String method = ex.getRequestMethod();
            Map<String, Object> body = Map.of();
            String reqBody = new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            if (!reqBody.isBlank() && reqBody.trim().startsWith("{")) {
                body = Json.asMap(Json.parse(reqBody));
            }
            Object resp;
            switch (path) {
                case "/health":
                    resp = health();
                    break;
                case "/info":
                    resp = info();
                    break;
                case "/state":
                    resp = state();
                    break;
                case "/scenario/start":
                    startScenario();
                    resp = state();
                    break;
                case "/scenario/stop":
                    stopScenario();
                    resp = state();
                    break;
                case "/scenario/intensity": {
                    Double v = Json.dbl(body, "value", null);
                    if (v != null) {
                        intensity = Math.max(0, v);
                        for (Mechanism m : mechanisms) {
                            m.setIntensity(intensity);
                        }
                    }
                    resp = state();
                    break;
                }
                case "/scenario/load": {
                    Double r = Json.dbl(body, "rps", null);
                    Double c = Json.dbl(body, "concurrency", null);
                    if (r != null) {
                        baseRps = Math.max(0, r);
                    }
                    if (c != null) {
                        baseConc = Math.max(1, c);
                    }
                    resp = state();
                    break;
                }
                case "/scenario/metadata":
                    resp = def.metadata();
                    break;
                case "/telemetry/snapshot":
                    resp = snapshot();
                    break;
                case "/telemetry/samples":
                    resp = samples(ex);
                    break;
                case "/telemetry/prometheus": {
                    byte[] b = sampler.prometheus().getBytes(StandardCharsets.UTF_8);
                    ex.getResponseHeaders().add("Content-Type", "text/plain; version=0.0.4");
                    ex.sendResponseHeaders(200, b.length);
                    try (OutputStream os = ex.getResponseBody()) {
                        os.write(b);
                    }
                    return;
                }
                case "/jfr/dump":
                    jfr.dumpQuietly();
                    resp = Map.of("file", String.valueOf(jfr.file()));
                    break;
                case "/jfr/retention": {
                    // Снимок с path-to-gc-roots=true (f24, §7): без него пути
                    // удержания не записываются. Может занять секунды (BFS).
                    Path rf = jfr.retentionDump();
                    resp = Map.of("file", String.valueOf(rf));
                    break;
                }
                case "/shutdown":
                    resp = Map.of("status", "stopping");
                    respond(ex, 200, resp);
                    new Thread(this::shutdown).start();
                    return;
                default:
                    respond(ex, 404, Map.of("error", "not found", "path", path));
                    return;
            }
            respond(ex, 200, resp);
        } catch (Throwable t) {
            respond(ex, 500, Map.of("error", String.valueOf(t)));
        }
    }

    private Map<String, Object> health() {
        Map<String, Object> m = Json.obj();
        m.put("ready", true);
        m.put("state", stopped ? "STOPPED" : "SERVING");
        m.put("scenario_state", scenarioState);
        return m;
    }

    private Map<String, Object> info() {
        Map<String, Object> m = Json.obj();
        m.put("scenario", def.metadata());
        m.put("run_id", env("LEAKLAB_RUN_ID", def.experimentId));
        m.put("pid", ProcessHandle.current().pid());
        m.put("jvm_start_time_ms", java.lang.management.ManagementFactory.getRuntimeMXBean().getStartTime());
        m.put("app_start_time_ms", startMs);
        m.put("jvm_input_arguments", java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments());
        m.put("java_version", System.getProperty("java.version"));
        m.put("available_processors", Runtime.getRuntime().availableProcessors());
        m.put("container_telemetry_available", sampler.containerAvailable());
        m.put("jfr_file", String.valueOf(jfr.file()));
        return m;
    }

    private Map<String, Object> state() {
        Map<String, Object> m = Json.obj();
        m.put("state", stopped ? "STOPPED" : "SERVING");
        m.put("scenario_state", scenarioState);
        m.put("intensity", intensity);
        m.put("base_rps", baseRps);
        m.put("base_concurrency", baseConc);
        m.put("measured_rps", measuredRps);
        m.put("queue_depth", queueDepth);
        m.put("requests_total", requests.get());
        m.put("request_errors", requestErrors.get());
        m.put("uptime_ms", System.currentTimeMillis() - startMs);
        m.put("mechanism_stats", mechanismStats());
        return m;
    }

    private Map<String, Object> mechanismStats() {
        Map<String, Object> m = Json.obj();
        for (Mechanism mech : mechanisms) {
            try {
                m.put(mech.getClass().getSimpleName(), mech.stats());
            } catch (Throwable ignored) {
                // статистика конкретного механизма не критична
            }
        }
        return m;
    }

    private Map<String, Object> snapshot() {
        Map<String, Object> m = Json.obj();
        TelemetrySampler.Sample s = sampler.latest();
        m.put("metadata", def.metadata());
        m.put("state", state());
        m.put("sample", s == null ? null : s.toJson());
        m.put("latest_seq", sampler.latestSeq());
        m.put("diagnostics", ctx.diagnostics());
        return m;
    }

    private Map<String, Object> samples(HttpExchange ex) {
        long since = 0;
        String q = ex.getRequestURI().getQuery();
        if (q != null) {
            for (String kv : q.split("&")) {
                String[] p = kv.split("=");
                if (p.length == 2 && "since".equals(p[0])) {
                    try {
                        since = Long.parseLong(p[1]);
                    } catch (NumberFormatException ignored) {
                        // некорректный since — читаем с начала кольца
                    }
                }
            }
        }
        List<Object> arr = Json.arr();
        List<TelemetrySampler.Sample> ss = sampler.since(since);
        for (TelemetrySampler.Sample s : ss) {
            arr.add(s.toJson());
        }
        Map<String, Object> m = Json.obj();
        m.put("since", since);
        m.put("latest_seq", sampler.latestSeq());
        m.put("count", ss.size());
        m.put("samples", arr);
        return m;
    }

    private void respond(HttpExchange ex, int code, Object body) throws IOException {
        byte[] b = Json.write(body, true).getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().add("Content-Type", "application/json; charset=utf-8");
        ex.sendResponseHeaders(code, b.length);
        try (OutputStream os = ex.getResponseBody()) {
            os.write(b);
        }
    }

    // ------------------------------------------------------------------ helpers

    private final class CtxImpl implements Ctx {
        private final Random rng = new Random(def.seed);
        private final Map<String, Double> diag = new ConcurrentHashMap<>();

        @Override
        public Random rng() {
            return rng;
        }

        @Override
        public double intensity() {
            return intensity;
        }

        @Override
        public boolean running() {
            return scenarioRunning && !stopped;
        }

        @Override
        public long now() {
            return System.currentTimeMillis();
        }

        @Override
        public Map<String, Object> params() {
            return def.params;
        }

        @Override
        public double param(String k, double dflt) {
            Object ov = ParamOverrides.get(def.scenarioId, k);
            Object v = ov != null ? ov : def.params.get(k);
            if (v instanceof Number) {
                return ((Number) v).doubleValue();
            }
            return dflt;
        }

        @Override
        public int paramI(String k, int dflt) {
            return (int) param(k, dflt);
        }

        @Override
        public String paramS(String k, String dflt) {
            Object ov = ParamOverrides.get(def.scenarioId, k);
            Object v = ov != null ? ov : def.params.get(k);
            return v == null ? dflt : v.toString();
        }

        @Override
        public void recordRequest() {
            requests.incrementAndGet();
        }

        @Override
        public void report(String key, double value) {
            diag.put(key, value);
        }

        @Override
        public void setLoad(double rps, double conc, double queue) {
            // нагрузка собирается диспетчером и попадает в сэмплер; здесь — реестр диспетчера.
        }

        void handleRequest() {
            try {
                for (Mechanism m : mechanisms) {
                    // Стенд-фикс: механизмы используют несинхронизированные
                    // коллекции (ArrayList/HashMap) и вызываются из пула
                    // воркеров. Сериализация per-mechanism убирает гонки
                    // (наблюдался AIOOBE в InputRetention) без изменения
                    // per-request семантики утечки.
                    synchronized (m) {
                        m.onRequest(this);
                    }
                }
                recordRequest();
            } catch (OutOfMemoryError oom) {
                handleOom(oom);
            } catch (Throwable t) {
                // Health-gate: дефект сценария не должен убивать воркер и
                // заваливать stderr тысячами стеков. Полный стек — только для
                // первых трёх; далее одна строка на каждую 1000-ю ошибку.
                long n = requestErrors.incrementAndGet();
                if (n <= 3) {
                    System.err.println("REQUEST_ERROR #" + n + " mechanism failure:");
                    t.printStackTrace();
                } else if (n % 1000 == 0) {
                    System.err.println("REQUEST_ERROR #" + n + " (подробности выше): " + t);
                }
            }
        }

        Map<String, Object> diagnostics() {
            Map<String, Object> m = Json.obj();
            for (Map.Entry<String, Double> e : diag.entrySet()) {
                m.put(e.getKey(), e.getValue());
            }
            return m;
        }
    }

    private static Thread daemon(String name, Runnable r) {
        Thread t = new Thread(r, name);
        t.setDaemon(true);
        return t;
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(Math.max(1, ms));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private static String env(String k, String d) {
        String v = System.getenv(k);
        return v == null || v.isBlank() ? d : v;
    }

    private static double parseD(String s, double d) {
        try {
            return Double.parseDouble(s);
        } catch (Exception e) {
            return d;
        }
    }

    /** Значения по умолчанию для env-переменной с числом. */
    public static int envInt(String k, int d) {
        return Integer.parseInt(env(k, String.valueOf(d)));
    }

    /** Убедиться, что каталог существует. */
    public static Path ensureDir(Path p) throws IOException {
        Files.createDirectories(p);
        return p;
    }
}
