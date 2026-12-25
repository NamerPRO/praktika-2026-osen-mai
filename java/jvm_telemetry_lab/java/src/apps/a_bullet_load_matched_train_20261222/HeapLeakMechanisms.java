package apps.a_bullet_load_matched_train_20261222;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedList;
import java.util.Map;
import java.util.Properties;
import java.util.TreeMap;
import java.util.WeakHashMap;
import java.util.concurrent.ConcurrentHashMap;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * 25 heap-retention leak mechanisms for the load-matched training corpus.
 * All mechanisms retain payload monotonically (paced by Pacing) and never
 * evict. The active clock starts on the first active hook call.
 */
public final class HeapLeakMechanisms {

    private HeapLeakMechanisms() {
    }

    abstract static class PacedLeak implements Mechanism {
        protected Pacing pacing;
        protected long retained;
        protected long chunks;

        protected abstract void accept(byte[] payload);

        protected abstract void clearAll();

        protected abstract long entries();

        protected double targetMiB(Ctx c) {
            return c.param("targetPayloadMiB", 36.0);
        }

        protected int chunkMin(Ctx c) {
            return Math.max(1, c.paramI("chunkMinBytes", 1024));
        }

        protected int chunkMax(Ctx c) {
            return Math.max(chunkMin(c), c.paramI("chunkMaxBytes", 65536));
        }

        @Override
        public void start(Ctx c) {
            long target = (long) (targetMiB(c) * 1024.0 * 1024.0);
            pacing = new Pacing(c, target, chunkMin(c), chunkMax(c));
            retained = 0L;
            chunks = 0L;
        }

        protected final void pump(Ctx c) {
            if (pacing == null) {
                return;
            }
            long elapsed = pacing.activateMs();
            int n = pacing.nextChunk(elapsed);
            if (n > 0) {
                byte[] payload = new byte[n];
                payload[0] = (byte) (chunks + 1L);
                payload[n - 1] = (byte) (chunks >>> 8);
                accept(payload);
                retained += n;
                chunks++;
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of(
                        "retainedBytes", retained,
                        "chunks", chunks,
                        "entries", entries(),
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

    // ------------------------------------------------------------------ onRequest-driven

    public static final class ArrayListRetention extends PacedLeak {
        private final ArrayList<byte[]> list = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            list.add(payload);
        }

        @Override
        protected void clearAll() {
            list.clear();
        }

        @Override
        protected long entries() {
            return list.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class HashMapRetention extends PacedLeak {
        private final HashMap<String, byte[]> map = new HashMap<>();

        @Override
        protected void accept(byte[] payload) {
            map.put("k" + chunks, payload);
        }

        @Override
        protected void clearAll() {
            map.clear();
        }

        @Override
        protected long entries() {
            return map.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class LinkedHashMapRetention extends PacedLeak {
        private final LinkedHashMap<String, byte[]> map = new LinkedHashMap<>();

        @Override
        protected void accept(byte[] payload) {
            map.put("k" + chunks, payload);
        }

        @Override
        protected void clearAll() {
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

    public static final class ConcurrentHashMapRetention extends PacedLeak {
        private final ConcurrentHashMap<String, byte[]> map = new ConcurrentHashMap<>();

        @Override
        protected void accept(byte[] payload) {
            map.put("k" + chunks, payload);
        }

        @Override
        protected void clearAll() {
            map.clear();
        }

        @Override
        protected long entries() {
            return map.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class ArrayDequeRetention extends PacedLeak {
        private final ArrayDeque<byte[]> deque = new ArrayDeque<>();

        @Override
        protected void accept(byte[] payload) {
            deque.addLast(payload);
        }

        @Override
        protected void clearAll() {
            deque.clear();
        }

        @Override
        protected long entries() {
            return deque.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class LinkedListRetention extends PacedLeak {
        private final LinkedList<byte[]> list = new LinkedList<>();

        @Override
        protected void accept(byte[] payload) {
            list.addLast(payload);
        }

        @Override
        protected void clearAll() {
            list.clear();
        }

        @Override
        protected long entries() {
            return list.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class TreeMapRetention extends PacedLeak {
        private final TreeMap<Long, byte[]> map = new TreeMap<>();

        @Override
        protected void accept(byte[] payload) {
            map.put(chunks, payload);
        }

        @Override
        protected void clearAll() {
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

    public static final class GraphNodeRetention extends PacedLeak {
        private static final class Node {
            final byte[] payload;
            Node parent;
            Node child;

            Node(byte[] payload, Node parent) {
                this.payload = payload;
                this.parent = parent;
            }
        }

        private final ArrayList<Node> nodes = new ArrayList<>();
        private Node last;

        @Override
        protected void accept(byte[] payload) {
            Node n = new Node(payload, last);
            if (last != null) {
                last.child = n;
            }
            last = n;
            nodes.add(n);
        }

        @Override
        protected void clearAll() {
            nodes.clear();
            last = null;
        }

        @Override
        protected long entries() {
            return nodes.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class VersionHistoryRetention extends PacedLeak {
        private static final class Version {
            final long id;
            final long createdAtMs;
            final byte[] snapshot;

            Version(long id, long createdAtMs, byte[] snapshot) {
                this.id = id;
                this.createdAtMs = createdAtMs;
                this.snapshot = snapshot;
            }
        }

        private final ArrayList<Version> versions = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            versions.add(new Version(chunks, System.currentTimeMillis(), payload));
        }

        @Override
        protected void clearAll() {
            versions.clear();
        }

        @Override
        protected long entries() {
            return versions.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class SessionMapRetention extends PacedLeak {
        private final HashMap<String, HashMap<String, byte[]>> sessions = new HashMap<>();
        private HashMap<String, byte[]> current;
        private int inSession;

        @Override
        protected void accept(byte[] payload) {
            if (current == null || inSession >= 64) {
                current = new HashMap<>();
                sessions.put("s" + chunks, current);
                inSession = 0;
            }
            current.put("a" + chunks, payload);
            inSession++;
        }

        @Override
        protected void clearAll() {
            sessions.clear();
            current = null;
            inSession = 0;
        }

        @Override
        protected long entries() {
            return sessions.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class ByteArrayOutputStreamGrowth extends PacedLeak {
        private static final int CHUNK_BYTES = 65536;
        private final ArrayList<ByteArrayOutputStream> streams = new ArrayList<>();
        private ByteArrayOutputStream current;
        private int inChunk;

        @Override
        protected void accept(byte[] payload) {
            int off = 0;
            while (off < payload.length) {
                if (current == null || inChunk >= CHUNK_BYTES) {
                    current = new ByteArrayOutputStream(CHUNK_BYTES);
                    streams.add(current);
                    inChunk = 0;
                }
                int k = Math.min(payload.length - off, CHUNK_BYTES - inChunk);
                current.write(payload, off, k);
                off += k;
                inChunk += k;
            }
        }

        @Override
        protected void clearAll() {
            streams.clear();
            current = null;
            inChunk = 0;
        }

        @Override
        protected long entries() {
            return streams.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class StringBuilderRetention extends PacedLeak {
        private static final int CHUNK_CHARS = 65536;
        private final ArrayList<StringBuilder> builders = new ArrayList<>();
        private StringBuilder sb;
        private int inChunk;
        private char[] template;

        @Override
        public void start(Ctx c) {
            super.start(c);
            template = new char[4096];
            for (int i = 0; i < template.length; i++) {
                template[i] = 'x';
            }
        }

        @Override
        protected void accept(byte[] payload) {
            int rem = payload.length;
            while (rem > 0) {
                if (sb == null || inChunk >= CHUNK_CHARS) {
                    sb = new StringBuilder(CHUNK_CHARS + 16);
                    builders.add(sb);
                    inChunk = 0;
                }
                int k = Math.min(rem, Math.min(template.length, CHUNK_CHARS - inChunk));
                sb.append(template, 0, k);
                rem -= k;
                inChunk += k;
            }
        }

        @Override
        protected void clearAll() {
            builders.clear();
            sb = null;
            inChunk = 0;
        }

        @Override
        protected long entries() {
            return builders.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class EventLogListRetention extends PacedLeak {
        private static final class Event {
            final long id;
            final long tsMs;
            final byte[] data;

            Event(long id, byte[] data) {
                this.id = id;
                this.tsMs = System.currentTimeMillis();
                this.data = data;
            }
        }

        private final ArrayList<Event> events = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            events.add(new Event(chunks, payload));
        }

        @Override
        protected void clearAll() {
            events.clear();
        }

        @Override
        protected long entries() {
            return events.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class ListenerRegistryRetention extends PacedLeak {
        private final ArrayList<Runnable> listeners = new ArrayList<>();

        @Override
        protected void accept(final byte[] payload) {
            listeners.add(() -> Mechanism.hold(payload));
        }

        @Override
        protected void clearAll() {
            listeners.clear();
        }

        @Override
        protected long entries() {
            return listeners.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class ResultSetListRetention extends PacedLeak {
        private final ArrayList<byte[][]> batches = new ArrayList<>();
        private byte[][] current = new byte[8][];
        private int inBatch;

        @Override
        protected void accept(byte[] payload) {
            current[inBatch++] = payload;
            if (inBatch == 8) {
                batches.add(current);
                current = new byte[8][];
                inBatch = 0;
            }
        }

        @Override
        protected void clearAll() {
            batches.clear();
            current = new byte[8][];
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

    public static final class ThreadLocalListRetention extends PacedLeak {
        private final ThreadLocal<ArrayList<byte[]>> tl = ThreadLocal.withInitial(ArrayList::new);

        @Override
        protected void accept(byte[] payload) {
            tl.get().add(payload);
        }

        @Override
        protected void clearAll() {
            tl.remove();
        }

        @Override
        protected long entries() {
            return chunks;
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class WeakHashMapMisuseRetention extends PacedLeak {
        private final WeakHashMap<Object, byte[]> map = new WeakHashMap<>();
        private final ArrayList<Object> strongKeys = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            Object key = new Object();
            strongKeys.add(key);
            map.put(key, payload);
        }

        @Override
        protected void clearAll() {
            map.clear();
            strongKeys.clear();
        }

        @Override
        protected long entries() {
            return map.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class PropertiesRetention extends PacedLeak {
        private final Properties props = new Properties();

        @Override
        protected void accept(byte[] payload) {
            props.setProperty("k" + chunks, "v".repeat(payload.length));
        }

        @Override
        protected void clearAll() {
            props.clear();
        }

        @Override
        protected long entries() {
            return props.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class InternerPoolRetention extends PacedLeak {
        private final ConcurrentHashMap<String, String> pool = new ConcurrentHashMap<>();

        @Override
        protected void accept(byte[] payload) {
            String s = "i" + chunks + ":" + "x".repeat(Math.max(0, payload.length - 8));
            pool.put(s, s);
        }

        @Override
        protected void clearAll() {
            pool.clear();
        }

        @Override
        protected long entries() {
            return pool.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class SubListViewRetention extends PacedLeak {
        private final ArrayList<byte[]> all = new ArrayList<>();
        private final ArrayList<java.util.List<byte[]>> views = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            all.add(payload);
            int n = all.size();
            views.add(all.subList(Math.max(0, n - 1), n));
        }

        @Override
        protected void clearAll() {
            views.clear();
            all.clear();
        }

        @Override
        protected long entries() {
            return views.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class ChunkedBufferPoolLeak extends PacedLeak {
        private static final class Pooled {
            final byte[] buf;
            boolean inUse = true;

            Pooled(byte[] buf) {
                this.buf = buf;
            }
        }

        private final ArrayDeque<Pooled> checkedOut = new ArrayDeque<>();

        @Override
        protected void accept(byte[] payload) {
            checkedOut.addLast(new Pooled(payload));
        }

        @Override
        protected void clearAll() {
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

    public static final class SoftRefStrongBackedRetention extends PacedLeak {
        private final ArrayList<java.lang.ref.SoftReference<byte[]>> soft = new ArrayList<>();
        private final ArrayList<byte[]> strong = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            soft.add(new java.lang.ref.SoftReference<>(payload));
            strong.add(payload);
        }

        @Override
        protected void clearAll() {
            soft.clear();
            strong.clear();
        }

        @Override
        protected long entries() {
            return soft.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class ObjectGraphTreeRetention extends PacedLeak {
        private static final class TreeNode {
            final byte[] payload;
            final ArrayList<TreeNode> children = new ArrayList<>(4);
            TreeNode parent;

            TreeNode(byte[] payload) {
                this.payload = payload;
            }
        }

        private final ArrayList<TreeNode> roots = new ArrayList<>();
        private TreeNode last;
        private long nodes;

        @Override
        protected void accept(byte[] payload) {
            TreeNode n = new TreeNode(payload);
            nodes++;
            if (last == null || nodes % 3L == 0L) {
                roots.add(n);
            } else {
                last.children.add(n);
                n.parent = last;
            }
            last = n;
        }

        @Override
        protected void clearAll() {
            roots.clear();
            last = null;
        }

        @Override
        protected long entries() {
            return nodes;
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class ByteBufferHeapCacheLeak extends PacedLeak {
        private final HashMap<Long, ByteBuffer> cache = new HashMap<>();

        @Override
        protected void accept(byte[] payload) {
            cache.put(chunks, ByteBuffer.wrap(payload));
        }

        @Override
        protected void clearAll() {
            cache.clear();
        }

        @Override
        protected long entries() {
            return cache.size();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }

    public static final class StaticAccumulatorRetention extends PacedLeak {
        private static final ArrayList<byte[]> STATIC = new ArrayList<>();

        @Override
        protected void accept(byte[] payload) {
            STATIC.add(payload);
        }

        @Override
        protected void clearAll() {
            STATIC.clear();
        }

        @Override
        protected long entries() {
            return STATIC.size();
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                pump(c);
            }
        }
    }
}
