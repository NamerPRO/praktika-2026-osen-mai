package lab.appkit;

import java.lang.management.BufferPoolMXBean;
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

import lab.common.Json;

/**
 * Единый сэмплер телеметрии: JVM (Management API) + контейнер (cgroup v1/v2).
 * Не зависит от сценария: все приложения наблюдаются одинаковым способом.
 *
 * <p>Хранит историю в ограниченном кольцевом буфере с монотонными номерами
 * {@code seq}; сборщик читает новые сэмплы батчами ({@code /telemetry/samples}).
 * Сырые измерения не подменяются нулями: недоступные величины помечаются NaN и
 * дублируются флагом доступности в снапшоте.</p>
 */
public final class TelemetrySampler {

    public static final class Sample {
        public long seq;
        public double t;                     // epoch seconds (double)
        public double heapUsedMiB;
        public double heapCommittedMiB;
        public boolean heapHasMax;
        public double heapMaxMiB;
        public double nonHeapUsedMiB;
        public double metaUsedMiB;
        public double metaCommittedMiB;
        public double metaReservedMiB;
        public boolean metaHasMax;
        public double metaMaxMiB;
        public double metaClassUsedMiB = Double.NaN;
        public double metaClassCommittedMiB = Double.NaN;
        public double oldGenUsedMiB = Double.NaN;
        public double oldGenCommittedMiB = Double.NaN;
        public double oldGenMaxMiB = Double.NaN;
        public String oldGenPool = "";
        public long loadedClassCount = -1;
        public long totalLoadedClassCount = -1;
        public long unloadedClassCount = -1;
        public long threadCount;
        // --- extended thread metrics (new, backward compatible) ---
        public long daemonThreadCount = -1;
        public long peakThreadCount = -1;
        public long startedThreadCount = -1;
        public long newCount = -1;
        public long runnableCount = -1;
        public long blockedCount = -1;
        public long waitingCount = -1;
        public long timedWaitingCount = -1;
        public long terminatedCount = -1;
        public long deadlockedCount = -1;
        public long monitorDeadlockedCount = -1;
        public long ownableDeadlockedCount = -1;
        public long blockedCountTotal = -1;
        public long blockedTimeMsTotal = -1;
        public long waitedCountTotal = -1;
        public long waitedTimeMsTotal = -1;
        public double cpuTimeTotalMs = Double.NaN;
        public long allocatedBytesTotal = -1;
        public long allocatedBytesMax = -1;
        public Map<String, Object> threadSupport;
        public long gcYoungCount = -1;
        public long gcYoungMs = -1;
        public long gcFullCount = -1;
        public long gcFullMs = -1;
        public long gcCount = -1;
        public long gcTimeMs = -1;
        public double directCount = -1;
        public double directMemoryMiB = Double.NaN;
        public double directCapacityMiB = Double.NaN;
        public double mappedCount = -1;
        public double mappedMemoryMiB = Double.NaN;
        public double mappedCapacityMiB = Double.NaN;
        public double memCurMiB = Double.NaN;
        public boolean memHasLimit;
        public double memLimitMiB = Double.NaN;
        public double anonMiB = Double.NaN;
        public double fileMiB = Double.NaN;
        public double rssMiB = Double.NaN;
        public double allocRateMiBps = Double.NaN;
        public double rps = Double.NaN;
        public double conc = Double.NaN;
        public double queue = Double.NaN;

        public Map<String, Object> toJson() {
            Map<String, Object> m = Json.obj();
            m.put("seq", seq);
            m.put("t", t);
            m.put("heapUsedMiB", nan(heapUsedMiB));
            m.put("heapCommittedMiB", nan(heapCommittedMiB));
            m.put("heapMaxMiB", heapHasMax ? heapMaxMiB : null);
            m.put("nonHeapUsedMiB", nan(nonHeapUsedMiB));
            m.put("metaUsedMiB", nan(metaUsedMiB));
            m.put("metaCommittedMiB", nan(metaCommittedMiB));
            m.put("metaReservedMiB", nan(metaReservedMiB));
            m.put("metaMaxMiB", metaHasMax ? metaMaxMiB : null);
            m.put("metaClassUsedMiB", nan(metaClassUsedMiB));
            m.put("metaClassCommittedMiB", nan(metaClassCommittedMiB));
            m.put("oldGenUsedMiB", nan(oldGenUsedMiB));
            m.put("oldGenCommittedMiB", nan(oldGenCommittedMiB));
            m.put("oldGenMaxMiB", nan(oldGenMaxMiB));
            m.put("oldGenPool", oldGenPool);
            m.put("loadedClassCount", loadedClassCount);
            m.put("totalLoadedClassCount", totalLoadedClassCount);
            m.put("unloadedClassCount", unloadedClassCount);
            m.put("threadCount", threadCount);
            m.put("daemonThreadCount", opt(daemonThreadCount));
            m.put("peakThreadCount", opt(peakThreadCount));
            m.put("startedThreadCount", opt(startedThreadCount));
            m.put("newCount", opt(newCount));
            m.put("runnableCount", opt(runnableCount));
            m.put("blockedCount", opt(blockedCount));
            m.put("waitingCount", opt(waitingCount));
            m.put("timedWaitingCount", opt(timedWaitingCount));
            m.put("terminatedCount", opt(terminatedCount));
            m.put("deadlockedCount", opt(deadlockedCount));
            m.put("monitorDeadlockedCount", opt(monitorDeadlockedCount));
            m.put("ownableDeadlockedCount", opt(ownableDeadlockedCount));
            m.put("blockedCountTotal", opt(blockedCountTotal));
            m.put("blockedTimeMsTotal", opt(blockedTimeMsTotal));
            m.put("waitedCountTotal", opt(waitedCountTotal));
            m.put("waitedTimeMsTotal", opt(waitedTimeMsTotal));
            m.put("cpuTimeTotalMs", nan(cpuTimeTotalMs));
            m.put("allocatedBytesTotal", opt(allocatedBytesTotal));
            m.put("allocatedBytesMax", opt(allocatedBytesMax));
            m.put("threadSupport", threadSupport == null ? null : new LinkedHashMap<>(threadSupport));
            m.put("gcYoungCount", gcYoungCount);
            m.put("gcYoungMs", gcYoungMs);
            m.put("gcFullCount", gcFullCount);
            m.put("gcFullMs", gcFullMs);
            m.put("gcCount", gcCount);
            m.put("gcTimeMs", gcTimeMs);
            m.put("directCount", directCount);
            m.put("directMemoryMiB", nan(directMemoryMiB));
            m.put("directCapacityMiB", nan(directCapacityMiB));
            m.put("mappedCount", mappedCount);
            m.put("mappedMemoryMiB", nan(mappedMemoryMiB));
            m.put("mappedCapacityMiB", nan(mappedCapacityMiB));
            m.put("memCurMiB", nan(memCurMiB));
            m.put("memLimitMiB", memHasLimit ? memLimitMiB : null);
            m.put("anonMiB", nan(anonMiB));
            m.put("fileMiB", nan(fileMiB));
            m.put("rssMiB", nan(rssMiB));
            m.put("allocRateMiBps", nan(allocRateMiBps));
            m.put("rps", nan(rps));
            m.put("conc", nan(conc));
            m.put("queue", nan(queue));
            return m;
        }

        private static Object nan(double v) {
            return Double.isNaN(v) ? null : v;
        }

        private static Object opt(long v) {
            return v < 0 ? null : v;
        }
    }

    private final MemoryMXBean mem = ManagementFactory.getMemoryMXBean();
    private final ThreadMXBean threads = ManagementFactory.getThreadMXBean();
    private final com.sun.management.ThreadMXBean sunThreads =
            threads instanceof com.sun.management.ThreadMXBean ? (com.sun.management.ThreadMXBean) threads : null;
    private final List<MemoryPoolMXBean> pools = ManagementFactory.getMemoryPoolMXBeans();
    private final List<GarbageCollectorMXBean> gcs = ManagementFactory.getGarbageCollectorMXBeans();
    private final ClassLoadingMXBean classLoading = ManagementFactory.getClassLoadingMXBean();

    private final CopyOnWriteArrayList<Sample> ring = new CopyOnWriteArrayList<>();
    private final int ringMax;
    private long seq = 0;
    private long lastAllocBytes = -1;
    private long lastAllocNs = -1;
    private volatile double loadRps = Double.NaN;
    private volatile double loadConc = Double.NaN;
    private volatile double loadQueue = Double.NaN;
    private final Path cgroupRoot;
    private final int cgroupVersion;
    // Портативный proxy контейнера для не-Linux стендов (Windows): модель
    // heap + nonheap + direct + mapped + threads*stack. Включается
    // LEAKLAB_CONTAINER_LIMIT_MIB; без неё поведение прежнее.
    private final boolean proxyContainer;
    private final double proxyLimitMiB;
    private final double proxyStackMiB;
    private final boolean threadMxAvailable;
    private final boolean threadContentionAvailable;
    private final boolean threadCpuTimeAvailable;
    private final boolean threadAllocatedBytesAvailable;
    private volatile boolean deadlockDetectionAvailable;

    public TelemetrySampler(int ringMax) {
        this.ringMax = ringMax;
        Path v2 = Path.of("/sys/fs/cgroup/memory.current");
        Path v1 = Path.of("/sys/fs/cgroup/memory/memory.usage_in_bytes");
        if (Files.exists(v2)) {
            cgroupRoot = Path.of("/sys/fs/cgroup");
            cgroupVersion = 2;
        } else if (Files.exists(v1)) {
            cgroupRoot = Path.of("/sys/fs/cgroup/memory");
            cgroupVersion = 1;
        } else {
            cgroupRoot = null;
            cgroupVersion = 0;
        }
        String lim = System.getenv("LEAKLAB_CONTAINER_LIMIT_MIB");
        this.proxyContainer = cgroupRoot == null && lim != null && !lim.isBlank();
        this.proxyLimitMiB = envD("LEAKLAB_CONTAINER_LIMIT_MIB", 1024.0);
        this.proxyStackMiB = envD("LEAKLAB_THREAD_STACK_MIB", 1.0);

        boolean tm = threads != null;
        boolean contention = false;
        boolean cpu = false;
        boolean allocated = false;
        boolean deadlock = false;
        if (tm) {
            try {
                if (threads.isThreadContentionMonitoringSupported()) {
                    if (!threads.isThreadContentionMonitoringEnabled()) {
                        threads.setThreadContentionMonitoringEnabled(true);
                    }
                    contention = threads.isThreadContentionMonitoringEnabled();
                }
            } catch (Throwable ignored) {
                // contention monitoring is optional
            }
            try {
                if (threads.isThreadCpuTimeSupported()) {
                    if (!threads.isThreadCpuTimeEnabled()) {
                        threads.setThreadCpuTimeEnabled(true);
                    }
                    cpu = threads.isThreadCpuTimeEnabled();
                }
            } catch (Throwable ignored) {
                // CPU time measurement is optional
            }
            try {
                if (sunThreads != null) {
                    allocated = sunThreads.isThreadAllocatedMemorySupported();
                }
            } catch (Throwable ignored) {
                // per-thread allocation counters are optional
            }
            try {
                threads.findDeadlockedThreads();
                deadlock = true;
            } catch (UnsupportedOperationException e) {
                try {
                    threads.findMonitorDeadlockedThreads();
                    deadlock = true;
                } catch (Throwable t2) {
                    deadlock = false;
                }
            } catch (Throwable t) {
                deadlock = false;
            }
        }
        this.threadMxAvailable = tm;
        this.threadContentionAvailable = contention;
        this.threadCpuTimeAvailable = cpu;
        this.threadAllocatedBytesAvailable = allocated;
        this.deadlockDetectionAvailable = deadlock;
    }

    /** Availability map for extended thread metrics (top-level bundle.threadSupport). */
    public Map<String, Object> threadSupport() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("threadMxBean", threadMxAvailable);
        m.put("threadContention", threadContentionAvailable);
        m.put("threadCpuTime", threadCpuTimeAvailable);
        m.put("threadAllocatedBytes", threadAllocatedBytesAvailable);
        m.put("deadlockDetection", deadlockDetectionAvailable);
        return m;
    }

    public boolean containerAvailable() {
        return cgroupRoot != null || proxyContainer;
    }

    public void setLoad(double rps, double conc, double queue) {
        this.loadRps = rps;
        this.loadConc = conc;
        this.loadQueue = queue;
    }

    public synchronized Sample sample(double epochSec) {
        Sample s = new Sample();
        s.seq = ++seq;
        s.t = epochSec;
        MemoryUsage heap = mem.getHeapMemoryUsage();
        s.heapUsedMiB = toMiB(heap.getUsed());
        s.heapCommittedMiB = toMiB(heap.getCommitted());
        if (heap.getMax() > 0) {
            s.heapHasMax = true;
            s.heapMaxMiB = toMiB(heap.getMax());
        }
        s.nonHeapUsedMiB = toMiB(mem.getNonHeapMemoryUsage().getUsed());
        double oldUsed = 0.0;
        double oldCommitted = 0.0;
        double oldMax = 0.0;
        boolean hasOldGen = false;
        boolean hasOldMax = false;
        StringBuilder oldPools = new StringBuilder();
        for (MemoryPoolMXBean p : pools) {
            String n = p.getName();
            MemoryUsage u = p.getUsage();
            String lower = n.toLowerCase();
            if (n.contains("Metaspace")) {
                s.metaUsedMiB = toMiB(u.getUsed());
                s.metaCommittedMiB = toMiB(u.getCommitted());
                s.metaReservedMiB = toMiB(u.getCommitted());
                if (u.getMax() > 0) {
                    s.metaHasMax = true;
                    s.metaMaxMiB = toMiB(u.getMax());
                }
            } else if (lower.contains("class space") || lower.contains("class metaspace")) {
                s.metaClassUsedMiB = toMiB(u.getUsed());
                s.metaClassCommittedMiB = toMiB(u.getCommitted());
            }
            if (lower.contains("old gen") || lower.contains("tenured") || lower.contains("old space")) {
                hasOldGen = true;
                oldUsed += toMiB(u.getUsed());
                oldCommitted += toMiB(u.getCommitted());
                if (u.getMax() > 0) {
                    hasOldMax = true;
                    oldMax += toMiB(u.getMax());
                }
                if (oldPools.length() > 0) {
                    oldPools.append(';');
                }
                oldPools.append(n);
            }
        }
        if (hasOldGen) {
            s.oldGenUsedMiB = oldUsed;
            s.oldGenCommittedMiB = oldCommitted;
            s.oldGenPool = oldPools.toString();
            if (hasOldMax) {
                s.oldGenMaxMiB = oldMax;
            }
        }
        try {
            s.loadedClassCount = classLoading.getLoadedClassCount();
            s.totalLoadedClassCount = classLoading.getTotalLoadedClassCount();
            s.unloadedClassCount = classLoading.getUnloadedClassCount();
        } catch (Throwable ignored) {
            // ClassLoadingMXBean недоступен — оставляем -1
        }
        readThreads(s);
        s.threadSupport = threadSupport();
        long yc = 0;
        long ym = 0;
        long fc = 0;
        long fm = 0;
        boolean hasYoung = false;
        boolean hasFull = false;
        for (GarbageCollectorMXBean g : gcs) {
            String n = g.getName().toLowerCase();
            long c = Math.max(0, g.getCollectionCount());
            long tm = Math.max(0, g.getCollectionTime());
            if (n.contains("young") || n.contains("scavenge") || n.contains("copy") || n.contains("parnew") || n.contains("g1 new")) {
                yc += c;
                ym += tm;
                hasYoung = true;
            } else if (n.contains("old") || n.contains("marksweep") || n.contains("compact") || n.contains("g1 old") || n.contains("full")) {
                fc += c;
                fm += tm;
                hasFull = true;
            }
        }
        s.gcYoungCount = hasYoung ? yc : -1;
        s.gcYoungMs = hasYoung ? ym : -1;
        s.gcFullCount = hasFull ? fc : -1;
        s.gcFullMs = hasFull ? fm : -1;
        for (GarbageCollectorMXBean g : gcs) {
            long c = Math.max(0, g.getCollectionCount());
            long tm = Math.max(0, g.getCollectionTime());
            s.gcCount = (s.gcCount < 0 ? 0 : s.gcCount) + c;
            s.gcTimeMs = (s.gcTimeMs < 0 ? 0 : s.gcTimeMs) + tm;
        }
        readBufferPools(s);
        readAllocRate(s);
        readCgroup(s);
        s.rps = loadRps;
        s.conc = loadConc;
        s.queue = loadQueue;
        ring.add(s);
        while (ring.size() > ringMax) {
            ring.remove(0);
        }
        return s;
    }

    /**
     * Extended thread metrics: live/daemon/peak/started counts, per-state
     * counts from ThreadInfo.getThreadState(), deadlock counts via
     * ThreadMXBean.findDeadlockedThreads() with findMonitorDeadlockedThreads()
     * fallback, totals of blocked/waited counts and times, CPU time and
     * allocated bytes. getThreadInfo(ids, 0) is called without stack traces.
     * Unavailable values stay -1 / NaN and are serialized as null.
     */
    private void readThreads(Sample s) {
        if (threads == null) {
            return;
        }
        try {
            s.threadCount = threads.getThreadCount();
            s.daemonThreadCount = threads.getDaemonThreadCount();
            s.peakThreadCount = threads.getPeakThreadCount();
            s.startedThreadCount = threads.getTotalStartedThreadCount();
        } catch (Throwable ignored) {
            // leave optional counters unavailable (-1)
        }
        long[] ids;
        try {
            ids = threads.getAllThreadIds();
        } catch (Throwable t) {
            ids = null;
        }
        if (ids == null) {
            return;
        }
        ThreadInfo[] infos = null;
        boolean infoOk = false;
        try {
            infos = threads.getThreadInfo(ids, 0);
            infoOk = true;
        } catch (Throwable ignored) {
            infoOk = false;
        }
        if (infoOk && infos != null) {
            long newC = 0;
            long runC = 0;
            long blkC = 0;
            long waitC = 0;
            long timedC = 0;
            long termC = 0;
            long blkTotal = 0;
            long blkTime = 0;
            long waitTotal = 0;
            long waitTime = 0;
            boolean haveInfo = false;
            boolean blkValid = false;
            boolean blkTimeValid = false;
            boolean waitValid = false;
            boolean waitTimeValid = false;
            for (ThreadInfo ti : infos) {
                if (ti == null) {
                    continue;
                }
                haveInfo = true;
                Thread.State st = ti.getThreadState();
                if (st != null) {
                    switch (st) {
                        case NEW: newC++; break;
                        case RUNNABLE: runC++; break;
                        case BLOCKED: blkC++; break;
                        case WAITING: waitC++; break;
                        case TIMED_WAITING: timedC++; break;
                        case TERMINATED: termC++; break;
                        default: break;
                    }
                }
                long v = ti.getBlockedCount();
                if (v >= 0) {
                    blkTotal += v;
                    blkValid = true;
                }
                v = ti.getBlockedTime();
                if (v >= 0) {
                    blkTime += v;
                    blkTimeValid = true;
                }
                v = ti.getWaitedCount();
                if (v >= 0) {
                    waitTotal += v;
                    waitValid = true;
                }
                v = ti.getWaitedTime();
                if (v >= 0) {
                    waitTime += v;
                    waitTimeValid = true;
                }
            }
            if (haveInfo || ids.length == 0) {
                s.newCount = newC;
                s.runnableCount = runC;
                s.blockedCount = blkC;
                s.waitingCount = waitC;
                s.timedWaitingCount = timedC;
                s.terminatedCount = termC;
                if (blkValid || ids.length == 0) {
                    s.blockedCountTotal = blkTotal;
                }
                if (blkTimeValid || ids.length == 0) {
                    s.blockedTimeMsTotal = blkTime;
                }
                if (waitValid || ids.length == 0) {
                    s.waitedCountTotal = waitTotal;
                }
                if (waitTimeValid || ids.length == 0) {
                    s.waitedTimeMsTotal = waitTime;
                }
            }
        }
        if (threadCpuTimeAvailable) {
            long totalNs = 0L;
            boolean valid = false;
            for (long id : ids) {
                try {
                    long ns = threads.getThreadCpuTime(id);
                    if (ns >= 0L) {
                        totalNs += ns;
                        valid = true;
                    }
                } catch (Throwable ignored) {
                    // skip a thread that terminated between calls
                }
            }
            if (valid) {
                s.cpuTimeTotalMs = totalNs / 1_000_000.0;
            }
        }
        if (threadAllocatedBytesAvailable && sunThreads != null) {
            try {
                long[] bytes = sunThreads.getThreadAllocatedBytes(ids);
                if (bytes != null) {
                    long total = 0L;
                    long max = -1L;
                    boolean valid = false;
                    for (long b : bytes) {
                        if (b >= 0L) {
                            total += b;
                            if (b > max) {
                                max = b;
                            }
                            valid = true;
                        }
                    }
                    if (valid) {
                        s.allocatedBytesTotal = total;
                        s.allocatedBytesMax = max;
                    }
                }
            } catch (Throwable ignored) {
                // leave unavailable
            }
        }
        if (deadlockDetectionAvailable) {
            long[] dl = null;
            boolean dlOk = false;
            try {
                dl = threads.findDeadlockedThreads();
                dlOk = true;
            } catch (UnsupportedOperationException e) {
                dlOk = false;
            } catch (Throwable t) {
                try {
                    dl = threads.findMonitorDeadlockedThreads();
                    dlOk = true;
                } catch (Throwable t2) {
                    dlOk = false;
                }
            }
            if (dlOk) {
                int dc = dl == null ? 0 : dl.length;
                s.deadlockedCount = dc;
                long[] mon = null;
                boolean monOk = false;
                try {
                    mon = threads.findMonitorDeadlockedThreads();
                    monOk = true;
                } catch (Throwable ignored) {
                    monOk = false;
                }
                if (monOk) {
                    int mc = mon == null ? 0 : mon.length;
                    s.monitorDeadlockedCount = mc;
                    s.ownableDeadlockedCount = Math.max(0, dc - mc);
                }
            }
        }
    }

    private void readBufferPools(Sample s) {
        for (BufferPoolMXBean bp : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            try {
                if ("direct".equalsIgnoreCase(bp.getName())) {
                    s.directCount = bp.getCount();
                    s.directMemoryMiB = toMiB(bp.getMemoryUsed());
                    s.directCapacityMiB = toMiB(bp.getTotalCapacity());
                } else if ("mapped".equalsIgnoreCase(bp.getName())) {
                    s.mappedCount = bp.getCount();
                    s.mappedMemoryMiB = toMiB(bp.getMemoryUsed());
                    s.mappedCapacityMiB = toMiB(bp.getTotalCapacity());
                }
            } catch (Throwable ignored) {
                // отдельный buffer pool может быть недоступен
            }
        }
    }

    private void readAllocRate(Sample s) {
        if (sunThreads == null) {
            return;
        }
        long[] ids = threads.getAllThreadIds();
        if (ids.length == 0) {
            return;
        }
        long total = 0;
        try {
            long[] bytes = sunThreads.getThreadAllocatedBytes(ids);
            for (long v : bytes) {
                if (v > 0) {
                    total += v;
                }
            }
        } catch (Exception e) {
            return;
        }
        long ns = System.nanoTime();
        if (lastAllocBytes >= 0 && ns > lastAllocNs) {
            double dSec = (ns - lastAllocNs) / 1e9;
            double dBytes = total - lastAllocBytes;
            if (dSec > 0 && dBytes >= 0) {
                s.allocRateMiBps = (dBytes / (1024.0 * 1024.0)) / dSec;
            }
        }
        lastAllocBytes = total;
        lastAllocNs = ns;
    }

    private void readCgroup(Sample s) {
        if (cgroupRoot == null) {
            if (proxyContainer) {
                double direct = Double.isNaN(s.directMemoryMiB) ? 0.0 : s.directMemoryMiB;
                double mapped = Double.isNaN(s.mappedMemoryMiB) ? 0.0 : s.mappedMemoryMiB;
                double cur = s.heapUsedMiB + s.nonHeapUsedMiB + direct + mapped
                        + s.threadCount * proxyStackMiB;
                s.memCurMiB = cur;
                s.anonMiB = cur;
                s.fileMiB = 0.0;
                s.rssMiB = cur;
                s.memHasLimit = true;
                s.memLimitMiB = proxyLimitMiB;
            }
            return;
        }
        try {
            Path cur = cgroupVersion == 2 ? cgroupRoot.resolve("memory.current")
                    : cgroupRoot.resolve("memory.usage_in_bytes");
            Path max = cgroupVersion == 2 ? cgroupRoot.resolve("memory.max")
                    : cgroupRoot.resolve("memory.limit_in_bytes");
            Path stat = cgroupVersion == 2 ? cgroupRoot.resolve("memory.stat")
                    : cgroupRoot.resolve("memory.stat");
            s.memCurMiB = toMiB(readLongFile(cur));
            long lim = readLongFile(max);
            if (cgroupVersion == 2) {
                if (lim > 0 && lim < (1L << 60)) {
                    s.memHasLimit = true;
                    s.memLimitMiB = toMiB(lim);
                }
            } else if (lim > 0 && lim < (1L << 60)) {
                s.memHasLimit = true;
                s.memLimitMiB = toMiB(lim);
            }
            if (Files.exists(stat)) {
                Map<String, Long> kv = parseKeyVals(Files.readAllLines(stat, StandardCharsets.UTF_8));
                if (kv.containsKey("anon")) {
                    s.anonMiB = toMiB(kv.get("anon"));
                }
                if (kv.containsKey("file")) {
                    s.fileMiB = toMiB(kv.get("file"));
                }
                if (kv.containsKey("total_rss")) {
                    s.rssMiB = toMiB(kv.get("total_rss"));
                } else if (kv.containsKey("rss")) {
                    s.rssMiB = toMiB(kv.get("rss"));
                }
            }
        } catch (Exception e) {
            // Недоступность контейнерной телеметрии — не ошибка приложения.
        }
    }

    private static double envD(String name, double dflt) {
        String v = System.getenv(name);
        if (v == null || v.isBlank()) {
            return dflt;
        }
        try {
            return Double.parseDouble(v.trim());
        } catch (NumberFormatException e) {
            return dflt;
        }
    }

    private static long readLongFile(Path p) {
        try {
            String v = Files.readString(p, StandardCharsets.UTF_8).trim();
            if ("max".equals(v)) {
                return -1;
            }
            return Long.parseLong(v);
        } catch (Exception e) {
            return -1;
        }
    }

    private static Map<String, Long> parseKeyVals(List<String> lines) {
        Map<String, Long> m = new LinkedHashMap<>();
        for (String l : lines) {
            String[] parts = l.trim().split("\\s+");
            if (parts.length == 2) {
                try {
                    m.put(parts[0], Long.parseLong(parts[1]));
                } catch (NumberFormatException ignored) {
                    // пропускаем нечисловые строки
                }
            }
        }
        return m;
    }

    private static double toMiB(long bytes) {
        return bytes < 0 ? Double.NaN : bytes / (1024.0 * 1024.0);
    }

    /** Новые сэмплы после номера {@code sinceSeq}. */
    public List<Sample> since(long sinceSeq) {
        List<Sample> out = new ArrayList<>();
        for (Sample s : ring) {
            if (s.seq > sinceSeq) {
                out.add(s);
            }
        }
        return out;
    }

    public Sample latest() {
        return ring.isEmpty() ? null : ring.get(ring.size() - 1);
    }

    public long latestSeq() {
        return seq;
    }

    /** Текст в формате Prometheus (для внешних коллекторов). */
    public String prometheus() {
        Sample s = latest();
        StringBuilder sb = new StringBuilder();
        if (s == null) {
            return "# no samples yet\n";
        }
        metric(sb, "leaklab_heap_used_bytes", s.heapUsedMiB * 1024 * 1024);
        metric(sb, "leaklab_heap_committed_bytes", s.heapCommittedMiB * 1024 * 1024);
        metric(sb, "leaklab_heap_max_bytes", s.heapHasMax ? s.heapMaxMiB * 1024 * 1024 : Double.NaN);
        metric(sb, "leaklab_metaspace_used_bytes", s.metaUsedMiB * 1024 * 1024);
        metric(sb, "leaklab_metaspace_committed_bytes", s.metaCommittedMiB * 1024 * 1024);
        metric(sb, "leaklab_threads", s.threadCount);
        metric(sb, "leaklab_container_memory_current_bytes", s.memCurMiB * 1024 * 1024);
        metric(sb, "leaklab_container_memory_limit_bytes", s.memHasLimit ? s.memLimitMiB * 1024 * 1024 : Double.NaN);
        metric(sb, "leaklab_container_memory_anon_bytes", s.anonMiB * 1024 * 1024);
        metric(sb, "leaklab_direct_buffer_bytes", s.directMemoryMiB * 1024 * 1024);
        metric(sb, "leaklab_alloc_rate_bytes_per_sec", s.allocRateMiBps * 1024 * 1024);
        metric(sb, "leaklab_load_rps", s.rps);
        metric(sb, "leaklab_load_concurrency", s.conc);
        metric(sb, "leaklab_load_queue", s.queue);
        return sb.toString();
    }

    private static void metric(StringBuilder sb, String name, double v) {
        if (Double.isNaN(v)) {
            return;
        }
        sb.append(name).append(' ').append(v).append('\n');
    }
}
