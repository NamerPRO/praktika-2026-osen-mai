package apps.controlling_stake;

import java.lang.ref.Reference;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.nio.ByteBuffer;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.BitSet;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicLong;
import java.util.regex.Pattern;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Heap-only mechanisms for the post-calibration control package.
 *
 * <p>Kinds 1..25 deliberately use different retention graphs/containers.
 * Kinds 26..50 have explicit upper bounds, expiry, replacement, flushing, or
 * reuse. No kind changes the detector or its observation window.</p>
 */
final class CSMechanism implements Mechanism {
    private final int kind;
    private final List<Object> roots = new ArrayList<>();
    private final Map<Object, Object> map = new HashMap<>();
    private final NavigableMap<Long, Object> ordered = new TreeMap<>();
    private final Set<Object> set = new HashSet<>();
    private final IdentityHashMap<Object, Object> identities = new IdentityHashMap<>();
    private final Queue<Object> queue = new ArrayDeque<>();
    private final ReferenceQueue<byte[]> reclaimed = new ReferenceQueue<>();
    private final AtomicLong ids = new AtomicLong();
    private long startedAt;
    private long scenarioStartMs = -1;
    private long requests;
    private long released;
    private long checksum;
    private byte[] workspace;
    private LinkedHashMap<Object, Object> bounded;
    private LinkedHashMap<Object, Object> secondEpoch;
    private long epoch = -1;
    private long lastFlush;
    private long retainedEstimate;

    CSMechanism(int kind) {
        this.kind = kind;
    }

    @Override
    public synchronized void start(Ctx c) {
        startedAt = System.nanoTime();
        lastFlush = System.currentTimeMillis();
        workspace = new byte[Math.max(1024, c.paramI("payloadBytes", 2048))];
        bounded = new LinkedHashMap<>(128, 0.75f, false);
        secondEpoch = new LinkedHashMap<>(128, 0.75f, false);
    }

    @Override
    public synchronized void onRequest(Ctx c) {
        requests++;
        long now = c.now();
        if (scenarioStartMs < 0) {
            scenarioStartMs = now;
            lastFlush = now;
        }
        long id = ids.incrementAndGet();
        int bytes = Math.max(64, c.paramI("payloadBytes", 2048));
        byte[] payload = payload(bytes, id);

        if (kind <= 25) {
            retainLeak(id, payload);
        } else {
            retainBounded(c, id, payload, bytes, now);
        }
        checksum += payload[0] + id;
    }

    private void retainLeak(long id, byte[] payload) {
        switch (kind) {
            case 1: { // prior configuration snapshots remain reachable through version roots
                VersionNode old = roots.isEmpty() ? null : (VersionNode) roots.get(roots.size() - 1);
                VersionNode current = new VersionNode(id, payload, old);
                roots.add(current);
                break;
            }
            case 2: // structured decode failures retained for diagnostics
                roots.add(new FailureEnvelope(new IllegalArgumentException("decode-" + id), payload, id));
                break;
            case 3: { // incomplete asynchronous stage and its completion closure
                CompletableFuture<Object> future = new CompletableFuture<>();
                future.whenComplete((v, error) -> checksum += payload.length);
                map.put(id, future);
                break;
            }
            case 4: // schema reflection descriptors keyed by never-reused tenant/version
                map.put("schema:" + id, new SchemaDescriptor(id, payload,
                        new String[] {"id", "revision", "attributes", "extensions"}));
                break;
            case 5: // ad-hoc query plans in insertion-ordered optimizer cache
                bounded.put("sql/" + id, new QueryPlan(id, payload, new int[] {1, 7, 13, 31}));
                break;
            case 6: // identity-based request memo retains otherwise unreachable request keys
                identities.put(new RequestIdentity(id), new IdentityValue(payload, id));
                break;
            case 7: // uncommitted append-only segment catalog
                ordered.put(id, new Segment(id, payload, "partition-" + (id % 19)));
                break;
            case 8: // per-locale translation fragments with unique external locale keys
                map.put("locale-" + id, new LocaleBundle(payload, id, Map.of("title", "t" + id)));
                break;
            case 9: // decoded image pyramid levels stay linked from catalog root
                roots.add(new ImagePyramid(new ImageTile(payload, id), payload, id));
                break;
            case 10: // graph index stores both leaf and parent paths after request completion
                GraphNode parent = new GraphNode(id, null, payload);
                GraphNode leaf = new GraphNode(id + 1, parent, payload);
                parent.child = leaf;
                map.put(id, parent);
                break;
            case 11: // parsed protocol frames held in an unbounded consumer backlog
                queue.add(new ProtocolFrame(id, ByteBuffer.wrap(payload), new long[] {id, id ^ 0x55aaL}));
                break;
            case 12: // routing snapshots are retained per generated route/version
                roots.add(new RouteSnapshot(id, payload, List.of("/v" + id, "/fallback/" + id)));
                break;
            case 13: // application-owned compiled expression catalog
                String regex = "field_" + id + "_[A-Z]{1," + (1 + (id % 4)) + "}";
                map.put(regex, new CompiledRule(Pattern.compile(regex), payload, id));
                break;
            case 14: // per-customer column vectors never compacted after window close
                ordered.put(id, new ColumnVector(id, payload, new double[] {id, id * 0.5, id * 0.25}));
                break;
            case 15: // audit event chain roots are never checkpointed
                AuditEvent event = new AuditEvent(id, payload);
                if (!roots.isEmpty()) {
                    event.previous = roots.get(roots.size() - 1);
                }
                roots.add(event);
                break;
            case 16: // completion callbacks remain registered on an unresolved publisher
                Runnable callback = () -> checksum += payload.length;
                roots.add(new CallbackRegistration(id, callback, payload));
                break;
            case 17: // retained hash fingerprints and payload snapshots
                BitSet fingerprint = new BitSet(payload.length * 8);
                for (int i = 0; i < payload.length; i += 32) {
                    fingerprint.set((payload[i] & 0xff) + i * 8);
                }
                map.put("fp-" + id, new Fingerprint(fingerprint, payload, id));
                break;
            case 18: // hierarchy of external key spaces with no tenant retirement
                String tenant = "tenant-" + id;
                Map<String, Object> attributes = new HashMap<>();
                attributes.put("buffer", payload);
                attributes.put("created", id);
                map.put(tenant, attributes);
                break;
            case 19: // tokenized document fragments remain in a sorted index
                ordered.put(id, new DocumentFragment(id, payload, List.of(id, id + 2, id + 5)));
                break;
            case 20: // exception snapshots keep stack traces and request context
                roots.add(new ErrorSnapshot(id, new RuntimeException("validation-" + id), payload));
                break;
            case 21: // parser AST roots include cross-linked node tables
                AstNode root = new AstNode(id, payload);
                root.children.add(new AstNode(id + 1, payload));
                root.children.add(new AstNode(id + 2, payload));
                root.children.get(0).parent = root;
                root.children.get(1).parent = root;
                roots.add(root);
                break;
            case 22: // outbound frames are exposed through heap ByteBuffer slices
                ByteBuffer view = ByteBuffer.wrap(payload).asReadOnlyBuffer();
                map.put(id, new OutboundFrame(id, view, payload));
                break;
            case 23: // generated serializer metadata and field ordinals accumulate
                map.put(id, new SerializerPlan(id, payload,
                        new int[] {payload.length, payload.length / 2, payload.length / 4}));
                break;
            case 24: // consumer acknowledgements missing: per-message state remains in backlog
                queue.add(new DeliveryState(id, payload, new byte[][] {
                        payload, payload.clone(), payload.clone()
                }));
                break;
            case 25: // content-addressed blobs plus independent index references
                String key = Integer.toHexString(Objects.hash(id, payload[0], payload.length)) + "-" + id;
                map.put(key, payload);
                roots.add(new BlobReference(key, payload, id));
                break;
            default:
                roots.add(payload);
        }
        retainedEstimate += payload.length;
    }

    private void retainBounded(Ctx c, long id, byte[] payload, int bytes, long now) {
        int capItems = Math.max(1, c.paramI("capacityItems", 16_000));
        long currentEpoch = (now - scenarioStartMs)
                / (Math.max(1, c.paramI("windowSec", 300)) * 1000L);

        switch (kind) {
            case 26: // size-bounded template LRU
                bounded.put("template-" + (id % capItems), new CacheValue(payload, id));
                trim(bounded, capItems);
                break;
            case 27: // rolling histogram buckets, rotate two epochs
                rotate(currentEpoch, capItems);
                bounded.put(id, new CacheValue(payload, id));
                trim(bounded, capItems);
                break;
            case 28: // two-generation immutable snapshots; replacement drops old roots
                if (epoch != currentEpoch) {
                    secondEpoch.clear();
                    secondEpoch.putAll(bounded);
                    bounded.clear();
                    epoch = currentEpoch;
                }
                bounded.put(id, new CacheValue(payload, id));
                trim(bounded, capItems / 2 + 1);
                trim(secondEpoch, capItems / 2);
                break;
            case 29: // TTL query plans removed on expiry
                bounded.put(id, new ExpiringValue(payload,
                        now + Math.max(1, c.paramI("retentionWindowSec", 1800)) * 1000L));
                expire(bounded, now);
                trim(bounded, capItems);
                break;
            case 30: // fixed-capacity object pool; every third checkout returns an item
                if (bounded.size() < capItems) {
                    bounded.put(id, new CacheValue(payload, id));
                }
                if (id % 3 == 0 && !bounded.isEmpty()) {
                    removeOldest(bounded);
                    released++;
                }
                break;
            case 31: // two banked work tables switch at a checkpoint boundary
                if (epoch != currentEpoch) {
                    bounded.clear();
                    epoch = currentEpoch;
                }
                bounded.put(id, new CacheValue(payload, id));
                trim(bounded, capItems);
                break;
            case 32: // live topic state overwrites its previous sample; finite cardinality
                int topic = (int) (id % Math.max(1, Math.min(256, capItems)));
                map.put("topic-" + topic, new TopicSample(payload, now, topic));
                break;
            case 33: // producer-side aggregation batch flushes and discards serialized parts
                queue.add(new CacheValue(payload, id));
                if (queue.size() >= Math.max(8, c.paramI("flushAfterItems", capItems * 4))
                        || now - lastFlush > Math.max(1, c.paramI("flushIntervalSec", c.paramI("windowSec", 300))) * 1000L) {
                    released += queue.size();
                    queue.clear();
                    lastFlush = now;
                }
                break;
            case 34: // per-tenant adaptive plans with bounded tenant cardinality
                bounded.put("tenant-" + (id % capItems), new QueryPlan(id, payload, new int[] {1, 2, 4}));
                trim(bounded, capItems);
                break;
            case 35: // sparse dedup table reset per epoch
                if (epoch != currentEpoch) {
                    set.clear();
                    epoch = currentEpoch;
                }
                if (set.size() < capItems) {
                    set.add(new DedupToken(id, payload[0], payload));
                }
                break;
            case 36: // three reusable generation buffers, no unbounded append
                workspace = payload;
                if (id % 3 == 0) {
                    checksum += workspace.length;
                }
                break;
            case 37: // a history of only the latest two checkpoint generations
                if (epoch != currentEpoch) {
                    if (currentEpoch % 2 == 0) {
                        secondEpoch.clear();
                    } else {
                        bounded.clear();
                    }
                    epoch = currentEpoch;
                }
                (currentEpoch % 2 == 0 ? bounded : secondEpoch).put(id, new CacheValue(payload, id));
                trim(bounded, capItems / 2 + 1);
                trim(secondEpoch, capItems / 2 + 1);
                break;
            case 38: // sampled bounded diagnostic ring, drops oldest on capacity
                queue.add(new ErrorSnapshot(id, new IllegalStateException("sample-" + id), payload));
                while (queue.size() > capItems) {
                    queue.poll();
                    released++;
                }
                break;
            case 39: // weak canonical values; clear dead wrappers from ReferenceQueue
                drainReferences();
                if (roots.size() < capItems) {
                    roots.add(new WeakReference<>(payload, reclaimed));
                }
                break;
            case 40: // cardinality-limited finite metric series
                map.put("metric-" + (id % Math.max(1, Math.min(128, capItems))),
                        new TopicSample(payload, now, (int) id));
                break;
            case 41: // request scratch arena is reused and its old contents are overwritten
                if (workspace.length != bytes) {
                    workspace = new byte[bytes];
                }
                System.arraycopy(payload, 0, workspace, 0, Math.min(payload.length, workspace.length));
                break;
            case 42: // report materialization is coalesced by one of a fixed set of report IDs
                map.put("report-" + (id % Math.max(1, Math.min(64, capItems))),
                        new ReportSnapshot(payload, now));
                break;
            case 43: // cyclic epoch key table cleared every checkpoint
                if (epoch != currentEpoch) {
                    map.clear();
                    epoch = currentEpoch;
                }
                map.put(id % capItems, new CacheValue(payload, id));
                trim(map, capItems);
                break;
            case 44: // read-ahead queue is drained more quickly than it is produced
                queue.add(new CacheValue(payload, id));
                queue.add(new CacheValue(payload.clone(), id ^ 1));
                if (id % 2 == 0 && !queue.isEmpty()) {
                    queue.poll();
                    released++;
                }
                while (queue.size() > capItems) {
                    queue.poll();
                    released++;
                }
                break;
            case 45: // bounded decoded tile cache with simple least-recent eviction
                bounded.put("tile-" + (id % (capItems * 2L)), new CacheValue(payload, id));
                trim(bounded, capItems);
                break;
            case 46: // scheduled refresh replaces current state and retains a single prior version
                if (epoch != currentEpoch) {
                    secondEpoch.clear();
                    secondEpoch.putAll(bounded);
                    bounded.clear();
                    epoch = currentEpoch;
                }
                bounded.put(id, new CacheValue(payload, id));
                trim(bounded, capItems / 2 + 1);
                trim(secondEpoch, capItems / 2);
                break;
            case 47: // exact-size fixed histogram: only counters survive, not raw events
                int bin = Math.floorMod(payload[0], 64);
                map.put(bin, Long.valueOf(((Number) map.getOrDefault(bin, 0L)).longValue() + 1));
                break;
            case 48: // bounded async retry buffer is drained in batches
                queue.add(new CacheValue(payload, id));
                queue.add(new CacheValue(payload.clone(), id ^ 1));
                if (id % 4 == 0) {
                    int n = Math.min(4, queue.size());
                    for (int i = 0; i < n; i++) queue.poll();
                    released += n;
                }
                while (queue.size() > capItems) {
                    queue.poll();
                    released++;
                }
                break;
            case 49: // current schema graph is rebuilt by replacement, retaining just two versions
                if (epoch != currentEpoch) {
                    secondEpoch.clear();
                    secondEpoch.putAll(bounded);
                    bounded.clear();
                    epoch = currentEpoch;
                }
                bounded.put("schema-" + id, new SchemaDescriptor(id, payload, new String[] {"id", "v"}));
                trim(bounded, capItems / 2 + 1);
                trim(secondEpoch, capItems / 2);
                break;
            case 50: // rolling audit index: fixed windows, aged rows are retired in step()
                ordered.put(now * 1_000_000L + id % 1_000_000L, new AuditEvent(id, payload));
                while (ordered.size() > capItems) {
                    ordered.pollFirstEntry();
                    released++;
                }
                break;
            default:
                workspace = payload;
        }
        retainedEstimate = estimateLiveBytes(bytes);
    }

    private void rotate(long currentEpoch, int capItems) {
        if (epoch != currentEpoch) {
            secondEpoch.clear();
            secondEpoch.putAll(bounded);
            bounded.clear();
            epoch = currentEpoch;
        }
        trim(secondEpoch, capItems / 2 + 1);
    }

    private void expire(LinkedHashMap<Object, Object> values, long now) {
        values.entrySet().removeIf(entry ->
                entry.getValue() instanceof ExpiringValue
                        && ((ExpiringValue) entry.getValue()).expiresAt < now);
    }

    private void drainReferences() {
        Reference<? extends byte[]> reference;
        while ((reference = reclaimed.poll()) != null) {
            roots.remove(reference);
            released++;
        }
    }

    private static void trim(Map<Object, Object> values, int max) {
        while (values.size() > Math.max(1, max)) {
            removeOldest(values);
        }
    }

    private static void removeOldest(Map<Object, Object> values) {
        Object first = values.keySet().iterator().next();
        values.remove(first);
    }

    private long estimateLiveBytes(int payloadBytes) {
        long collections = roots.size() + map.size() + ordered.size() + set.size()
                + identities.size() + queue.size() + bounded.size() + secondEpoch.size();
        return collections * (payloadBytes + 96L) + (workspace == null ? 0 : workspace.length);
    }

    private static byte[] payload(int size, long seed) {
        byte[] value = new byte[size];
        value[0] = (byte) seed;
        value[size - 1] = (byte) (seed >>> 8);
        for (int i = 4096; i < size; i += 4096) {
            value[i] = (byte) (seed + i);
        }
        return value;
    }

    @Override
    public synchronized void step(Ctx c) {
        long now = c.now();
        switch (kind) {
            case 27:
            case 28:
            case 31:
            case 37:
            case 43:
            case 46:
            case 49: {
                if (scenarioStartMs < 0) {
                    break;
                }
                long e = (now - scenarioStartMs)
                        / (Math.max(1, c.paramI("windowSec", 300)) * 1000L);
                if (epoch < 0) {
                    epoch = e;
                } else if (e != epoch && (kind == 27 || kind == 28 || kind == 31
                        || kind == 37 || kind == 43 || kind == 46 || kind == 49)) {
                    epoch = e;
                    if (kind == 31 || kind == 43) {
                        map.clear();
                        bounded.clear();
                    } else {
                        secondEpoch.clear();
                        secondEpoch.putAll(bounded);
                        bounded.clear();
                    }
                }
                break;
            }
            case 29:
                expire(bounded, now);
                break;
            case 33:
                if (scenarioStartMs >= 0 && now - lastFlush >= Math.max(1,
                        c.paramI("flushIntervalSec", c.paramI("windowSec", 300))) * 1000L) {
                    released += queue.size();
                    queue.clear();
                    lastFlush = now;
                }
                break;
            case 39:
                drainReferences();
                if (roots.size() > c.paramI("capacityItems", 16_000)) {
                    roots.subList(0, roots.size() - c.paramI("capacityItems", 16_000)).clear();
                }
                break;
            case 50:
                long cutoff = (now - Math.max(1, c.paramI("windowSec", 300)) * 1000L) * 1_000_000L;
                while (!ordered.isEmpty() && ordered.firstKey() < cutoff) {
                    ordered.pollFirstEntry();
                    released++;
                }
                break;
            default:
                break;
        }
    }

    @Override
    public synchronized Map<String, Object> stats() {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("kind", kind);
        result.put("requests", requests);
        result.put("roots", roots.size());
        result.put("mapEntries", map.size() + bounded.size() + secondEpoch.size());
        result.put("orderedEntries", ordered.size());
        result.put("queueDepth", queue.size());
        result.put("released", released);
        result.put("estimatedLiveBytes", retainedEstimate);
        result.put("checksum", checksum);
        result.put("runningSec", Math.max(0, (System.nanoTime() - startedAt) / 1_000_000_000L));
        return result;
    }

    private static final class VersionNode {
        final long id;
        final byte[] value;
        final VersionNode previous;
        VersionNode(long id, byte[] value, VersionNode previous) {
            this.id = id; this.value = value; this.previous = previous;
        }
    }
    private static final class FailureEnvelope {
        final Throwable failure; final byte[] request; final long id;
        FailureEnvelope(Throwable failure, byte[] request, long id) {
            this.failure = failure; this.request = request; this.id = id;
        }
    }
    private static final class SchemaDescriptor {
        final long id; final byte[] sample; final String[] fields;
        SchemaDescriptor(long id, byte[] sample, String[] fields) {
            this.id = id; this.sample = sample; this.fields = fields;
        }
    }
    private static final class QueryPlan {
        final long id; final byte[] literal; final int[] opcodes;
        QueryPlan(long id, byte[] literal, int[] opcodes) {
            this.id = id; this.literal = literal; this.opcodes = opcodes;
        }
    }
    private static final class RequestIdentity {
        final long id;
        RequestIdentity(long id) { this.id = id; }
    }
    private static final class IdentityValue {
        final byte[] value; final long id;
        IdentityValue(byte[] value, long id) { this.value = value; this.id = id; }
    }
    private static final class Segment {
        final long id; final byte[] data; final String partition;
        Segment(long id, byte[] data, String partition) {
            this.id = id; this.data = data; this.partition = partition;
        }
    }
    private static final class LocaleBundle {
        final byte[] data; final long id; final Map<String, String> labels;
        LocaleBundle(byte[] data, long id, Map<String, String> labels) {
            this.data = data; this.id = id; this.labels = labels;
        }
    }
    private static final class ImageTile {
        final byte[] pixels; final long id;
        ImageTile(byte[] pixels, long id) { this.pixels = pixels; this.id = id; }
    }
    private static final class ImagePyramid {
        final ImageTile tile; final byte[] index; final long id;
        ImagePyramid(ImageTile tile, byte[] index, long id) {
            this.tile = tile; this.index = index; this.id = id;
        }
    }
    private static final class GraphNode {
        final long id; final GraphNode parent; final byte[] value; GraphNode child;
        GraphNode(long id, GraphNode parent, byte[] value) {
            this.id = id; this.parent = parent; this.value = value;
        }
    }
    private static final class ProtocolFrame {
        final long id; final ByteBuffer body; final long[] offsets;
        ProtocolFrame(long id, ByteBuffer body, long[] offsets) {
            this.id = id; this.body = body; this.offsets = offsets;
        }
    }
    private static final class RouteSnapshot {
        final long id; final byte[] compiled; final List<String> routes;
        RouteSnapshot(long id, byte[] compiled, List<String> routes) {
            this.id = id; this.compiled = compiled; this.routes = routes;
        }
    }
    private static final class CompiledRule {
        final Pattern pattern; final byte[] automaton; final long id;
        CompiledRule(Pattern pattern, byte[] automaton, long id) {
            this.pattern = pattern; this.automaton = automaton; this.id = id;
        }
    }
    private static final class ColumnVector {
        final long id; final byte[] bytes; final double[] columns;
        ColumnVector(long id, byte[] bytes, double[] columns) {
            this.id = id; this.bytes = bytes; this.columns = columns;
        }
    }
    private static final class AuditEvent {
        final long id; final byte[] event; Object previous;
        AuditEvent(long id, byte[] event) { this.id = id; this.event = event; }
    }
    private static final class CallbackRegistration {
        final long id; final Runnable callback; final byte[] owner;
        CallbackRegistration(long id, Runnable callback, byte[] owner) {
            this.id = id; this.callback = callback; this.owner = owner;
        }
    }
    private static final class Fingerprint {
        final BitSet bits; final byte[] source; final long id;
        Fingerprint(BitSet bits, byte[] source, long id) {
            this.bits = bits; this.source = source; this.id = id;
        }
    }
    private static final class DocumentFragment {
        final long id; final byte[] tokens; final List<Long> offsets;
        DocumentFragment(long id, byte[] tokens, List<Long> offsets) {
            this.id = id; this.tokens = tokens; this.offsets = offsets;
        }
    }
    private static final class ErrorSnapshot {
        final long id; final Throwable exception; final byte[] context;
        ErrorSnapshot(long id, Throwable exception, byte[] context) {
            this.id = id; this.exception = exception; this.context = context;
        }
    }
    private static final class AstNode {
        final long id; final byte[] source; final List<AstNode> children = new ArrayList<>();
        AstNode parent;
        AstNode(long id, byte[] source) { this.id = id; this.source = source; }
    }
    private static final class OutboundFrame {
        final long id; final ByteBuffer buffer; final byte[] owner;
        OutboundFrame(long id, ByteBuffer buffer, byte[] owner) {
            this.id = id; this.buffer = buffer; this.owner = owner;
        }
    }
    private static final class SerializerPlan {
        final long id; final byte[] sample; final int[] ordinals;
        SerializerPlan(long id, byte[] sample, int[] ordinals) {
            this.id = id; this.sample = sample; this.ordinals = ordinals;
        }
    }
    private static final class DeliveryState {
        final long id; final byte[] body; final byte[][] retries;
        DeliveryState(long id, byte[] body, byte[][] retries) {
            this.id = id; this.body = body; this.retries = retries;
        }
    }
    private static final class BlobReference {
        final String key; final byte[] value; final long id;
        BlobReference(String key, byte[] value, long id) {
            this.key = key; this.value = value; this.id = id;
        }
    }
    private static final class CacheValue {
        final byte[] value; final long created;
        CacheValue(byte[] value, long created) { this.value = value; this.created = created; }
    }
    private static final class ExpiringValue {
        final byte[] value; final long expiresAt;
        ExpiringValue(byte[] value, long expiresAt) { this.value = value; this.expiresAt = expiresAt; }
    }
    private static final class TopicSample {
        final byte[] payload; final long timestamp; final int topic;
        TopicSample(byte[] payload, long timestamp, int topic) {
            this.payload = payload; this.timestamp = timestamp; this.topic = topic;
        }
    }
    private static final class DedupToken {
        final long id; final int hash; final byte[] payload;
        DedupToken(long id, int hash, byte[] payload) { this.id = id; this.hash = hash; this.payload = payload; }
        @Override public int hashCode() { return Long.hashCode(id) * 31 + hash; }
        @Override public boolean equals(Object other) {
            return other instanceof DedupToken && ((DedupToken) other).id == id;
        }
    }
    private static final class ReportSnapshot {
        final byte[] content; final long created;
        ReportSnapshot(byte[] content, long created) { this.content = content; this.created = created; }
    }
}
