package apps.newtests;

import java.lang.ref.SoftReference;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Mechanisms for the separate NEWTESTS package. These are deliberately not
 * part of the frozen 84-scenario corpus; they probe phase changes, slow leaks,
 * sawtooth/release patterns and bounded look-alikes.
 */
public final class NewMech {

    private NewMech() {
    }

    private static long elapsedSec(long startNs) {
        return (System.nanoTime() - startNs) / 1_000_000_000L;
    }

    /** Leak starts after delaySec; before that nothing is retained. */
    public static final class DelayedRetention implements Mechanism {
        private static final List<byte[]> RETAINED = new ArrayList<>();
        private long startNs = -1;
        private int delaySec = 600;
        private int bytes = 4096;

        @Override
        public void start(Ctx c) {
            // start() вызывается до idle-прогрева JVM; отсчёт сценария
            // начинаем только с первого запроса во время записи.
            startNs = -1;
            delaySec = c.paramI("delaySec", delaySec);
            bytes = c.paramI("bytesPerRequest", bytes);
        }

        @Override
        public void onRequest(Ctx c) {
            if (startNs < 0) {
                startNs = System.nanoTime();
            }
            if (elapsedSec(startNs) >= delaySec) {
                RETAINED.add(new byte[bytes]);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retained", RETAINED.size(), "delaySec", delaySec);
        }
    }

    /** Constant very slow leak: 1 KiB/request. */
    public static final class SlowRetention implements Mechanism {
        private static final List<byte[]> RETAINED = new ArrayList<>();
        private int bytes = 1024;

        @Override
        public void start(Ctx c) {
            bytes = c.paramI("bytesPerRequest", bytes);
        }

        @Override
        public void onRequest(Ctx c) {
            RETAINED.add(new byte[bytes]);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retained", RETAINED.size());
        }
    }

    /** Net growth with periodic partial release (sawtooth). */
    public static final class SawtoothRetention implements Mechanism {
        private static final List<byte[]> RETAINED = new ArrayList<>();
        private long startNs = -1;
        private long lastDropSec = -1;
        private int bytes = 4096;
        private int periodSec = 300;
        private double releaseFrac = 0.15;

        @Override
        public void start(Ctx c) {
            startNs = -1;
            lastDropSec = -1;
            bytes = c.paramI("bytesPerRequest", bytes);
            periodSec = c.paramI("periodSec", periodSec);
            releaseFrac = c.param("releaseFrac", releaseFrac);
        }

        @Override
        public void onRequest(Ctx c) {
            if (startNs < 0) {
                startNs = System.nanoTime();
            }
            long e = elapsedSec(startNs);
            long bucket = e / periodSec;
            if (bucket != lastDropSec) {
                lastDropSec = bucket;
                int drop = (int) Math.floor(RETAINED.size() * releaseFrac);
                for (int i = 0; i < drop && !RETAINED.isEmpty(); i++) {
                    RETAINED.remove(RETAINED.size() - 1);
                }
            }
            RETAINED.add(new byte[bytes]);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retained", RETAINED.size(), "periodSec", periodSec);
        }
    }

    /** Retention only during 20-second bursts every 120 seconds. */
    public static final class BurstyRetention implements Mechanism {
        private static final List<byte[]> RETAINED = new ArrayList<>();
        private long startNs = -1;
        private int bytes = 8192;

        @Override
        public void start(Ctx c) {
            startNs = -1;
            bytes = c.paramI("bytesPerRequest", bytes);
        }

        @Override
        public void onRequest(Ctx c) {
            if (startNs < 0) {
                startNs = System.nanoTime();
            }
            long e = elapsedSec(startNs);
            if ((e % 120) < 20) {
                RETAINED.add(new byte[bytes]);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retained", RETAINED.size());
        }
    }

    /** Per-request retained bytes grow with time: accelerating leak. */
    public static final class AcceleratingRetention implements Mechanism {
        private static final List<byte[]> RETAINED = new ArrayList<>();
        private long startNs = -1;
        private int bytes = 1024;
        private int growthBytesPerSec = 2;

        @Override
        public void start(Ctx c) {
            startNs = -1;
            bytes = c.paramI("bytesPerRequest", bytes);
            growthBytesPerSec = c.paramI("growthBytesPerSec", growthBytesPerSec);
        }

        @Override
        public void onRequest(Ctx c) {
            if (startNs < 0) {
                startNs = System.nanoTime();
            }
            int b = Math.min(64 * 1024, bytes + growthBytesPerSec * (int) elapsedSec(startNs));
            RETAINED.add(new byte[b]);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("retained", RETAINED.size());
        }
    }

    /** Bounded cache fills to maxBytes, then stays flat (benign). */
    public static final class BoundedFill implements Mechanism {
        private static final List<byte[]> DATA = new ArrayList<>();
        private long total;
        private long maxBytes = 220L * 1024 * 1024;
        private int valueBytes = 4096;

        @Override
        public void start(Ctx c) {
            maxBytes = (long) c.param("maxMiB", maxBytes / 1024.0 / 1024.0) * 1024 * 1024;
            valueBytes = c.paramI("valueBytes", valueBytes);
        }

        @Override
        public void onRequest(Ctx c) {
            if (total + valueBytes <= maxBytes) {
                DATA.add(new byte[valueBytes]);
                total += valueBytes;
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", DATA.size(), "totalMiB", total / 1024.0 / 1024.0);
        }
    }

    /** SoftReference cache with release under pressure (benign). */
    public static final class SoftRelease implements Mechanism {
        private static final List<SoftReference<byte[]>> DATA = new ArrayList<>();
        private int valueBytes = 32 * 1024;

        @Override
        public void start(Ctx c) {
            valueBytes = c.paramI("valueKiB", 32) * 1024;
        }

        @Override
        public void onRequest(Ctx c) {
            DATA.add(new SoftReference<>(new byte[valueBytes]));
        }

        @Override
        public Map<String, Object> stats() {
            long alive = DATA.stream().filter(r -> r.get() != null).count();
            return Map.of("entries", DATA.size(), "alive", alive);
        }
    }

    /** Temporary growth for holdSec, then release (benign load transient). */
    public static final class LoadStepTransient implements Mechanism {
        private static final List<byte[]> DATA = new ArrayList<>();
        private long startNs = -1;
        private int holdSec = 300;
        private int valueBytes = 16 * 1024;
        private boolean cleared;

        @Override
        public void start(Ctx c) {
            startNs = -1;
            cleared = false;
            holdSec = c.paramI("holdSec", holdSec);
            valueBytes = c.paramI("valueBytes", valueBytes);
        }

        @Override
        public void onRequest(Ctx c) {
            if (startNs < 0) {
                startNs = System.nanoTime();
            }
            if (elapsedSec(startNs) < holdSec) {
                DATA.add(new byte[valueBytes]);
            } else if (!cleared) {
                cleared = true;
                DATA.clear();
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", DATA.size(), "cleared", cleared);
        }
    }

    /** Bounded ring of buffers: allocation and eviction, bounded live set. */
    public static final class BoundedRing implements Mechanism {
        private static final Deque<byte[]> DATA = new ArrayDeque<>();
        private int valueBytes = 16 * 1024;
        private int maxEntries = 12_000;

        @Override
        public void start(Ctx c) {
            valueBytes = c.paramI("valueBytes", valueBytes);
            maxEntries = c.paramI("maxEntries", maxEntries);
        }

        @Override
        public void onRequest(Ctx c) {
            DATA.addLast(new byte[valueBytes]);
            while (DATA.size() > maxEntries) {
                DATA.removeFirst();
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("entries", DATA.size());
        }
    }

    /** High allocation churn with no retained live set (benign). */
    public static final class ChurnStable implements Mechanism {
        private int valueBytes = 256 * 1024;
        private volatile long touched;

        @Override
        public void start(Ctx c) {
            valueBytes = c.paramI("valueKiB", 256) * 1024;
        }

        @Override
        public void onRequest(Ctx c) {
            byte[] b = new byte[valueBytes];
            b[0] = (byte) c.rng().nextInt(256);
            touched += b[0];
            Mechanism.hold(b);
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("touched", touched);
        }
    }
}
