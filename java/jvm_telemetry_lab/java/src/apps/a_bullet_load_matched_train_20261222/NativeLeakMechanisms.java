package apps.a_bullet_load_matched_train_20261222;

import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedList;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * 10 native/off-heap retention leak mechanisms (25 scenarios via params/schedules).
 * Direct/mapped buffers are page-touched and retained without eviction.
 */
public final class NativeLeakMechanisms {

    private NativeLeakMechanisms() {
    }

    abstract static class PacedNativeLeak implements Mechanism {
        protected Pacing pacing;
        protected long retained;
        protected long chunks;
        protected long errors;

        protected int chunkMin(Ctx c) {
            return Math.max(1, c.paramI("chunkMinBytes", 262144));
        }

        protected int chunkMax(Ctx c) {
            return Math.max(chunkMin(c), c.paramI("chunkMaxBytes", 1048576));
        }

        protected double targetMiB(Ctx c) {
            return c.param("targetMiB", 48.0);
        }

        protected abstract boolean addNative(int n, Ctx c) throws Throwable;

        protected abstract void clearAll();

        protected abstract long entries();

        @Override
        public void start(Ctx c) {
            long target = (long) (targetMiB(c) * NativeUtil.MIB);
            pacing = new Pacing(c, target, chunkMin(c), chunkMax(c));
            retained = 0L;
            chunks = 0L;
            errors = 0L;
        }

        protected final void pump(Ctx c) {
            if (pacing == null) {
                return;
            }
            long elapsed = pacing.activateMs();
            int n = pacing.nextChunk(elapsed);
            if (n > 0) {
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

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of(
                        "retainedBytes", retained,
                        "chunks", chunks,
                        "entries", entries(),
                        "errors", errors,
                        "targetBytes", pacing == null ? 0L : pacing.targetBytes());
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                clearAll();
            }
        }
    }

    // ------------------------------------------------------------ onRequest-driven

    public static final class DirectBufferListLeak extends PacedNativeLeak {
        private final ArrayList<ByteBuffer> buffers = new ArrayList<>();

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            NativeUtil.touch(b);
            buffers.add(b);
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : buffers) {
                NativeUtil.free(b);
            }
            buffers.clear();
        }

        @Override
        protected long entries() {
            return buffers.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class DirectBatchCacheLeak extends PacedNativeLeak {
        private final ArrayList<ByteBuffer[]> batches = new ArrayList<>();
        private ByteBuffer[] current = new ByteBuffer[8];
        private int inBatch;

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            NativeUtil.touch(b);
            current[inBatch++] = b;
            if (inBatch == 8) {
                batches.add(current);
                current = new ByteBuffer[8];
                inBatch = 0;
            }
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer[] arr : batches) {
                for (ByteBuffer b : arr) {
                    if (b != null) {
                        NativeUtil.free(b);
                    }
                }
            }
            batches.clear();
            if (current != null) {
                for (ByteBuffer b : current) {
                    if (b != null) {
                        NativeUtil.free(b);
                    }
                }
            }
            current = new ByteBuffer[8];
            inBatch = 0;
        }

        @Override
        protected long entries() {
            return (long) batches.size() * 8L + inBatch;
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class MappedSegmentHistoryLeak extends PacedNativeLeak {
        private Path file;
        private long mapOffset;
        private final LinkedList<MappedByteBuffer> history = new LinkedList<>();

        @Override
        protected boolean addNative(int n, Ctx c) throws Throwable {
            if (file == null) {
                file = NativeUtil.tempFile("absth_mh_");
            }
            MappedByteBuffer mb = NativeUtil.mapPrivate(file, mapOffset, n);
            NativeUtil.touch(mb);
            mapOffset += n;
            history.addLast(mb);
            return true;
        }

        @Override
        protected void clearAll() {
            for (MappedByteBuffer mb : history) {
                NativeUtil.free(mb);
            }
            history.clear();
            NativeUtil.deleteQuietly(file);
            file = null;
            mapOffset = 0L;
        }

        @Override
        protected long entries() {
            return history.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class HybridDirectMappedLeak extends PacedNativeLeak {
        private Path file;
        private long mapOffset;
        private long directBytes;
        private long mappedBytes;
        private final ArrayList<ByteBuffer> buffers = new ArrayList<>();

        @Override
        protected boolean addNative(int n, Ctx c) throws Throwable {
            if ((chunks & 1L) == 0L) {
                ByteBuffer b = ByteBuffer.allocateDirect(n);
                NativeUtil.touch(b);
                buffers.add(b);
                directBytes += n;
            } else {
                if (file == null) {
                    file = NativeUtil.tempFile("absth_hy_");
                }
                MappedByteBuffer mb = NativeUtil.mapPrivate(file, mapOffset, n);
                NativeUtil.touch(mb);
                mapOffset += n;
                buffers.add(mb);
                mappedBytes += n;
            }
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : buffers) {
                NativeUtil.free(b);
            }
            buffers.clear();
            NativeUtil.deleteQuietly(file);
            file = null;
            mapOffset = 0L;
            directBytes = 0L;
            mappedBytes = 0L;
        }

        @Override
        protected long entries() {
            return buffers.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class DirectBufferMapLeak extends PacedNativeLeak {
        private final HashMap<String, ByteBuffer> map = new HashMap<>();

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            NativeUtil.touch(b);
            map.put("b" + chunks, b);
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : map.values()) {
                NativeUtil.free(b);
            }
            map.clear();
        }

        @Override
        protected long entries() {
            return map.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class DirectPoolCheckoutLeak extends PacedNativeLeak {
        private final ArrayDeque<ByteBuffer> checkedOut = new ArrayDeque<>();

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            NativeUtil.touch(b);
            checkedOut.addLast(b);
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : checkedOut) {
                NativeUtil.free(b);
            }
            checkedOut.clear();
        }

        @Override
        protected long entries() {
            return checkedOut.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class MappedFileRegionLeak extends PacedNativeLeak {
        private Path file;
        private long mapOffset;
        private final ArrayList<MappedByteBuffer> maps = new ArrayList<>();

        @Override
        protected boolean addNative(int n, Ctx c) throws Throwable {
            if (file == null) {
                file = NativeUtil.tempFile("absth_ml_");
            }
            MappedByteBuffer mb = NativeUtil.mapPrivate(file, mapOffset, n);
            NativeUtil.touch(mb);
            mapOffset += n;
            maps.add(mb);
            return true;
        }

        @Override
        protected void clearAll() {
            for (MappedByteBuffer mb : maps) {
                NativeUtil.free(mb);
            }
            maps.clear();
            NativeUtil.deleteQuietly(file);
            file = null;
            mapOffset = 0L;
        }

        @Override
        protected long entries() {
            return maps.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class MappedFileCacheLeak extends PacedNativeLeak {
        private final ArrayList<MappedByteBuffer> maps = new ArrayList<>();
        private final ArrayList<Path> files = new ArrayList<>();

        @Override
        protected boolean addNative(int n, Ctx c) throws Throwable {
            Path f = NativeUtil.tempFile("absth_mc_");
            MappedByteBuffer mb = NativeUtil.mapPrivate(f, 0L, n);
            NativeUtil.touch(mb);
            maps.add(mb);
            files.add(f);
            return true;
        }

        @Override
        protected void clearAll() {
            for (MappedByteBuffer mb : maps) {
                NativeUtil.free(mb);
            }
            maps.clear();
            for (Path f : files) {
                NativeUtil.deleteQuietly(f);
            }
            files.clear();
        }

        @Override
        protected long entries() {
            return maps.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class DirectSliceViewLeak extends PacedNativeLeak {
        private final ArrayList<ByteBuffer> parents = new ArrayList<>();
        private final ArrayList<ByteBuffer> views = new ArrayList<>();

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer p = ByteBuffer.allocateDirect(n);
            NativeUtil.touch(p);
            ByteBuffer v = p.slice();
            parents.add(p);
            views.add(v);
            return true;
        }

        @Override
        protected void clearAll() {
            views.clear();
            for (ByteBuffer p : parents) {
                NativeUtil.free(p);
            }
            parents.clear();
        }

        @Override
        protected long entries() {
            return views.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class DirectStepTrancheLeak extends PacedNativeLeak {
        private final ArrayList<ByteBuffer> buffers = new ArrayList<>();

        @Override
        protected boolean addNative(int n, Ctx c) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            NativeUtil.touch(b);
            buffers.add(b);
            return true;
        }

        @Override
        protected void clearAll() {
            for (ByteBuffer b : buffers) {
                NativeUtil.free(b);
            }
            buffers.clear();
        }

        @Override
        protected long entries() {
            return buffers.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }
}
