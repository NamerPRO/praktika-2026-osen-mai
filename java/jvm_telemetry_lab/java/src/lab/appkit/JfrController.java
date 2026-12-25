package lab.appkit;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

import jdk.jfr.Recording;

/**
 * Управление записью JFR внутри экспериментального приложения. Все приложения
 * пишут один и тот же набор событий — набор определён требованиями Final2.md
 * (§6–§10) и обрабатывается единым модулем сбора телеметрии.
 */
public final class JfrController {

    private Recording recording;
    private Path file;
    private ScheduledExecutorService dumper;
    /** Снимок удержаний снят: app.jfr после него больше не пишется (см. stop()). */
    private boolean retentionTaken;

    public static final String[] EVENTS = {
            "jdk.GCHeapSummary",
            "jdk.GarbageCollection",
            "jdk.PSHeapSummary",
            "jdk.G1HeapSummary",
            "jdk.MetaspaceSummary",
            "jdk.ClassLoad",
            "jdk.ClassUnload",
            "jdk.OldObjectSample",
            "jdk.ObjectCountAfterGC",
            // ВАЖНО: jdk.ObjectCount НЕ включаем — он вызывает периодический
            // принудительный Full GC «Heap Inspection Initiated GC» и искажает H3/H4.
            // ObjectCountAfterGC не инициирует GC и приходит после естественных сборок.
            "jdk.JVMInformation",
            "jdk.ThreadAllocationStatistics",
            "jdk.GCPhasePause",
            "jdk.DirectBufferStatistics",
            "jdk.NativeMemoryUsageTotal",
            "jdk.NativeMemoryUsage",
    };

    public synchronized void start(Path file, long dumpPeriodMs) throws Exception {
        this.file = file;
        if (file.getParent() != null) {
            Files.createDirectories(file.getParent());
        }
        if (Files.exists(file)) {
            Files.delete(file);
        }
        recording = new Recording();
        recording.setName("leaklab-" + System.getProperty("leaklab.scenario", "app"));
        recording.setMaxAge(Duration.ofHours(6));
        recording.setMaxSize(256L * 1024 * 1024);
        recording.setToDisk(true);
        for (String e : EVENTS) {
            try {
                if ("jdk.ObjectCountAfterGC".equals(e)) {
                    // ObjectCountAfterGC не требует периодического heap inspection;
                    // включаем без периода, чтобы получать срезы после естественных GC.
                    recording.enable(e);
                } else if ("jdk.DirectBufferStatistics".equals(e)) {
                    // Лёгкая телеметрия direct/mapped буферов (для Native N3).
                    recording.enable(e).withPeriod(Duration.ofSeconds(5));
                } else if ("jdk.NativeMemoryUsageTotal".equals(e) || "jdk.NativeMemoryUsage".equals(e)) {
                    // Сводка native-памяти JVM (если доступна в данной сборке JDK/NMT).
                    recording.enable(e).withPeriod(Duration.ofSeconds(30));
                } else {
                    recording.enable(e);
                }
            } catch (Exception ignored) {
                // Событие может отсутствовать на конкретном JDK/сборщике (§22).
            }
        }
        recording.start();
        dumpTo(file);
        if (dumpPeriodMs > 0) {
            dumper = Executors.newSingleThreadScheduledExecutor(r -> {
                Thread t = new Thread(r, "jfr-dumper");
                t.setDaemon(true);
                return t;
            });
            dumper.scheduleAtFixedRate(this::dumpQuietly, dumpPeriodMs, dumpPeriodMs, TimeUnit.MILLISECONDS);
        }
    }

    /** Период подсчёта объектов (сек); переопределяется для диагностики. */
    public static long objectCountPeriodSec() {
        String v = System.getenv("LEAKLAB_OBJECTCOUNT_PERIOD_SEC");
        if (v != null && !v.isBlank()) {
            try {
                long p = Long.parseLong(v.trim());
                if (p > 0) {
                    return p;
                }
            } catch (NumberFormatException ignored) {
                // некорректное значение — используем дефолт
            }
        }
        return 120L;
    }

    public synchronized void dumpQuietly() {
        // После снятия снимка удержаний app.jfr заморожен: JFR.dump
        // path-to-gc-roots эмитит в живой буфер всплеск выборок за концом
        // окна, и любой последующий дамп записал бы его в измеряемый файл
        // (см. retentionDump и KNOWN_LIMITATIONS #31).
        if (retentionTaken || recording == null || file == null) {
            return;
        }
        try {
            dumpTo(file);
        } catch (Exception ignored) {
            // Дамп — не критичен для работы приложения.
        }
    }

    /**
     * Атомарный дамп: пишем во временный файл и переименовываем. Иначе
     * параллельный сборщик, читающий {@code file} в момент периодического дампа,
     * мог увидеть усечённый (в т.ч. нулевой) файл — «Not a valid Flight Recorder
     * file» и потеря JFR-каналов.
     */
    private void dumpTo(Path target) throws Exception {
        Path tmp = target.resolveSibling(target.getFileName().toString() + ".tmp");
        recording.dump(tmp);
        try {
            Files.move(tmp, target, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        } catch (Exception e) {
            Files.move(tmp, target, StandardCopyOption.REPLACE_EXISTING);
        }
    }

    public synchronized void stop() {
        if (dumper != null) {
            dumper.shutdownNow();
            dumper = null;
        }
        if (recording != null) {
            try {
                recording.stop();
            } catch (Exception ignored) {
                // уже остановлена
            }
            // После снимка удержаний app.jfr не перезаписываем: финальный
            // дамп записал бы всплеск path-разрешённых выборок (t за концом
            // окна), и артефакт разошёлся бы с измерением (bundle.json
            // прочитан из дампа, сделанного ДО снимка).
            if (!retentionTaken) {
                try {
                    dumpTo(file);
                } catch (Exception ignored) {
                    // дамп недоступен после закрытия — не критично
                }
            }
            try {
                recording.close();
            } catch (Exception ignored) {
                // закрытие идемпотентно с точки зрения вызывающего
            }
            recording = null;
        }
    }

    public Path file() {
        return file;
    }

    /** Имя активной JFR-записи (нужно внешнему jcmd для адресации дампа). */
    public synchronized String name() {
        return recording == null ? null : recording.getName();
    }

    /**
     * Путь снимка удержаний: рядом с {@code app.jfr} — {@code app.retention.jfr}.
     */
    public Path retentionFile() {
        if (file == null) {
            return null;
        }
        String n = file.getFileName().toString();
        int dot = n.lastIndexOf('.');
        String base = dot > 0 ? n.substring(0, dot) : n;
        return file.resolveSibling(base + ".retention.jfr");
    }

    /**
     * Снять снимок записи с путями к GC-корням ({@code path-to-gc-roots=true})
     * боевым способом — внешним процессом {@code jcmd} по PID этой же JVM.
     *
     * <p>Зачем: штатный {@link Recording#dump} путей не пишет, поле
     * {@code referrer} у выборок остаётся {@code N/A} даже при
     * {@code cutoff=infinity} (проверено {@code tools/ProbeOOSChain}), поэтому
     * f24 «повторяемость путей удержания» (§7 Final2.md) без такого снимка
     * невычислима. Пути к корням JVM считает только при дампе
     * {@code path-to-gc-roots=true} (см. DCmdDump → snapshot clone).</p>
     *
     * <p>Стоимость — разовая: BFS/DFS по куче на VM-потоке в конце окна.
     * Снимок делается, пока объекты живы (до остановки сценария).</p>
     */
    public synchronized Path retentionDump() throws Exception {
        if (recording == null || file == null) {
            throw new IllegalStateException("JFR-запись не запущена");
        }
        // ВАЖНО (замер возмущения ряда, 25.11.2026): JFR.dump
        // path-to-gc-roots=true эмитит в ЖИВОЙ буфер всплеск выборок
        // OldObjectSample с разрешёнными цепочками (t = момент снимка, за
        // концом окна измерения). Любой дамп ПОСЛЕ снимка — периодический
        // (каждые 10 с), явный /jfr/dump или финальный при /shutdown —
        // записал бы этот всплеск в app.jfr, и G2 затянула бы его в
        // последнее окно (клэмп wi=min(W-1,..)): +4.6% пост-оконных выборок,
        // на 100% классов утечки. Поэтому:
        //   (1) флаг ставится ДО снятия и замораживает запись app.jfr
        //       (dumpQuietly/stop проверяют его; закрывает и гонку с
        //       уже заблокированным на мониторе периодическим дампов);
        //   (2) Collector дампит app.jfr ДО запроса снимка — измеренное
        //       окно фиксируется до появления всплеска в буфере.
        retentionTaken = true;
        if (dumper != null) {
            dumper.shutdownNow();
            dumper = null;
        }
        Path target = retentionFile();
        if (target.getParent() != null) {
            Files.createDirectories(target.getParent());
        }
        if (Files.exists(target)) {
            Files.delete(target);
        }
        String pid = String.valueOf(ProcessHandle.current().pid());
        ProcessBuilder pb = new ProcessBuilder(jcmdExecutable(), pid, "JFR.dump",
                "name=" + recording.getName(),
                "path-to-gc-roots=true",
                "filename=" + target.toAbsolutePath());
        pb.redirectErrorStream(true);
        Process pr = pb.start();
        String out = new String(pr.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        boolean done = pr.waitFor(180, TimeUnit.SECONDS);
        if (!done) {
            pr.destroyForcibly();
            throw new Exception("jcmd JFR.dump не завершился за 180 с");
        }
        if (pr.exitValue() != 0 || !Files.exists(target)) {
            throw new Exception("jcmd JFR.dump код " + pr.exitValue() + ": " + out.trim());
        }
        return target;
    }

    private static String jcmdExecutable() {
        boolean win = System.getProperty("os.name", "").toLowerCase().contains("win");
        Path p = Path.of(System.getProperty("java.home"), "bin", win ? "jcmd.exe" : "jcmd");
        return Files.exists(p) ? p.toString() : (win ? "jcmd.exe" : "jcmd");
    }
}
