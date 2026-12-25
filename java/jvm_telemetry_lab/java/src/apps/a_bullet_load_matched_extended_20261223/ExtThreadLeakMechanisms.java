package apps.a_bullet_load_matched_extended_20261223;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Timer;
import java.util.TimerTask;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Thread-leak mechanisms (domain threads): platform threads, pools without
 * shutdown, uncancelled Timer tasks, permanently blocking waiters, and
 * ThreadGroup/ThreadLocal retention on long-lived threads. All leaked threads
 * are daemon so /shutdown can end the JVM, yet they never terminate on their
 * own while the scenario runs.
 */
public final class ExtThreadLeakMechanisms {

    private ExtThreadLeakMechanisms() {
    }

    private static long everyN(Ctx c, int dflt) {
        return Math.max(1L, c.paramI("everyNRequests", dflt));
    }

    private static int maxThreads(Ctx c, int dflt) {
        return Math.max(1, c.paramI("maxThreads", dflt));
    }

    /** 1.1 Bare platform threads parked forever, appended on every Nth request. */
    public static final class PlatformThreadAccumulation implements Mechanism {
        private final List<Thread> threads = new ArrayList<>();
        private volatile long reqCounter;
        private volatile long created;
        private volatile long everyN = 200L;
        private volatile int maxThreads = 760;
        private volatile int payloadBytes = 1024;

        @Override
        public void start(Ctx c) {
            everyN = everyN(c, 200);
            maxThreads = maxThreads(c, 760);
            payloadBytes = Math.max(16, c.paramI("payloadBytes", 1024));
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyN != 0) {
                return;
            }
            synchronized (this) {
                if (created >= maxThreads) {
                    return;
                }
                final int bytes = payloadBytes;
                Thread t = ExtSupport.daemon("absth-ext-plat-thread", () -> {
                    byte[] payload = new byte[bytes];
                    payload[0] = 1;
                    Mechanism.hold(payload);
                    ExtSupport.awaitNever();
                });
                t.start();
                threads.add(t);
                created++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("threadsCreated", created, "liveTracked", threads.size(),
                    "everyNRequests", everyN, "maxThreads", maxThreads);
        }
    }

    /** 1.2 Executor pools created on requests and never shut down. */
    public static final class PoolWithoutShutdown implements Mechanism {
        private final List<ExecutorService> pools = new ArrayList<>();
        private volatile long reqCounter;
        private volatile long created;
        private volatile long everyN = 420L;
        private volatile int threadsPerPool = 2;
        private volatile int maxThreads = 760;

        @Override
        public void start(Ctx c) {
            everyN = everyN(c, 420);
            threadsPerPool = Math.max(1, c.paramI("threadsPerPool", 2));
            maxThreads = maxThreads(c, 760);
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyN != 0) {
                return;
            }
            synchronized (this) {
                if (created + threadsPerPool > maxThreads) {
                    return;
                }
                ThreadFactory tf = ExtSupport.daemonFactory("absth-ext-leaked-pool");
                ExecutorService ex = Executors.newFixedThreadPool(threadsPerPool, tf);
                for (int i = 0; i < threadsPerPool; i++) {
                    ex.submit(ExtSupport::awaitNever);
                }
                pools.add(ex);
                created += threadsPerPool;
                Mechanism.hold(ex);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("poolsLeaked", pools.size(), "threadsCreated", created,
                    "threadsPerPool", threadsPerPool, "everyNRequests", everyN);
        }
    }

    /** 1.3 Timer threads scheduled at fixed rate and never cancelled. */
    public static final class TimerNeverCancelled implements Mechanism {
        private final List<Timer> timers = new ArrayList<>();
        private volatile long reqCounter;
        private volatile long created;
        private volatile long everyN = 300L;
        private volatile long periodMs = 1000L;
        private volatile int maxThreads = 760;

        @Override
        public void start(Ctx c) {
            everyN = everyN(c, 300);
            periodMs = Math.max(100, c.paramI("timerPeriodMs", 1000));
            maxThreads = maxThreads(c, 760);
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyN != 0) {
                return;
            }
            synchronized (this) {
                if (created >= maxThreads) {
                    return;
                }
                Timer timer = new Timer("absth-ext-timer-" + ExtSupport.nextId(), true);
                timer.scheduleAtFixedRate(new TimerTask() {
                    @Override
                    public void run() {
                        Mechanism.hold(periodMs);
                    }
                }, 1000L, periodMs);
                timers.add(timer);
                created++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("timersCreated", created, "timersHeld", timers.size(),
                    "periodMs", periodMs, "everyNRequests", everyN);
        }
    }

    /** 1.4 Threads that block on a monitor forever (nobody notifies). */
    public static final class BlockedForeverWait implements Mechanism {
        private static final Object LOCK = new Object();
        private final List<Thread> threads = new ArrayList<>();
        private volatile long reqCounter;
        private volatile long created;
        private volatile long everyN = 250L;
        private volatile int maxThreads = 800;

        @Override
        public void start(Ctx c) {
            everyN = everyN(c, 250);
            maxThreads = maxThreads(c, 800);
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyN != 0) {
                return;
            }
            synchronized (this) {
                if (created >= maxThreads) {
                    return;
                }
                Thread t = ExtSupport.daemon("absth-ext-wait-forever", () -> {
                    synchronized (LOCK) {
                        while (true) {
                            try {
                                LOCK.wait();
                            } catch (InterruptedException e) {
                                // Ignore interrupts and keep the leaked waiter alive.
                            }
                        }
                    }
                });
                t.start();
                threads.add(t);
                created++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("waitingThreads", created, "liveTracked", threads.size(),
                    "everyNRequests", everyN);
        }
    }

    /** 1.5 Dedicated ThreadGroups with parked threads holding ThreadLocal payloads. */
    public static final class ThreadGroupThreadLocalRetention implements Mechanism {
        private static final ThreadLocal<byte[]> TL = new ThreadLocal<>();
        private final List<ThreadGroup> groups = new ArrayList<>();
        private final List<Thread> threads = new ArrayList<>();
        private volatile long reqCounter;
        private volatile long created;
        private volatile long everyN = 280L;
        private volatile int threadsPerGroup = 1;
        private volatile int maxThreads = 700;
        private volatile int threadLocalBytes = 4096;

        @Override
        public void start(Ctx c) {
            everyN = everyN(c, 280);
            threadsPerGroup = Math.max(1, c.paramI("threadsPerGroup", 1));
            maxThreads = maxThreads(c, 700);
            threadLocalBytes = Math.max(64, c.paramI("threadLocalBytes", 4096));
        }

        @Override
        public void onRequest(Ctx c) {
            reqCounter++;
            if (reqCounter % everyN != 0) {
                return;
            }
            synchronized (this) {
                if (created + threadsPerGroup > maxThreads) {
                    return;
                }
                ThreadGroup group = new ThreadGroup("absth-ext-tg-" + ExtSupport.nextId());
                for (int i = 0; i < threadsPerGroup; i++) {
                    final int bytes = threadLocalBytes;
                    Thread t = new Thread(group, () -> {
                        TL.set(new byte[bytes]);
                        Mechanism.hold(TL.get());
                        ExtSupport.awaitNever();
                    }, "absth-ext-tg-thread-" + ExtSupport.nextId());
                    t.setDaemon(true);
                    t.start();
                    threads.add(t);
                    created++;
                }
                groups.add(group);
            }
        }

        @Override
        public Map<String, Object> stats() {
            return Map.of("threadGroups", groups.size(), "threadsCreated", created,
                    "threadLocalBytes", threadLocalBytes, "everyNRequests", everyN);
        }
    }
}
