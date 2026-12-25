package apps.a_bullet_load_matched_extended_20261223;

import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Off-heap leak mechanisms (domain offheap / offheap;native): direct buffer
 * lists, mapped regions, direct pool checkout without return, slice views
 * retaining parents, and a hybrid direct/mapped cache with partial release.
 * All allocations are page-touched and paced; retained data never evicts.
 */
public final class ExtOffheapLeakMechanisms {

    private ExtOffheapLeakMechanisms() {
    }

    abstract static class PacedOffheapLeak implements Mechanism {
        protected ExtPacing pacing;
        protected long retained;
        protected long chunks;
        protected long errors;

        protected double targetMiB(Ctx c) {
            return c.param("targetMiB", 28.0);
        }

        protected int chunkMin(Ctx c) {
            return Math.max(1, c.paramI("chunkMinBytes", 524288));
        }

        protected int chunkMax(Ctx c) {
            return Math.max(chunkMin(c), c.paramI("chunkMaxBytes", 1048576));
        }

        protected abstract boolean addNative(int n, Ctx c) throws Throwable;

        protected abstract void clearAll();

        protected abstract long entries();

        protected void init(Ctx c) {
        }

        protected final void setupPacing(Ctx c, long targetBytes) {
            pacing = new ExtPacing(c, targetBytes, chunkMin(c), chunkMax(c));
            retained = 0L;
            chunks = 0L;
            errors = 0L;
        }

        @Override
        public void start(Ctx c) {
            long target = (long) (targetMiB(c) * ExtNative.MIB);
            setupPacing(c, target);
            init(c);
        }

        protected final void pump(Ctx c) {
            if (pacing == null) {
                return;
            }
            synchronized (this) {
                long elapsed = pacing.activateMs();
                int n;
                while ((n = pacing.nextChunk(elapsed)) > 0) {
                    try {
                        if (addNative(n, c)) {
                            retained += n;
                            chunks++;
                        } else {
                            errors++;
                        }
                    } catch (Throwable t) {
                        errors++;
                    }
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
                m.put("errors", errors);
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

    /** 2.1 DirectByteBuffer list leak: direct buffers retained monotonically. */
    public static final class DirectByteBufferListLeak extends PacedOffheapLeak {
        private final List<ByteBuffer> buffers = new ArrayList<>();

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            ExtNative.touch(b);
            buffers.add(b);
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : buffers) {
                ExtNative.free(b);
            }
            buffers.clear();
        }

        @Override
        protected long entries() {
            return buffers.size();
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 2.2 MappedBufferLeak: private temp-file mappings touched and retained. */
    public static final class MappedBufferRegionLeak extends PacedOffheapLeak {
        private final List<MappedByteBuffer> regions = new ArrayList<>();
        private Path file;
        private long offset;

        @Override
        protected void init(Ctx c) {
            offset = 0L;
            try {
                file = ExtNative.tempFile("absth-ext-mmap-leak-");
            } catch (Throwable t) {
                file = null;
                errors++;
            }
        }

        @Override
        protected boolean addNative(int n, Ctx c) throws Throwable {
            if (file == null) {
                return false;
            }
            MappedByteBuffer mb = ExtNative.mapPrivate(file, offset, n);
            offset += n;
            ExtNative.touch(mb);
            regions.add(mb);
            return true;
        }

        @Override
        protected void clearAll() {
            for (MappedByteBuffer b : regions) {
                ExtNative.free(b);
            }
            regions.clear();
            ExtNative.deleteQuietly(file);
            file = null;
        }

        @Override
        protected long entries() {
            return regions.size();
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 2.3 Direct pool checkout leak: every checked-out pool block is forgotten. */
    public static final class DirectPoolCheckoutLeak extends PacedOffheapLeak {
        private final List<ByteBuffer> outstanding = new ArrayList<>();
        private long checkouts;

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            ExtNative.touch(b);
            outstanding.add(b);
            checkouts++;
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : outstanding) {
                ExtNative.free(b);
            }
            outstanding.clear();
        }

        @Override
        protected long entries() {
            return outstanding.size();
        }

        @Override
        public Map<String, Object> stats() {
            Map<String, Object> m = super.stats();
            m.put("checkouts", checkouts);
            return m;
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 2.4 Direct slice views retained in a history list pin their parents. */
    public static final class DirectSliceViewRetention extends PacedOffheapLeak {
        private final List<ByteBuffer> slices = new ArrayList<>();
        private int sliceBytes;

        @Override
        protected int chunkMin(Ctx c) {
            return Math.max(4096, c.paramI("parentBytes", 2 * 1024 * 1024));
        }

        @Override
        protected int chunkMax(Ctx c) {
            return chunkMin(c);
        }

        @Override
        protected void init(Ctx c) {
            sliceBytes = Math.max(1024, c.paramI("sliceBytes", 16384));
        }

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer parent = ByteBuffer.allocateDirect(n);
            ExtNative.touch(parent);
            int len = Math.min(sliceBytes, n);
            ByteBuffer slice = parent.slice(0, len);
            slice.put(0, (byte) 1);
            slices.add(slice);
            return true;
        }

        @Override
        protected void clearAll() {
            slices.clear();
        }

        @Override
        protected long entries() {
            return slices.size();
        }

        @Override
        public Map<String, Object> stats() {
            Map<String, Object> m = super.stats();
            m.put("sliceBytes", sliceBytes);
            return m;
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }

    /** 2.5 Hybrid direct/mapped history cache with partial release (every Nth). */
    public static final class MappedAndDirectPartialReleaseCache extends PacedOffheapLeak {
        private final List<ByteBuffer> history = new ArrayList<>();
        private Path file;
        private long offset;
        private long index;
        private long released;
        private int releaseEvery = 5;

        @Override
        public void start(Ctx c) {
            releaseEvery = Math.max(2, c.paramI("releaseEvery", 5));
            double netMiB = targetMiB(c);
            long gross = (long) (netMiB * ExtNative.MIB * releaseEvery / (double) (releaseEvery - 1));
            setupPacing(c, gross);
            init(c);
        }

        @Override
        protected void init(Ctx c) {
            offset = 0L;
            index = 0L;
            released = 0L;
            try {
                file = ExtNative.tempFile("absth-ext-mmap-hybrid-");
            } catch (Throwable t) {
                file = null;
                errors++;
            }
        }

        @Override
        protected boolean addNative(int n, Ctx c) throws Throwable {
            long i = index++;
            boolean direct = (i % 2L) == 0L;
            ByteBuffer b;
            if (direct) {
                b = ByteBuffer.allocateDirect(n);
            } else {
                if (file == null) {
                    return false;
                }
                b = ExtNative.mapPrivate(file, offset, n);
                offset += n;
            }
            ExtNative.touch(b);
            if (i % releaseEvery == releaseEvery - 1L) {
                ExtNative.free(b);
                released++;
            } else {
                history.add(b);
            }
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : history) {
                ExtNative.free(b);
            }
            history.clear();
            ExtNative.deleteQuietly(file);
            file = null;
        }

        @Override
        protected long entries() {
            return history.size();
        }

        @Override
        public Map<String, Object> stats() {
            Map<String, Object> m = super.stats();
            m.put("releasedBuffers", released);
            m.put("releaseEvery", releaseEvery);
            return m;
        }

        @Override
        public void onRequest(Ctx c) {
            pump(c);
        }
    }
}
