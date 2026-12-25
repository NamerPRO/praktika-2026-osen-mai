package lab.telemetry;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import lab.common.Http;
import lab.common.Json;
import lab.detector.Bundle;
import lab.detector.Detector;
import lab.detector.Params;

/**
 * Сборщик телеметрии (§5 задания). Не зависит от конкретного приложения: любое
 * приложение наблюдаются одинаковым способом — через его контрольный HTTP-контракт
 * (§8) и JFR-запись.
 *
 * <p>Последовательность: дождаться готовности → снять метаданные → (опционально)
 * запустить сценарий → с фиксированным интервалом забирать новые сэмплы
 * ({@code /telemetry/samples?since=}) → остановить сценарий → прочитать JFR →
 * собрать единый {@code TelemetryBundle} и (опционально) прогнать детектор.</p>
 *
 * <p>Артефакты запуска в каталоге {@code --out}:
 * {@code info.json}, {@code metadata.json}, {@code raw_samples.jsonl},
 * {@code bundle.json} и, при {@code --detect}, {@code result.json}.</p>
 */
public final class Collector {

    /** Fields copied from raw samples into the per-second {@code threads} series. */
    private static final String[] THREAD_SERIES_FIELDS = {
            "threadCount", "daemonThreadCount", "peakThreadCount", "startedThreadCount",
            "newCount", "runnableCount", "blockedCount", "waitingCount",
            "timedWaitingCount", "terminatedCount",
            "deadlockedCount", "monitorDeadlockedCount", "ownableDeadlockedCount",
            "blockedCountTotal", "blockedTimeMsTotal",
            "waitedCountTotal", "waitedTimeMsTotal",
            "cpuTimeTotalMs", "allocatedBytesTotal", "allocatedBytesMax"
    };

    public static void main(String[] args) throws Exception {
        Map<String, String> a = parseArgs(args);
        String host = a.getOrDefault("host", "127.0.0.1");
        int port = Integer.parseInt(a.getOrDefault("port", "8080"));
        String base = "http://" + host + ":" + port;
        Path out = Path.of(a.getOrDefault("out", "runs/local"));
        String runId = a.getOrDefault("run-id", "local");
        long intervalMs = Long.parseLong(a.getOrDefault("interval-ms", "1000"));
        long durationSec = Long.parseLong(a.getOrDefault("duration-sec", "0"));
        boolean autoStart = !"false".equalsIgnoreCase(a.getOrDefault("auto-start", "true"));
        boolean detect = Boolean.parseBoolean(a.getOrDefault("detect", "false"));
        String jfrPath = a.get("jfr");
        long pollTimeoutSec = Long.parseLong(a.getOrDefault("ready-timeout-sec", "60"));

        Files.createDirectories(out);
        System.out.println("COLLECTOR target=" + base + " out=" + out.toAbsolutePath());

        // 1. Готовность.
        if (!waitReady(base, pollTimeoutSec)) {
            System.err.println("App not ready at " + base);
            System.exit(3);
        }

        Map<String, Object> info = Json.asMap(Json.parse(Http.get(base + "/info", 10)));
        Map<String, Object> meta = Json.asMap(Json.parse(Http.get(base + "/scenario/metadata", 10)));
        write(out.resolve("info.json"), Json.write(info, true));
        write(out.resolve("metadata.json"), Json.write(meta, true));

        String appId = a.getOrDefault("app-id", Json.str(meta, "scenario_id", runId));
        String scenarioId = Json.str(meta, "scenario_id", appId);

        // 2. Запуск сценария.
        if (autoStart) {
            Http.postJson(base + "/scenario/start", Map.of(), 10);
        }

        // 3. Сбор сэмплов. Окно измерения начинается здесь: T_obs отсчитывается от
        // начала записи, а не от старта JVM (§4 Final2.md). Синхронизируемся на
        // текущем номере сэмпла и берём только новые, чтобы прогрев JVM (IdleSec)
        // не попадал в окно наблюдения.
        double recordStartSec = System.currentTimeMillis() / 1000.0;
        long since = 0;
        try {
            Map<String, Object> snap = Json.asMap(Json.parse(Http.get(base + "/telemetry/snapshot", 10)));
            Long latest = Json.lng(snap, "latest_seq", null);
            if (latest != null) {
                since = latest;
            }
        } catch (Exception ignored) {
            // снапшот недоступен — начнём с нуля, лишнее отфильтруем по времени
        }
        List<Object> rawSamples = new ArrayList<>();
        // Счётчики состояния приложения из /state (каждый сэмпл-тик): заполнение
        // механизмов (напр., cacheEntries/maxEntries), request_errors. Это
        // ДИАГНОСТИЧЕСКИЙ ряд (в каналы детектора не входит): нужен, чтобы
        // связать рост кучи с заполнением проектной ёмкости сценария
        // (пилот подтверждающих окон, BOUNDED_CACHE_SOLUTION-1.md §5-6).
        List<Map<String, Object>> stateStats = new ArrayList<>();
        StringBuilder jsonl = new StringBuilder();
        long startWall = System.currentTimeMillis();
        long lastLog = 0;
        while (true) {
            try {
                Map<String, Object> resp = Json.asMap(Json.parse(
                        Http.get(base + "/telemetry/samples?since=" + since, 10)));
                List<Object> ss = Json.asList(resp.get("samples"));
                if (ss != null) {
                    for (Object sObj : ss) {
                        Map<String, Object> s = Json.asMap(sObj);
                        Long seq = Json.lng(s, "seq", null);
                        if (seq != null && seq > since) {
                            since = seq;
                        }
                        double ts = Json.dbl(s, "t", Double.NaN);
                        if (!Double.isNaN(ts) && ts < recordStartSec - 2.0) {
                            continue;   // сэмпл до начала окна измерения
                        }
                        rawSamples.add(sObj);
                        jsonl.append(Json.write(sObj)).append('\n');
                    }
                }
            } catch (Exception e) {
                // Пропуск опроса не прерывает сбор; фиксируем в журнале ниже.
            }
            try {
                Map<String, Object> st = Json.asMap(Json.parse(Http.get(base + "/state", 10)));
                Map<String, Object> row = Json.obj();
                row.put("t", System.currentTimeMillis() / 1000.0);
                Long rt = Json.lng(st, "requests_total", null);
                Long re = Json.lng(st, "request_errors", null);
                if (rt != null) {
                    row.put("requests_total", rt);
                }
                if (re != null) {
                    row.put("request_errors", re);
                }
                Object ms = st.get("mechanism_stats");
                if (ms instanceof Map) {
                    row.put("mechanisms", ms);
                }
                stateStats.add(row);
            } catch (Exception ignored) {
                // диагностический ряд: пропуск не критичен
            }
            long elapsed = System.currentTimeMillis() - startWall;
            if (elapsed - lastLog > 15000) {
                lastLog = elapsed;
                System.out.println("COLLECTOR samples=" + rawSamples.size() + " elapsedSec=" + (elapsed / 1000));
            }
            if (durationSec > 0 && elapsed >= durationSec * 1000L) {
                break;
            }
            if (isStopped(base) && rawSamples.size() > 2) {
                break;
            }
            Thread.sleep(Math.max(50, intervalMs));
        }

        // 3. Финальный дамп НЕПРЕРЫВНОЙ записи — СТРОГО ДО снимка удержаний.
        // Порядок критичен: JFR.dump path-to-gc-roots=true эмитит в живой
        // буфер всплеск выборок с цепочками (t = момент снимка, за концом
        // окна). Дамп после снимка записал бы всплеск в app.jfr, и G2
        // затянула бы его в последнее окно (клэмп wi, см.
        // JfrController.retentionDump). Поэтому: дамп окна -> снимок ->
        // stop -> чтение; после снимка app.jfr не пишется вовсе
        // (retentionDump замораживает периодический дампер, stop() не
        // перезаписывает файл).
        try {
            Http.get(base + "/jfr/dump", 10);
        } catch (Exception ignored) {
            // дамп — не критичен
        }

        // 3a. Снимок удержаний (path-to-gc-roots=true) — ДО остановки сценария,
        // пока удерживаемые объекты живы (BoundedCache.stop() очищает кэш).
        // Штатный Recording.dump() путей не пишет; без этого снимка f24
        // «повторяемость путей удержания» (§7) невычислима (см.
        // JfrController.retentionDump).
        List<Map<String, Object>> retentionSamples = new ArrayList<>();
        try {
            // Триггерим снимок в приложении. Файл читаем по ХОСТОВОМУ пути —
            // sibling переданного --jfr: в Docker приложение пишет во
            // внутриконтейнерный /lab/runs/..., недоступный с хоста, но тот же
            // каталог смонтирован и совпадает с hostJfr.
            Http.postJson(base + "/jfr/retention", Map.of(), 180);
            Path jfrForRetention = jfrPath != null ? Path.of(jfrPath)
                    : Path.of(Json.str(info, "jfr_file", ""));
            Path retention = out.resolve("app.retention.jfr");
            if (jfrForRetention.getFileName() != null) {
                String fn = jfrForRetention.getFileName().toString();
                int dot = fn.lastIndexOf('.');
                String stem = dot > 0 ? fn.substring(0, dot) : fn;
                retention = jfrForRetention.resolveSibling(stem + ".retention.jfr");
            }
            JfrReader.JfrData rd = JfrReader.read(retention, recordStartSec);
            for (Map<String, Object> s : rd.oldSamples) {
                Object ch = s.get("referrerChain");
                if (ch instanceof List && ((List<?>) ch).size() >= 2) {
                    retentionSamples.add(s);
                }
            }
            System.out.println("COLLECTOR retention samples=" + rd.oldSamples.size()
                    + " withChains=" + retentionSamples.size() + " file=" + retention);
        } catch (Exception e) {
            System.out.println("COLLECTOR retention snapshot unavailable: " + e);
        }

        // 4. Остановка сценария. Дампа здесь больше НЕТ: после снимка
        // app.jfr не пишется (см. шаг 3), иначе всплеск снимка попал бы в
        // измеряемый файл.
        try {
            Http.postJson(base + "/scenario/stop", Map.of(), 10);
        } catch (Exception ignored) {
            // остановка идемпотентна
        }
        Thread.sleep(500);

        write(out.resolve("raw_samples.jsonl"), jsonl.toString());

        // 5. JFR.
        Path jfr = jfrPath != null ? Path.of(jfrPath)
                : Path.of(Json.str(info, "jfr_file", ""));
        JfrReader.JfrData jd = JfrReader.read(jfr, recordStartSec);

        // 6. Сборка пакета.
        Map<String, Object> bundle = buildBundle(runId, appId, scenarioId, meta, info, rawSamples, jd,
                recordStartSec, retentionSamples, stateStats);
        write(out.resolve("bundle.json"), Json.write(bundle, true));
        System.out.println("COLLECTOR bundle written samples=" + rawSamples.size()
                + " gc=" + jd.gc.size() + " oldSamples=" + jd.oldSamples.size()
                + " stateStats=" + (stateStats == null ? 0 : stateStats.size())
                + " jfrEvents=" + jd.eventCount);

        // 7. Детектор.
        if (detect) {
            Params p = Params.defaults();
            if (a.containsKey("params")) {
                p = Params.fromJson(Json.asMap(Json.parse(Files.readString(Path.of(a.get("params"))))));
            }
            Map<String, Object> result = Detector.detect(Bundle.fromJson(bundle), p,
                    List.of(), List.of(), null);
            write(out.resolve("result.json"), Json.write(result, true));
            String verdict = Json.str(Json.asMap(result.get("verdicts")).get("H_heap"), "verdict", "?");
            System.out.println("COLLECTOR verdict=" + verdict);
        }
        System.out.println("COLLECTOR done");
    }

    /** Собрать пакет телеметрии из сэмплов приложения и данных JFR. */
    public static Map<String, Object> buildBundle(String runId, String appId, String scenarioId,
                                                  Map<String, Object> meta, Map<String, Object> info,
                                                  List<Object> rawSamples, JfrReader.JfrData jd,
                                                  double recordStartSec,
                                                  List<Map<String, Object>> retentionSamples,
                                                  List<Map<String, Object>> stateStats) {
        Map<String, Object> b = Json.obj();
        b.put("runId", runId);
        b.put("appId", appId);
        b.put("scenarioId", scenarioId);
        b.put("scenarioType", Json.str(meta, "scenario_type", "unknown"));
        b.put("scenarioClass", Json.str(meta, "scenario_class", "unknown"));
        b.put("expectedGrowthPattern", Json.str(meta, "expected_growth_pattern", null));
        Object seed = meta.get("seed");
        b.put("seed", seed == null ? 0.0 : seed);
        b.put("leakTypes", meta.getOrDefault("leak_types", Json.arr()));
        b.put("expectedMemoryDomain", meta.getOrDefault("expected_memory_domain", Json.arr()));

        List<Object> heap = Json.arr();
        List<Object> metaspace = Json.arr();
        List<Object> container = Json.arr();
        List<Object> load = Json.arr();
        List<Object> allocRate = Json.arr();
        List<Object> oldGenJmx = Json.arr();
        List<Object> classLoading = Json.arr();
        List<Object> threads = Json.arr();
        Map<String, Object> threadSupport = null;

        double tFirst = Double.NaN;
        double tLast = Double.NaN;
        for (Object so : rawSamples) {
            Map<String, Object> s = Json.asMap(so);
            double t = Json.dbl(s, "t", Double.NaN);
            if (Double.isNaN(t)) {
                continue;
            }
            if (Double.isNaN(tFirst)) {
                tFirst = t;
            }
            tLast = t;

            Map<String, Object> h = Json.obj();
            h.put("t", t);
            h.put("heapUsedMiB", s.get("heapUsedMiB"));
            h.put("heapCommittedMiB", s.get("heapCommittedMiB"));
            h.put("heapMaxMiB", s.get("heapMaxMiB"));
            h.put("nonHeapUsedMiB", s.get("nonHeapUsedMiB"));
            h.put("metaUsedMiB", s.get("metaUsedMiB"));
            h.put("metaCommittedMiB", s.get("metaCommittedMiB"));
            h.put("oldGenUsedMiB", s.get("oldGenUsedMiB"));
            h.put("oldGenCommittedMiB", s.get("oldGenCommittedMiB"));
            h.put("oldGenMaxMiB", s.get("oldGenMaxMiB"));
            h.put("oldGenPool", s.get("oldGenPool"));
            h.put("threadCount", s.get("threadCount"));
            heap.add(h);

            if (threadSupport == null) {
                Object tsObj = s.get("threadSupport");
                if (tsObj instanceof Map) {
                    threadSupport = Json.asMap(tsObj);
                }
            }
            Map<String, Object> th = Json.obj();
            th.put("t", t);
            for (String field : THREAD_SERIES_FIELDS) {
                th.put(field, s.get(field));
            }
            threads.add(th);

            Map<String, Object> m = Json.obj();
            m.put("t", t);
            m.put("usedMiB", s.get("metaUsedMiB"));
            m.put("committedMiB", s.get("metaCommittedMiB"));
            m.put("reservedMiB", s.get("metaReservedMiB"));
            m.put("maxMiB", s.get("metaMaxMiB"));
            m.put("classUsedMiB", s.get("metaClassUsedMiB"));
            m.put("classCommittedMiB", s.get("metaClassCommittedMiB"));
            metaspace.add(m);

            Map<String, Object> c = Json.obj();
            c.put("t", t);
            c.put("memCurMiB", s.get("memCurMiB"));
            c.put("memLimitMiB", s.get("memLimitMiB"));
            c.put("anonMiB", s.get("anonMiB"));
            c.put("fileMiB", s.get("fileMiB"));
            c.put("rssMiB", s.get("rssMiB"));
            c.put("directCount", s.get("directCount"));
            c.put("directMemoryMiB", s.get("directMemoryMiB"));
            c.put("directCapacityMiB", s.get("directCapacityMiB"));
            c.put("mappedCount", s.get("mappedCount"));
            c.put("mappedMemoryMiB", s.get("mappedMemoryMiB"));
            c.put("mappedCapacityMiB", s.get("mappedCapacityMiB"));
            container.add(c);

            if (s.get("oldGenUsedMiB") instanceof Number) {
                Map<String, Object> og = Json.obj();
                og.put("t", t);
                og.put("source", "jmx");
                og.put("usedMiB", s.get("oldGenUsedMiB"));
                og.put("committedMiB", s.get("oldGenCommittedMiB"));
                og.put("maxMiB", s.get("oldGenMaxMiB"));
                og.put("pool", s.get("oldGenPool"));
                og.put("heapUsedMiB", s.get("heapUsedMiB"));
                og.put("heapCommittedMiB", s.get("heapCommittedMiB"));
                oldGenJmx.add(og);
            }
            if (s.get("loadedClassCount") instanceof Number) {
                Map<String, Object> cl = Json.obj();
                cl.put("t", t);
                cl.put("loadedClassCount", s.get("loadedClassCount"));
                cl.put("totalLoadedClassCount", s.get("totalLoadedClassCount"));
                cl.put("unloadedClassCount", s.get("unloadedClassCount"));
                classLoading.add(cl);
            }

            Map<String, Object> l = Json.obj();
            l.put("t", t);
            l.put("rps", s.get("rps") == null ? 0 : s.get("rps"));
            l.put("conc", s.get("conc") == null ? 0 : s.get("conc"));
            l.put("queue", s.get("queue") == null ? 0 : s.get("queue"));
            load.add(l);

            Object alloc = s.get("allocRateMiBps");
            if (alloc instanceof Number) {
                Map<String, Object> al = Json.obj();
                al.put("t", t);
                al.put("mibps", alloc);
                allocRate.add(al);
            }
        }

        // Metaspace из JFR, если приложение не отдало (резервный источник).
        if (metaspace.isEmpty() && !jd.metaspace.isEmpty()) {
            metaspace.addAll(jd.metaspace);
        }

        // Режим B (JMX): для каждого сэмпла OldGen находим последний завершённый
        // естественный Full GC (из JFR), сохраняем gcId/время/задержку после него.
        // Это позволяет Python-анализу проверить lag <= tol и не смешивать источники.
        enrichOldGenJmxWithFullGcLag(oldGenJmx, jd);

        double jvmStart = Double.NaN;
        Long jvmStartMs = Json.lng(info, "jvm_start_time_ms", null);
        if (jvmStartMs != null) {
            jvmStart = jvmStartMs / 1000.0;
        }

        double startSec = Double.isNaN(tFirst)
                ? (recordStartSec > 0 ? recordStartSec : Double.NaN) : tFirst;
        Map<String, Object> rec = Json.obj();
        rec.put("startSec", Double.isNaN(startSec) ? null : startSec);
        rec.put("endSec", Double.isNaN(tLast) ? null : tLast);
        rec.put("durationSec", (Double.isNaN(startSec) || Double.isNaN(tLast)) ? null : tLast - startSec);
        rec.put("jvmStartSec", Double.isNaN(jvmStart) ? null : jvmStart);
        b.put("recording", rec);

        // Если ряд сэмплов пуст, используем JFR-времена как границы.
        if (Double.isNaN(tFirst) && !jd.gc.isEmpty()) {
            double a = ((Number) jd.gc.get(0).get("t")).doubleValue();
            double z = ((Number) jd.gc.get(jd.gc.size() - 1).get("t")).doubleValue();
            rec.put("startSec", a);
            rec.put("endSec", z);
            rec.put("durationSec", z - a);
        }

        b.put("schemaVersion", 2);
        b.put("gc", jd.gc);
        b.put("gcCollections", jd.gcCollections);
        b.put("pauses", jd.pauses);
        b.put("gcPhasePauses", jd.gcPhasePauses);
        b.put("oldGenJmx", oldGenJmx);
        b.put("metaspace", metaspace);
        b.put("classLoad", jd.classLoad);
        b.put("classUnload", jd.classUnload);
        b.put("classLoading", classLoading);
        b.put("oldSamples", jd.oldSamples);
        b.put("directBuffers", jd.directBuffers);
        b.put("nativeMemoryTotal", jd.nativeMemoryTotal);
        b.put("nativeMemoryByType", jd.nativeMemoryByType);
        // Снимок удержаний (f24, §7): выборки из дампа path-to-gc-roots=true с
        // реальными цепочками (referrerChain длиной > 1) и описанием GC-корня.
        b.put("retention", retentionSamples == null ? Json.arr() : retentionSamples);
        // Диагностический ряд состояния приложения (/state): заполнение
        // механизмов и request_errors по секундам. В каналы детектора НЕ
        // входит; назначение — связывать рост кучи с проектной ёмкостью
        // сценария (см. BOUNDED_CACHE_SOLUTION-1.md §5-6).
        b.put("stateStats", stateStats == null ? Json.arr() : stateStats);
        b.put("objectCount", jd.objectCount);
        b.put("objectCountAfterGc", jd.objectCountAfterGc);
        if (threadSupport == null) {
            threadSupport = Json.obj();
            threadSupport.put("threadMxBean", Boolean.FALSE);
            threadSupport.put("threadContention", Boolean.FALSE);
            threadSupport.put("threadCpuTime", Boolean.FALSE);
            threadSupport.put("threadAllocatedBytes", Boolean.FALSE);
            threadSupport.put("deadlockDetection", Boolean.FALSE);
        }

        b.put("container", container);
        b.put("heap", heap);
        b.put("threads", threads);
        b.put("threadSupport", threadSupport);
        b.put("load", load);
        b.put("allocRate", allocRate);

        Map<String, Object> sampling = Json.obj();
        sampling.put("enabled", !jd.oldSamples.isEmpty());
        sampling.put("intervalMs", 1000);
        sampling.put("cutoffMiB", null);
        sampling.put("configChanged", false);
        b.put("sampling", sampling);

        List<Object> warns = Json.arr();
        warns.addAll(jd.warnings);
        b.put("collectionWarnings", warns);
        List<Object> errs = Json.arr();
        errs.addAll(jd.errors);
        b.put("collectionErrors", errs);
        return b;
    }

    // -------------------------------------------------------------- helpers

    private static void enrichOldGenJmxWithFullGcLag(List<Object> oldGenJmx, JfrReader.JfrData jd) {
        if (oldGenJmx == null || oldGenJmx.isEmpty()) {
            return;
        }
        Map<Long, Double> durById = new LinkedHashMap<>();
        if (jd.gcCollections != null) {
            for (Map<String, Object> c : jd.gcCollections) {
                double idD = numOrNaN(c.get("gcId"));
                double dur = numOrNaN(c.get("durationSec"));
                if (!Double.isNaN(idD)) {
                    durById.put((long) idD, Double.isNaN(dur) ? 0.0 : dur);
                }
            }
        }
        List<double[]> fulls = new ArrayList<>(); // {tStart, tEnd, gcId}
        if (jd.gc != null) {
            for (Map<String, Object> g : jd.gc) {
                String when = g.get("when") == null ? "" : String.valueOf(g.get("when"));
                String name = g.get("name") == null ? "" : String.valueOf(g.get("name"));
                if (!"After GC".equals(when) || !isFullGcName(name)) {
                    continue;
                }
                double t = numOrNaN(g.get("t"));
                double idD = numOrNaN(g.get("gcId"));
                if (Double.isNaN(t)) {
                    continue;
                }
                long gid = Double.isNaN(idD) ? -1L : (long) idD;
                double dur = durById.getOrDefault(gid, 0.0);
                fulls.add(new double[]{t, t + dur, gid});
            }
        }
        for (Object o : oldGenJmx) {
            Map<String, Object> row = Json.asMap(o);
            double t = numOrNaN(row.get("t"));
            double bestEnd = Double.NEGATIVE_INFINITY;
            double bestStart = Double.NaN;
            long bestId = -1L;
            if (!Double.isNaN(t)) {
                for (double[] f : fulls) {
                    if (f[1] <= t + 1e-6 && f[1] > bestEnd) {
                        bestEnd = f[1];
                        bestStart = f[0];
                        bestId = (long) f[2];
                    }
                }
            }
            if (bestId >= 0) {
                row.put("lastFullGcGcId", bestId);
                row.put("lastFullGcStartSec", bestStart);
                row.put("lastFullGcEndSec", bestEnd);
                row.put("lagSec", t - bestEnd);
            } else {
                row.put("lastFullGcGcId", null);
                row.put("lastFullGcStartSec", null);
                row.put("lastFullGcEndSec", null);
                row.put("lagSec", null);
            }
        }
    }

    private static boolean isFullGcName(String name) {
        String n = name == null ? "" : name.toLowerCase();
        return n.contains("full") || n.contains("marksweep") || n.contains("mark sweep")
                || n.contains("mark_sweep");
    }

    private static double numOrNaN(Object v) {
        return v instanceof Number ? ((Number) v).doubleValue() : Double.NaN;
    }

    private static boolean waitReady(String base, long timeoutSec) {
        long deadline = System.currentTimeMillis() + timeoutSec * 1000L;
        while (System.currentTimeMillis() < deadline) {
            try {
                Map<String, Object> h = Json.asMap(Json.parse(Http.get(base + "/health", 5)));
                if (Boolean.TRUE.equals(Json.bool(h, "ready", Boolean.FALSE))) {
                    return true;
                }
            } catch (Exception ignored) {
                // приложение ещё не поднялось
            }
            try {
                Thread.sleep(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return false;
            }
        }
        return false;
    }

    private static boolean isStopped(String base) {
        try {
            Map<String, Object> s = Json.asMap(Json.parse(Http.get(base + "/state", 5)));
            String st = Json.str(s, "state", "SERVING");
            return "STOPPED".equals(st);
        } catch (Exception e) {
            return true;   // приложение недоступно — завершаем сбор
        }
    }

    private static void write(Path p, String content) throws Exception {
        if (p.getParent() != null) {
            Files.createDirectories(p.getParent());
        }
        Files.writeString(p, content, StandardCharsets.UTF_8);
    }

    private static Map<String, String> parseArgs(String[] args) {
        Map<String, String> m = new LinkedHashMap<>();
        for (int i = 0; i < args.length; i++) {
            String a = args[i];
            if (a.startsWith("--")) {
                String key = a.substring(2);
                if (i + 1 < args.length && !args[i + 1].startsWith("--")) {
                    m.put(key, args[++i]);
                } else {
                    m.put(key, "true");
                }
            }
        }
        return m;
    }
}
