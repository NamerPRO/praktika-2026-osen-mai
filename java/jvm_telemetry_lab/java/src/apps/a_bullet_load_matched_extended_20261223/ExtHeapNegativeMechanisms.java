package apps.a_bullet_load_matched_extended_20261223;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Negative heap scenarios (label=0) with scenario_type non_leak_transient or
 * non_leak_bounded:
 *  - transient: LongStackFrame, bounded XmlBillionLaughs, bounded NumberParse
 *    (short-lived spikes that are released; no sustained retention);
 *  - bounded: ThreadLocalReused on pool threads and ThreadLocal on
 *    fixed/ephemeral virtual threads (bounded per-thread state, reuse/remove).
 */
public final class ExtHeapNegativeMechanisms {

    private ExtHeapNegativeMechanisms() {
    }

    /** 10.1 LongStackFrame: large local DTO lives only for the throttled request. */
    public static final class LongStackFrameTransient implements Mechanism {
        private volatile int dtoKiB = 256;
        private volatile long everyNRequests = 64L;
        private volatile long slowMs = 5L;
        private volatile long reqCounter;
        private volatile long events;
        private volatile long lastLength;

        @Override
        public void start(Ctx c) {
            dtoKiB = Math.max(1, c.paramI("dtoKiB", 256));
            everyNRequests = Math.max(1L, c.paramI("everyNRequests", 64));
            slowMs = Math.max(0L, Math.round(c.param("slowMs", 5.0)));
            reqCounter = 0L;
            events = 0L;
            lastLength = 0L;
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyNRequests != 0L) {
                return;
            }
            byte[] dto = new byte[dtoKiB * 1024];
            ExtSupport.touchEdges(dto);
            if (slowMs > 0L) {
                try {
                    Thread.sleep(slowMs);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
            long h = System.identityHashCode(dto) ^ (dto[0] & 0xffL)
                    ^ ((long) (dto[dto.length - 1] & 0xff) << 8);
            Mechanism.hold(h);
            lastLength = dto.length;
            events++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("transientEvents", events, "requests", reqCounter,
                    "dtoKiB", dtoKiB, "lastDtoBytes", lastLength);
        }
    }

    /** 10.2 XmlBillionLaughs bounded: hard expansion cap, local list released each event. */
    public static final class XmlBillionLaughsBoundedTransient implements Mechanism {
        private volatile int depth = 8;
        private volatile int leavesPerEvent = 128;
        private volatile int leafBytes = 1024;
        private volatile int expansionCap = 128;
        private volatile long everyNRequests = 64L;
        private volatile long reqCounter;
        private volatile long events;
        private volatile int lastLeaves;

        @Override
        public void start(Ctx c) {
            depth = Math.max(1, c.paramI("depth", 8));
            leavesPerEvent = Math.max(1, c.paramI("leavesPerEvent", 128));
            leafBytes = Math.max(16, c.paramI("leafBytes", 1024));
            expansionCap = Math.max(1, c.paramI("expansionCap", 128));
            everyNRequests = Math.max(1L, c.paramI("everyNRequests", 64));
            reqCounter = 0L;
            events = 0L;
            lastLeaves = 0;
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyNRequests != 0L) {
                return;
            }
            int leaves = Math.min(leavesPerEvent, expansionCap);
            List<byte[]> level = new ArrayList<>(leaves);
            for (int i = 0; i < leaves; i++) {
                byte[] leaf = new byte[leafBytes];
                leaf[0] = (byte) i;
                level.add(leaf);
            }
            List<byte[]> current = level;
            for (int d = 0; d < depth; d++) {
                if (current.size() >= expansionCap) {
                    break;
                }
                int cap = Math.min(expansionCap, current.size() * 2);
                List<byte[]> next = new ArrayList<>(cap);
                for (byte[] ref : current) {
                    if (next.size() >= expansionCap) {
                        break;
                    }
                    next.add(ref);
                    if (next.size() < expansionCap) {
                        next.add(ref);
                    }
                }
                current = next;
            }
            long h = 0L;
            for (byte[] b : current) {
                h += System.identityHashCode(b) + (b[0] & 0xffL);
            }
            Mechanism.hold(h);
            lastLeaves = current.size();
            events++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("transientEvents", events, "requests", reqCounter,
                    "lastExpandedLeaves", lastLeaves, "expansionCap", expansionCap,
                    "leafBytes", leafBytes);
        }
    }

    /** 10.3 NumberParse bounded: big exponent capped before parse and never retained. */
    public static final class NumberParseTransientBounded implements Mechanism {
        private volatile int exponent = 32768;
        private volatile int capChars = 65536;
        private volatile long everyNRequests = 32L;
        private volatile long reqCounter;
        private volatile long events;
        private volatile int lastChars;
        private volatile int lastHash;

        @Override
        public void start(Ctx c) {
            exponent = Math.max(1, c.paramI("exponent", 32768));
            capChars = Math.max(16, c.paramI("capChars", 65536));
            everyNRequests = Math.max(1L, c.paramI("everyNRequests", 32));
            reqCounter = 0L;
            events = 0L;
            lastChars = 0;
            lastHash = 0;
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyNRequests != 0L) {
                return;
            }
            int safeExp = Math.max(0, Math.min(exponent, capChars - 1));
            java.math.BigDecimal bd = new java.math.BigDecimal("1E" + safeExp);
            String s = bd.toPlainString();
            if (s.length() > capChars) {
                s = s.substring(0, capChars);
            }
            int h = s.hashCode();
            Mechanism.hold(h);
            lastChars = s.length();
            lastHash = h;
            events++;
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("transientEvents", events, "requests", reqCounter,
                    "lastChars", lastChars, "lastHash", lastHash,
                    "capChars", capChars);
        }
    }

    /** 10.4 ThreadLocalReused: one bounded buffer per worker thread, reused in place. */
    public static final class ThreadLocalReusedBounded implements Mechanism {
        private final ThreadLocal<byte[]> tl = new ThreadLocal<>();
        private final AtomicInteger allocations = new AtomicInteger();
        private final AtomicLong requests = new AtomicLong();
        private volatile int contextKiB = 128;

        @Override
        public void start(Ctx c) {
            contextKiB = Math.max(1, c.paramI("contextKiB", 128));
            allocations.set(0);
            requests.set(0L);
        }

        @Override
        public void onRequest(Ctx c) {
            int bytes = contextKiB * 1024;
            byte[] buf = tl.get();
            if (buf == null || buf.length != bytes) {
                buf = new byte[bytes];
                tl.set(buf);
                allocations.incrementAndGet();
            }
            buf[0] = (byte) (buf[0] + 1);
            Mechanism.hold(buf[0]);
            requests.incrementAndGet();
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("threadLocalAllocations", allocations.get(),
                    "requests", requests.get(), "contextKiB", contextKiB);
        }
    }

    /** 10.5 ThreadLocalVirtualThreads: fixed virtual threads + short-lived ephemeral ones. */
    public static final class ThreadLocalVirtualThreadsBounded implements Mechanism {
        private final ThreadLocal<byte[]> tl = new ThreadLocal<>();
        private final List<Thread> fixed = new ArrayList<>();
        private final AtomicLong ephemeralStarted = new AtomicLong();
        private final AtomicLong ephemeralCompleted = new AtomicLong();
        private volatile int fixedVirtualThreads = 64;
        private volatile int fixedSchemaKiB = 64;
        private volatile int ephemeralSchemaKiB = 2;
        private volatile boolean fixedStarted;

        @Override
        public void start(Ctx c) {
            fixedVirtualThreads = Math.max(1, c.paramI("fixedVirtualThreads", 64));
            fixedSchemaKiB = Math.max(1, c.paramI("fixedSchemaKiB", 64));
            ephemeralSchemaKiB = Math.max(1, c.paramI("ephemeralSchemaKiB", 2));
            ephemeralStarted.set(0L);
            ephemeralCompleted.set(0L);
            if (!fixedStarted) {
                fixedStarted = true;
                final int bytes = fixedSchemaKiB * 1024;
                for (int i = 0; i < fixedVirtualThreads; i++) {
                    Thread t = Thread.ofVirtual().start(() -> {
                        tl.set(new byte[bytes]);
                        Mechanism.hold(tl.get());
                        while (true) {
                            try {
                                Thread.sleep(1000L);
                            } catch (InterruptedException e) {
                                return;
                            }
                        }
                    });
                    fixed.add(t);
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            final int bytes = ephemeralSchemaKiB * 1024;
            ephemeralStarted.incrementAndGet();
            Thread.ofVirtual().start(() -> {
                byte[] schema = new byte[bytes];
                tl.set(schema);
                ExtSupport.touchFirst(schema);
                Mechanism.hold(schema[0]);
                ephemeralCompleted.incrementAndGet();
            });
        }

        @Override
        public Map<String, Object> stats() {
            int alive = 0;
            synchronized (fixed) {
                for (Thread t : fixed) {
                    if (t.isAlive()) {
                        alive++;
                    }
                }
            }
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("fixedVirtualThreads", fixedVirtualThreads);
            m.put("fixedAlive", alive);
            m.put("ephemeralStarted", ephemeralStarted.get());
            m.put("ephemeralCompleted", ephemeralCompleted.get());
            return m;
        }

        @Override
        public void stop() {
            synchronized (fixed) {
                for (Thread t : fixed) {
                    t.interrupt();
                }
                fixed.clear();
            }
        }
    }
}
