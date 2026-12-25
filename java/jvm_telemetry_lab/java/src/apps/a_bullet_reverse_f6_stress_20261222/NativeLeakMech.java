package apps.a_bullet_reverse_f6_stress_20261222;

import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedList;
import java.util.Map;
import java.util.TreeMap;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * Off-heap retention variants for the reverse-F6 corpus: direct ByteBuffers
 * and/or memory-mapped file slices, each page touched, held strongly in a
 * growing container (24..80 MiB total per process, never released). The
 * request path additionally carries a large transient heap churn allocation.
 */
final class NativeLeakMech implements Mechanism {

    private final int variant;
    private final String tag;
    private boolean init;
    private int churnBytes;
    private double baseRps;
    private double meanFactor;
    private long directTarget;
    private long mappedTarget;
    private long totalTarget;
    private long directDone;
    private long mappedDone;
    private long totalDone;
    private long mappedOffset;
    private int chunkBytes;
    private String driver;
    private String schedule;
    private double onsetSec;
    private double bytesPerReq;
    private double acc;
    private long startNs = -1L;
    private long chunksAllocated;
    private int keySeq;
    private int chunkPos;
    private boolean nextDirect = true;

    private ArrayList<ByteBuffer> alist;
    private LinkedList<ByteBuffer> llist;
    private LinkedHashMap<Integer, ByteBuffer> lmap;
    private ArrayDeque<ByteBuffer> adq;
    private TreeMap<Integer, ByteBuffer> tmap;
    private HashMap<Integer, ByteBuffer> hmap;
    private ArrayList<ByteBuffer[]> chunksList;
    private ByteBuffer[] curChunk;
    private Path file;
    private FileChannel channel;

    NativeLeakMech(int variant, String tag) {
        this.variant = variant;
        this.tag = tag;
    }

    private void ensureInit(Ctx c) {
        if (init) {
            return;
        }
        init = true;
        churnBytes = Math.max(0, c.paramI("churnBytes", 30000));
        double directMiB = Math.max(0.0, c.param("directMiB", 30.0));
        double mappedMiB = Math.max(0.0, c.param("mappedMiB", 0.0));
        chunkBytes = Math.max(4096, c.paramI("chunkBytes", 1048576));
        driver = c.paramS("driver", "request");
        schedule = c.paramS("schedule", "linear");
        onsetSec = c.param("onsetSec", 0.0);
        baseRps = Math.max(1.0, c.param("baseRps", 100.0));
        meanFactor = Math.max(0.05, c.param("profileMeanFactor", 1.0));
        directTarget = Math.round(directMiB * 1048576.0);
        mappedTarget = Math.round(mappedMiB * 1048576.0);
        totalTarget = directTarget + mappedTarget;
        startNs = System.nanoTime();
        if ("request".equals(driver)) {
            // Reach the full offheap target by ~1750 s inside the 1800 s window.
            bytesPerReq = totalTarget / (1750.0 * baseRps * meanFactor);
        }
        switch (variant) {
            case 2:
                llist = new LinkedList<>();
                break;
            case 6:
                lmap = new LinkedHashMap<>();
                break;
            case 7:
                adq = new ArrayDeque<>();
                break;
            case 8:
                tmap = new TreeMap<>();
                break;
            case 9:
                hmap = new HashMap<>();
                break;
            case 13:
                chunksList = new ArrayList<>();
                curChunk = new ByteBuffer[64];
                chunksList.add(curChunk);
                break;
            default:
                alist = new ArrayList<>();
                break;
        }
        if (mappedTarget > 0) {
            file = NativeSupport.newTempFile(tag);
            channel = NativeSupport.openSized(file, mappedTarget);
        }
    }

    private void store(ByteBuffer b) {
        switch (variant) {
            case 2:
                llist.add(b);
                break;
            case 6:
                lmap.put(keySeq++, b);
                break;
            case 7:
                adq.addLast(b);
                break;
            case 8:
                tmap.put(keySeq++, b);
                break;
            case 9:
                hmap.put(keySeq++, b);
                break;
            case 13:
                if (chunkPos >= curChunk.length) {
                    curChunk = new ByteBuffer[64];
                    chunksList.add(curChunk);
                    chunkPos = 0;
                }
                curChunk[chunkPos++] = b;
                break;
            default:
                alist.add(b);
                break;
        }
    }

    private void allocateChunk(long maxBytes) {
        if (totalDone >= totalTarget || maxBytes <= 0) {
            return;
        }
        boolean chooseDirect;
        if (directDone >= directTarget) {
            chooseDirect = false;
        } else if (mappedDone >= mappedTarget) {
            chooseDirect = true;
        } else if (directTarget == 0) {
            chooseDirect = false;
        } else if (mappedTarget == 0) {
            chooseDirect = true;
        } else {
            chooseDirect = nextDirect;
        }
        long rem = chooseDirect ? directTarget - directDone : mappedTarget - mappedDone;
        long nLong = Math.min(Math.min((long) chunkBytes, maxBytes), rem);
        if (nLong <= 0) {
            return;
        }
        int n = (int) nLong;
        if (chooseDirect) {
            ByteBuffer b = ByteBuffer.allocateDirect(n);
            NativeSupport.touch(b);
            store(b);
            directDone += n;
            nextDirect = false;
        } else {
            ByteBuffer b = NativeSupport.map(channel, mappedOffset, n);
            NativeSupport.touch(b);
            store(b);
            mappedOffset += n;
            mappedDone += n;
            nextDirect = true;
        }
        totalDone += n;
        chunksAllocated++;
    }

    @Override
    public synchronized void onRequest(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        Churn.transientChurn(churnBytes);
        if ("request".equals(driver) && totalDone < totalTarget) {
            acc += bytesPerReq;
            while (acc >= chunkBytes && totalDone < totalTarget) {
                long before = totalDone;
                allocateChunk(chunkBytes);
                acc -= chunkBytes;
                if (totalDone == before) {
                    break;
                }
            }
            if (totalDone >= totalTarget) {
                acc = 0;
            }
        }
    }

    @Override
    public synchronized void step(Ctx c) {
        if (!init) {
            ensureInit(c);
        }
        if (!"step".equals(driver) || totalDone >= totalTarget) {
            return;
        }
        long now = System.nanoTime();
        double elapsed = (now - startNs) / 1e9;
        double u = Math.max(0.0, Math.min(1.0, elapsed / 1750.0));
        double p;
        switch (schedule) {
            case "delayed":
                p = elapsed <= onsetSec ? 0.0
                        : Math.min(1.0, (elapsed - onsetSec) / Math.max(1.0, 1750.0 - onsetSec));
                break;
            case "front":
                p = 1.0 - (1.0 - u) * (1.0 - u);
                break;
            case "sine":
                p = u + 0.06 * Math.sin(4.0 * Math.PI * u);
                break;
            default:
                p = u;
                break;
        }
        long want = (long) Math.floor(totalTarget * p);
        if (elapsed >= 1750.0) {
            want = totalTarget;
        }
        if (want > totalTarget) {
            want = totalTarget;
        }
        while (totalDone + chunkBytes <= want) {
            long before = totalDone;
            allocateChunk(chunkBytes);
            if (totalDone == before) {
                break;
            }
        }
        if (elapsed >= 1750.0) {
            while (totalDone < totalTarget) {
                long before = totalDone;
                allocateChunk(totalTarget - totalDone);
                if (totalDone == before) {
                    break;
                }
            }
        }
    }

    @Override
    public synchronized Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("variant", variant);
        m.put("targetMiB", round2((directTarget + mappedTarget) / 1048576.0));
        m.put("directMiB", round2(directDone / 1048576.0));
        m.put("mappedMiB", round2(mappedDone / 1048576.0));
        m.put("totalMiB", round2(totalDone / 1048576.0));
        m.put("chunks", chunksAllocated);
        m.put("driver", driver);
        m.put("schedule", schedule);
        return m;
    }

    private static double round2(double v) {
        return Math.round(v * 100.0) / 100.0;
    }
}
