package apps.a_bullet_load_matched_extended_20261223;

import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Extra legacy heap-retention leak mechanisms (domain heap) reproducing
 * old228 mechanisms that were absent from the 150-scenario corpus:
 * XmlDomNodes, ObserverLeak+TimerSseLeak, PersistenceContext+ShutdownHookLeak,
 * ReferenceQueueBacklog+UnboundedAsyncQueue, and
 * HighCardinalityTags+UnboundedKeySet+ResultSetLeak+StreamLeak.
 */
public final class ExtLegacyHeapLeakMechanisms {

    private ExtLegacyHeapLeakMechanisms() {
    }

    abstract static class PacedHeapLeak implements Mechanism {
        protected ExtPacing pacing;
        protected long retained;
        protected long chunks;

        protected abstract void accept(byte[] payload);

        protected abstract void clearAll();

        protected abstract long entries();

        @Override
        public void start(Ctx c) {
            long target = (long) (c.param("targetPayloadMiB", 34.0) * ExtNative.MIB);
            int cmin = Math.max(1, c.paramI("chunkMinBytes", 1024));
            int cmax = Math.max(cmin, c.paramI("chunkMaxBytes", 32768));
            pacing = new ExtPacing(c, target, cmin, cmax);
            retained = 0L;
            chunks = 0L;
        }

        protected final void pump(Ctx c) {
            if (pacing == null) {
                return;
            }
            synchronized (this) {
                long elapsed = pacing.activateMs();
                int n;
                while ((n = pacing.nextChunk(elapsed)) > 0) {
                    byte[] payload = new byte[n];
                    ExtSupport.touchEdges(payload);
                    accept(payload);
                    retained += n;
                    chunks++;
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("retainedBytes", retained);
                m.put("chunks", chunks);
                m.put("entries", entries());
                m.put("targetBytes", pacing == null ? 0L : pacing.targetBytes());
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                clearAll();
            }
        }
    }

    /** 5.1 XmlDomNodes: retained child nodes keep their parent document payloads. */
    public static final class XmlDomNodesRetention extends PacedHeapLeak {
        private static final class DomDocument {
            final String name;
            final byte[] payload;

            DomDocument(String name, byte[] payload) {
                this.name = name;
                this.payload = payload;
            }
        }

        private static final class DomNode {
            final String tag;
            final DomDocument parent;

            DomNode(String tag, DomDocument parent) {
                this.tag = tag;
                this.parent = parent;
            }
        }

        private final List<DomNode> nodes = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            DomDocument doc = new DomDocument("doc-" + chunks, payload);
            nodes.add(new DomNode("sku", doc));
        }

        @Override
        protected void clearAll() {
            nodes.clear();
        }

        @Override
        protected long entries() {
            return nodes.size();
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 5.2 ObserverLeak + TimerSseLeak: listeners and uncancelled periodic tasks. */
    public static final class ObserverListenerTimerRetention extends PacedHeapLeak {
        private final List<Runnable> listeners = new ArrayList<>();
        private final List<ScheduledFuture<?>> zombies = new ArrayList<>();
        private ScheduledThreadPoolExecutor scheduler;
        private long timerPeriodMs = 5000L;

        @Override
        public void start(Ctx c) {
            super.start(c);
            timerPeriodMs = Math.max(100, c.paramI("timerPeriodMs", 5000));
            listeners.clear();
            zombies.clear();
            scheduler = new ScheduledThreadPoolExecutor(2,
                    ExtSupport.daemonFactory("absth-ext-legacy-timer"));
            scheduler.setRemoveOnCancelPolicy(true);
        }

        @Override
        protected void accept(byte[] payload) {
            final byte[] p = payload;
            listeners.add(() -> Mechanism.hold(p));
            if (scheduler != null) {
                ScheduledFuture<?> f = scheduler.scheduleAtFixedRate(
                        () -> Mechanism.hold(p), 1000L, timerPeriodMs, TimeUnit.MILLISECONDS);
                zombies.add(f);
            }
        }

        @Override
        protected void clearAll() {
            for (ScheduledFuture<?> f : zombies) {
                f.cancel(false);
            }
            zombies.clear();
            listeners.clear();
            if (scheduler != null) {
                scheduler.shutdownNow();
            }
        }

        @Override
        protected long entries() {
            return listeners.size();
        }

        @Override
        public Map<String, Object> stats() {
            Map<String, Object> m = super.stats();
            m.put("zombieTasks", zombies.size());
            m.put("timerPeriodMs", timerPeriodMs);
            return m;
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 5.3 PersistenceContext + ShutdownHookLeak: 1st-level context and hooks retain payloads. */
    public static final class PersistenceContextShutdownHookRetention extends PacedHeapLeak {
        private final List<byte[]> context = new ArrayList<>();
        private final List<byte[]> hookBatch = new ArrayList<>();
        private long batchLimitBytes = ExtNative.MIB;
        private long batchBytes;
        private long hooks;

        @Override
        public void start(Ctx c) {
            super.start(c);
            batchLimitBytes = Math.max(4096L, (long) (c.param("batchMiB", 1.0) * ExtNative.MIB));
            context.clear();
            hookBatch.clear();
            batchBytes = 0L;
            hooks = 0L;
        }

        @Override
        protected void accept(byte[] payload) {
            context.add(payload);
            hookBatch.add(payload);
            batchBytes += payload.length;
            if (batchBytes >= batchLimitBytes) {
                final List<byte[]> keep = new ArrayList<>(hookBatch);
                try {
                    Thread hook = new Thread(() -> Mechanism.hold(keep),
                            "absth-ext-hook-" + ExtSupport.nextId());
                    Runtime.getRuntime().addShutdownHook(hook);
                    hooks++;
                } catch (IllegalStateException ignored) {
                    // JVM is already shutting down; the context still retains payloads.
                }
                hookBatch.clear();
                batchBytes = 0L;
            }
        }

        @Override
        protected void clearAll() {
            context.clear();
            hookBatch.clear();
        }

        @Override
        protected long entries() {
            return context.size();
        }

        @Override
        public Map<String, Object> stats() {
            Map<String, Object> m = super.stats();
            m.put("shutdownHooks", hooks);
            return m;
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 5.4 ReferenceQueueBacklog + UnboundedAsyncQueue: undrained ref queue and growing queue. */
    public static final class ReferenceQueueBacklogAndAsyncQueueRetention extends PacedHeapLeak {
        private final ReferenceQueue<Object> refQueue = new ReferenceQueue<>();
        private final List<WeakReference<Object>> refs = new ArrayList<>();
        private final LinkedBlockingQueue<byte[]> asyncQueue = new LinkedBlockingQueue<>();
        private int refsPerChunk = 2;

        @Override
        public void start(Ctx c) {
            super.start(c);
            refsPerChunk = Math.max(1, c.paramI("refsPerChunk", 2));
            asyncQueue.clear();
            refs.clear();
            while (refQueue.poll() != null) {
                // drain leftovers from previous runs
            }
        }

        @Override
        protected void accept(byte[] payload) {
            asyncQueue.add(payload);
            for (int i = 0; i < refsPerChunk; i++) {
                refs.add(new WeakReference<>(new Object(), refQueue));
            }
        }

        @Override
        protected void clearAll() {
            asyncQueue.clear();
            refs.clear();
            while (refQueue.poll() != null) {
                // drain after stop
            }
        }

        @Override
        protected long entries() {
            return asyncQueue.size();
        }

        @Override
        public Map<String, Object> stats() {
            Map<String, Object> m = super.stats();
            m.put("queueDepth", asyncQueue.size());
            m.put("trackedRefs", refs.size());
            m.put("refsPerChunk", refsPerChunk);
            return m;
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 5.5 HighCardinalityTags/UnboundedKeySet/ResultSetLeak/StreamLeak combined. */
    public static final class HighCardinalityMetricsAndOpenStreamRetention extends PacedHeapLeak {
        private static final class FakeStream {
            final byte[] buffer;

            FakeStream(byte[] buffer) {
                this.buffer = buffer;
            }
        }

        private final ConcurrentHashMap<String, byte[]> metrics = new ConcurrentHashMap<>();
        private final java.util.Set<String> keys = ConcurrentHashMap.newKeySet();
        private final List<FakeStream> openStreams = new ArrayList<>();
        private final List<byte[][]> resultSets = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            String tag = "api.requests|request_id=" + UUID.randomUUID();
            metrics.put(tag, payload);
            keys.add("series-" + UUID.randomUUID());
            openStreams.add(new FakeStream(payload));
            resultSets.add(new byte[][]{payload});
        }

        @Override
        protected void clearAll() {
            metrics.clear();
            keys.clear();
            openStreams.clear();
            resultSets.clear();
        }

        @Override
        protected long entries() {
            return metrics.size();
        }

        @Override
        public Map<String, Object> stats() {
            Map<String, Object> m = super.stats();
            m.put("metricSeries", metrics.size());
            m.put("keySetSize", keys.size());
            m.put("openStreams", openStreams.size());
            m.put("resultSets", resultSets.size());
            return m;
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }
}
