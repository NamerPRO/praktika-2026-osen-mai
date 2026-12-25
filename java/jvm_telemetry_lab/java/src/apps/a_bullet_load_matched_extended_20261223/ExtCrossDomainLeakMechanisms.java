package apps.a_bullet_load_matched_extended_20261223;

import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Cross-domain leak mechanisms covering combinations of metaspace, threads,
 * off-heap, native and heap retention:
 *  - ClassLoaderLeak + ThreadLeak (metaspace;threads)
 *  - HttpClientLeak + direct buffers + threads (threads;native)
 *  - DirectByteBufferLeak + StaticCollectionGrowth (offheap;heap)
 *  - Mapped/Direct fragmentation + heap retention (native;heap)
 *  - unclosed Connection/Stream resources + thread leak (threads;native)
 */
public final class ExtCrossDomainLeakMechanisms {

    private ExtCrossDomainLeakMechanisms() {
    }

    /** 4.1 Generated classes retained in fresh ClassLoaders plus leaking threads. */
    public static final class ClassLoaderAndThreadLeak implements Mechanism {
        private final List<ExtGenLoader> loaders = new ArrayList<>();
        private final List<Class<?>> classes = new ArrayList<>();
        private final List<Thread> threads = new ArrayList<>();
        private ExtPacing pacing;
        private ExtGenLoader currentLoader;
        private long reqCounter;
        private long everyN = 400L;
        private int classesPerLoader = 8;
        private int methods;
        private int nops;
        private int fields;
        private int padStrings;
        private int padLen;
        private long shapeSeed;
        private long defined;
        private long retainedClasses;
        private long classesInLoader;
        private long threadsCreated;
        private long errors;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 400));
            classesPerLoader = Math.max(1, c.paramI("classesPerLoader", 8));
            int totalClasses = Math.max(1, c.paramI("totalClasses", 4000));
            int perChunk = Math.max(1, c.paramI("classesPerChunkMax", 8));
            methods = Math.max(1, c.paramI("methodsPerClass", 2));
            nops = Math.max(0, c.paramI("nopsPerMethod", 240));
            fields = Math.max(0, c.paramI("fieldsPerClass", 2));
            padStrings = Math.max(0, c.paramI("padStrings", 12));
            padLen = Math.max(8, c.paramI("padStringLen", 36));
            shapeSeed = c.paramI("shapeSeed", 830001);
            pacing = new ExtPacing(c, totalClasses, 1, perChunk);
            loaders.clear();
            classes.clear();
            threads.clear();
            currentLoader = null;
            reqCounter = 0L;
            defined = 0L;
            retainedClasses = 0L;
            classesInLoader = 0L;
            threadsCreated = 0L;
            errors = 0L;
        }

        private void spawnThread() {
            Thread t = ExtSupport.daemon("absth-ext-cl-thread",
                    () -> ExtSupport.sleepForever(60000L));
            t.start();
            threads.add(t);
            threadsCreated++;
        }

        private void defineOne() {
            if (currentLoader == null || classesInLoader >= classesPerLoader) {
                currentLoader = new ExtGenLoader();
                loaders.add(currentLoader);
                classesInLoader = 0L;
            }
            long id = defined++;
            String name = "ExtGen" + shapeSeed + "_" + id;
            byte[] bytes;
            try {
                bytes = ExtBytecodeGen.classBytes(name, methods, nops, fields,
                        padStrings, padLen, shapeSeed * 1000003L + id * 97L);
                Class<?> cls = currentLoader.define(name, bytes);
                classes.add(cls);
                classesInLoader++;
                retainedClasses++;
                Mechanism.hold(cls);
            } catch (Throwable t) {
                errors++;
            }
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                for (int i = 0; i < n; i++) {
                    defineOne();
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    spawnThread();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("classesDefined", defined);
                m.put("classesRetained", retainedClasses);
                m.put("retainedLoaders", loaders.size());
                m.put("threadsCreated", threadsCreated);
                m.put("errors", errors);
                return m;
            }
        }
    }

    /** 4.2 HttpClients with private executors retained plus direct buffers and threads. */
    public static final class HttpClientAndThreadsLeak implements Mechanism {
        private final List<Object> clients = new ArrayList<>();
        private final List<ExecutorService> executors = new ArrayList<>();
        private final List<ByteBuffer> buffers = new ArrayList<>();
        private ExtPacing pacing;
        private long reqCounter;
        private long everyN = 900L;
        private int threadsPerClient = 1;
        private long created;
        private long threadsCreated;
        private long retainedBytes;
        private long chunks;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 900));
            threadsPerClient = Math.max(1, c.paramI("threadsPerClient", 1));
            long target = (long) (c.param("targetMiB", 24.0) * ExtNative.MIB);
            int cmin = Math.max(1, c.paramI("chunkMinBytes", 262144));
            int cmax = Math.max(cmin, c.paramI("chunkMaxBytes", 524288));
            pacing = new ExtPacing(c, target, cmin, cmax);
            clients.clear();
            executors.clear();
            buffers.clear();
            reqCounter = 0L;
            created = 0L;
            threadsCreated = 0L;
            retainedBytes = 0L;
            chunks = 0L;
        }

        private void spawnClient() {
            java.net.http.HttpClient client = java.net.http.HttpClient.newBuilder()
                    .connectTimeout(java.time.Duration.ofSeconds(1)).build();
            clients.add(client);
            final ExecutorService ex = Executors.newFixedThreadPool(threadsPerClient,
                    ExtSupport.daemonFactory("absth-ext-http-worker"));
            for (int i = 0; i < threadsPerClient; i++) {
                ex.submit(() -> ExtSupport.awaitNever());
            }
            executors.add(ex);
            created++;
            threadsCreated += threadsPerClient;
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                ByteBuffer b = ByteBuffer.allocateDirect(n);
                ExtNative.touch(b);
                buffers.add(b);
                retainedBytes += n;
                chunks++;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    spawnClient();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("clientsHeld", clients.size());
                m.put("clientExecutors", executors.size());
                m.put("threadsCreated", threadsCreated);
                m.put("directBuffers", buffers.size());
                m.put("retainedBytes", retainedBytes);
                m.put("chunks", chunks);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : buffers) {
                    ExtNative.free(b);
                }
                buffers.clear();
            }
        }
    }

    /** 4.3 DirectByteBufferLeak combined with StaticCollectionGrowth (heap). */
    public static final class DirectBufferAndHeapCollectionGrowth implements Mechanism {
        private final List<ByteBuffer> directBuffers = new ArrayList<>();
        private final List<byte[]> heapChunks = new ArrayList<>();
        private ExtPacing heapPacing;
        private ExtPacing directPacing;
        private long heapBytes;
        private long directBytes;
        private long heapChunksCount;
        private long directChunksCount;

        @Override
        public void start(Ctx c) {
            int cmin = Math.max(1, c.paramI("chunkMinBytes", 262144));
            int cmax = Math.max(cmin, c.paramI("chunkMaxBytes", 1048576));
            long heapTarget = (long) (c.param("targetHeapMiB", 30.0) * ExtNative.MIB);
            long directTarget = (long) (c.param("targetDirectMiB", 24.0) * ExtNative.MIB);
            heapPacing = new ExtPacing(c, heapTarget, cmin, cmax);
            directPacing = new ExtPacing(c, directTarget, cmin, cmax);
            directBuffers.clear();
            heapChunks.clear();
            heapBytes = 0L;
            directBytes = 0L;
            heapChunksCount = 0L;
            directChunksCount = 0L;
        }

        private void pump(Ctx c) {
            long elapsed = heapPacing.activateMs();
            int n;
            while ((n = heapPacing.nextChunk(elapsed)) > 0) {
                byte[] p = new byte[n];
                ExtSupport.touchEdges(p);
                heapChunks.add(p);
                heapBytes += n;
                heapChunksCount++;
            }
            elapsed = directPacing.activateMs();
            while ((n = directPacing.nextChunk(elapsed)) > 0) {
                ByteBuffer b = ByteBuffer.allocateDirect(n);
                ExtNative.touch(b);
                directBuffers.add(b);
                directBytes += n;
                directChunksCount++;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (heapPacing != null) {
                    pump(c);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("heapChunks", heapChunks.size());
                m.put("heapBytes", heapBytes);
                m.put("heapChunksAllocated", heapChunksCount);
                m.put("directBuffers", directBuffers.size());
                m.put("directBytes", directBytes);
                m.put("directChunksAllocated", directChunksCount);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : directBuffers) {
                    ExtNative.free(b);
                }
                directBuffers.clear();
                heapChunks.clear();
            }
        }
    }

    /** 4.4 Mapped/direct regions with partial release + fragmenting heap chunks. */
    public static final class MappedRegionsAndHeapFragmentation implements Mechanism {
        private final List<MappedByteBuffer> mapped = new ArrayList<>();
        private final List<byte[]> heap = new ArrayList<>();
        private ExtPacing mappedPacing;
        private ExtPacing heapPacing;
        private Path file;
        private long offset;
        private long mapIndex;
        private long retainedMappedBytes;
        private long heapBytes;
        private long freedRegions;
        private long errors;
        private int releaseEvery = 5;

        @Override
        public void start(Ctx c) {
            releaseEvery = Math.max(2, c.paramI("releaseEvery", 5));
            double netMapped = c.param("targetMappedMiB", 28.0);
            long gross = (long) (netMapped * ExtNative.MIB * releaseEvery / (double) (releaseEvery - 1));
            int mapChunk = Math.max(4096, c.paramI("mapChunkBytes", 1048576));
            int hmin = Math.max(1024, c.paramI("heapChunkMinBytes", 65536));
            int hmax = Math.max(hmin, c.paramI("heapChunkMaxBytes", 262144));
            long heapTarget = (long) (c.param("targetHeapMiB", 26.0) * ExtNative.MIB);
            mappedPacing = new ExtPacing(c, gross, mapChunk, mapChunk);
            heapPacing = new ExtPacing(c, heapTarget, hmin, hmax);
            mapped.clear();
            heap.clear();
            offset = 0L;
            mapIndex = 0L;
            retainedMappedBytes = 0L;
            heapBytes = 0L;
            freedRegions = 0L;
            errors = 0L;
            try {
                file = ExtNative.tempFile("absth-ext-frag-map-");
            } catch (Throwable t) {
                file = null;
                errors++;
            }
        }

        private void pumpMapped() {
            long elapsed = mappedPacing.activateMs();
            int n;
            while ((n = mappedPacing.nextChunk(elapsed)) > 0) {
                if (file == null) {
                    errors++;
                    continue;
                }
                try {
                    MappedByteBuffer mb = ExtNative.mapPrivate(file, offset, n);
                    offset += n;
                    ExtNative.touch(mb);
                    long idx = mapIndex++;
                    if (idx % releaseEvery == releaseEvery - 1L) {
                        ExtNative.free(mb);
                        freedRegions++;
                    } else {
                        mapped.add(mb);
                        retainedMappedBytes += n;
                    }
                } catch (Throwable t) {
                    errors++;
                }
            }
        }

        private void pumpHeap() {
            long elapsed = heapPacing.activateMs();
            int n;
            while ((n = heapPacing.nextChunk(elapsed)) > 0) {
                byte[] p = new byte[n];
                ExtSupport.touchEdges(p);
                heap.add(p);
                heapBytes += n;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (mappedPacing == null) {
                    return;
                }
                pumpMapped();
                pumpHeap();
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("mappedRegions", mapped.size());
                m.put("mappedRetainedBytes", retainedMappedBytes);
                m.put("freedRegions", freedRegions);
                m.put("heapChunks", heap.size());
                m.put("heapBytes", heapBytes);
                m.put("releaseEvery", releaseEvery);
                m.put("errors", errors);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (MappedByteBuffer b : mapped) {
                    ExtNative.free(b);
                }
                mapped.clear();
                heap.clear();
                ExtNative.deleteQuietly(file);
                file = null;
            }
        }
    }

    /** 4.5 Unclosed connections/streams holding direct buffers plus leaking threads. */
    public static final class ConnectionStreamAndThreadLeak implements Mechanism {
        private static final class FakeStream {
            final byte[] buffer;

            FakeStream(byte[] buffer) {
                this.buffer = buffer;
            }
        }

        private final List<ByteBuffer> socketBuffers = new ArrayList<>();
        private final List<FakeStream> openStreams = new ArrayList<>();
        private final List<Thread> threads = new ArrayList<>();
        private ExtPacing pacing;
        private long reqCounter;
        private long everyN = 420L;
        private int streamBufferKiB = 4;
        private long retainedDirectBytes;
        private long streamBytes;
        private long chunks;
        private long threadsCreated;

        @Override
        public void start(Ctx c) {
            everyN = Math.max(1L, c.paramI("everyNRequests", 420));
            streamBufferKiB = Math.max(1, c.paramI("streamBufferKiB", 4));
            long target = (long) (c.param("targetMiB", 26.0) * ExtNative.MIB);
            int cmin = Math.max(1, c.paramI("chunkMinBytes", 262144));
            int cmax = Math.max(cmin, c.paramI("chunkMaxBytes", 524288));
            pacing = new ExtPacing(c, target, cmin, cmax);
            socketBuffers.clear();
            openStreams.clear();
            threads.clear();
            reqCounter = 0L;
            retainedDirectBytes = 0L;
            streamBytes = 0L;
            chunks = 0L;
            threadsCreated = 0L;
        }

        private void spawnThread() {
            Thread t = ExtSupport.daemon("absth-ext-conn-thread",
                    () -> ExtSupport.sleepForever(60000L));
            t.start();
            threads.add(t);
            threadsCreated++;
        }

        private void pump(Ctx c) {
            long elapsed = pacing.activateMs();
            int n;
            while ((n = pacing.nextChunk(elapsed)) > 0) {
                ByteBuffer b = ByteBuffer.allocateDirect(n);
                ExtNative.touch(b);
                socketBuffers.add(b);
                retainedDirectBytes += n;
                chunks++;
                byte[] sb = new byte[streamBufferKiB * 1024];
                ExtSupport.touchEdges(sb);
                openStreams.add(new FakeStream(sb));
                streamBytes += sb.length;
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                reqCounter++;
                if (pacing == null) {
                    return;
                }
                if (reqCounter % everyN == 0L) {
                    spawnThread();
                }
                pump(c);
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("openConnections", socketBuffers.size());
                m.put("openStreams", openStreams.size());
                m.put("retainedDirectBytes", retainedDirectBytes);
                m.put("streamHeapBytes", streamBytes);
                m.put("threadsCreated", threadsCreated);
                m.put("chunks", chunks);
                return m;
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                for (ByteBuffer b : socketBuffers) {
                    ExtNative.free(b);
                }
                socketBuffers.clear();
                openStreams.clear();
            }
        }
    }
}
