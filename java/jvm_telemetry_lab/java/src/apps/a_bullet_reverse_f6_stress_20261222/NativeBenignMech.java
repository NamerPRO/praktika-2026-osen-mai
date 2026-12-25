package apps.a_bullet_reverse_f6_stress_20261222;

import java.lang.ref.SoftReference;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Bounded off-heap (direct / mapped) buffer pools for benign native scenarios.
 * Buffers are allocated once up to a small fixed budget (<= 4 MiB) and reused;
 * per-request heap churn drives the allocation-rate load. Direct buffers are
 * never churned per request, so no native memory can accumulate.
 */
final class NativeBenignMech implements Mechanism {

    private final int variant;
    private final String tag;
    private boolean init;
    private int churnBytes;
    private int cap;
    private int slotBytes;
    private int idx;
    private long seq;
    private long startNs = -1L;
    private long lastSwapNs;
    private long lastZeroNs;
    private long lastTouchNs;

    private ByteBuffer[] bufs;
    private ByteBuffer[] directBufs;
    private ByteBuffer[] mappedBufs;
    private SoftReference<ByteBuffer>[] soft;
    private TreeMap<Integer, ByteBuffer> tree;
    private FileChannel channel;
    private Path file;

    NativeBenignMech(int variant, String tag) {
        this.variant = variant;
        this.tag = tag;
    }

    private static ByteBuffer direct(int bytes) {
        ByteBuffer b = ByteBuffer.allocateDirect(bytes);
        NativeSupport.touch(b);
        return b;
    }

    private void allocDirectRing(int n, int sz) {
        cap = n;
        slotBytes = sz;
        bufs = new ByteBuffer[n];
        for (int i = 0; i < n; i++) {
            bufs[i] = direct(sz);
        }
    }

    private void allocMappedRing(int n, int sz) {
        cap = n;
        slotBytes = sz;
        file = NativeSupport.newTempFile(tag);
        channel = NativeSupport.openSized(file, (long) n * sz);
        bufs = new ByteBuffer[n];
        for (int i = 0; i < n; i++) {
            ByteBuffer b = NativeSupport.map(channel, (long) i * sz, sz);
            NativeSupport.touch(b);
            bufs[i] = b;
        }
    }

    private void ensureInit(Ctx c) {
        if (init) {
            return;
        }
        init = true;
        churnBytes = Math.max(0, c.paramI("churnBytes", 18000));
        startNs = System.nanoTime();
        lastSwapNs = startNs;
        lastZeroNs = startNs;
        lastTouchNs = startNs;
        switch (variant) {
            case 1:
                allocDirectRing(8, 131072);
                break;
            case 2:
                allocDirectRing(16, 65536);
                break;
            case 3:
                allocDirectRing(12, 262144);
                break;
            case 4:
                allocMappedRing(4, 524288);
                break;
            case 5:
                allocDirectRing(10, 131072);
                break;
            case 6:
                allocDirectRing(32, 32768);
                break;
            case 7:
                allocDirectRing(2, 1048576);
                break;
            case 8:
                cap = 12;
                slotBytes = 262144;
                tree = new TreeMap<>();
                for (int i = 0; i < cap; i++) {
                    tree.put(i, direct(slotBytes));
                }
                break;
            case 9:
                allocDirectRing(1, 2097152);
                break;
            case 10:
                allocMappedRing(4, 262144);
                break;
            case 11:
                allocDirectRing(6, 262144);
                break;
            case 12:
                cap = 6;
                slotBytes = 524288;
                directBufs = new ByteBuffer[3];
                mappedBufs = new ByteBuffer[3];
                for (int i = 0; i < 3; i++) {
                    directBufs[i] = direct(524288);
                }
                file = NativeSupport.newTempFile(tag);
                channel = NativeSupport.openSized(file, 3L * 262144L);
                for (int i = 0; i < 3; i++) {
                    ByteBuffer b = NativeSupport.map(channel, (long) i * 262144L, 262144);
                    NativeSupport.touch(b);
                    mappedBufs[i] = b;
                }
                break;
            case 13:
                cap = 8;
                slotBytes = 131072;
                @SuppressWarnings("unchecked")
                SoftReference<ByteBuffer>[] sr =
                        (SoftReference<ByteBuffer>[]) new SoftReference<?>[cap];
                soft = sr;
                for (int i = 0; i < cap; i++) {
                    soft[i] = new SoftReference<>(direct(slotBytes));
                }
                break;
            case 14:
                allocDirectRing(8, 131072);
                break;
            case 15:
                allocMappedRing(1, 2097152);
                break;
            default:
                throw new IllegalStateException("unknown native benign variant " + variant);
        }
    }

    private static void zeroPages(ByteBuffer b) {
        int len = b.capacity();
        for (int i = 0; i < len; i += 4096) {
            b.put(i, (byte) 0);
        }
    }

    @Override
    public synchronized void onRequest(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        Churn.transientChurn(churnBytes);
        seq++;
        switch (variant) {
            case 4:
            case 10:
            case 15:
                NativeSupport.touchWindow(bufs[idx], seq);
                idx = (idx + 1) % cap;
                break;
            case 8:
                NativeSupport.touchWindow(tree.get(idx), seq);
                idx = (idx + 1) % cap;
                break;
            case 12:
                if (idx < directBufs.length) {
                    NativeSupport.touchWindow(directBufs[idx], seq);
                } else {
                    NativeSupport.touchWindow(mappedBufs[idx - directBufs.length], seq);
                }
                idx = (idx + 1) % cap;
                break;
            case 13: {
                SoftReference<ByteBuffer> ref = soft[idx];
                ByteBuffer b = ref == null ? null : ref.get();
                if (b == null) {
                    b = ByteBuffer.allocateDirect(slotBytes);
                    NativeSupport.touch(b);
                    soft[idx] = new SoftReference<>(b);
                }
                NativeSupport.touchWindow(b, seq);
                idx = (idx + 1) % cap;
                break;
            }
            default:
                NativeSupport.touchWindow(bufs[idx], seq);
                idx = (idx + 1) % cap;
                break;
        }
    }

    @Override
    public synchronized void step(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        long now = System.nanoTime();
        if (variant == 7) {
            if (now - lastSwapNs >= 2_000_000_000L) {
                lastSwapNs = now;
                idx = (idx + 1) % cap;
                NativeSupport.touch(bufs[idx]);
            }
        } else if (variant == 11) {
            if (now - lastZeroNs >= 30_000_000_000L) {
                lastZeroNs = now;
                for (ByteBuffer b : bufs) {
                    zeroPages(b);
                }
            }
        } else if (variant == 14) {
            if (now - lastTouchNs >= 2_000_000_000L) {
                lastTouchNs = now;
                for (ByteBuffer b : bufs) {
                    NativeSupport.touch(b);
                }
            }
        }
    }

    @Override
    public synchronized Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("variant", variant);
        m.put("bounded", true);
        m.put("buffers", cap);
        m.put("slotBytes", slotBytes);
        m.put("churnBytes", churnBytes);
        return m;
    }
}
