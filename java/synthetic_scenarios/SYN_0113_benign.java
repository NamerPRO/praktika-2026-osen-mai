// Proof program for synthetic scenario SYN_0113_benign
// Family: benign_stable_jitter. Mechanism: bounded stable working set with tiny drift; observations scatter around the line
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0113_benign {
    static final long BASE_BYTES = 28677861L;
    static final ArrayList<Long> live = new ArrayList<>();

    static void add(long bytes) { if (bytes > 0) live.add(bytes); }
    static void removeOldest(int n) { for (int i = 0; i < n && !live.isEmpty(); i++) live.remove(0); }
    static void removeNewest(int n) { for (int i = 0; i < n && !live.isEmpty(); i++) live.remove(live.size() - 1); }
    static void clearAll() { live.clear(); }
    static long totalLive() { long s = 0; for (long b : live) s += b; return s; }
    static void measure(int step) {
        System.out.printf(Locale.ROOT, "%d %.3f%n", step, (BASE_BYTES + totalLive()) / 1048576.0);
    }

    public static void main(String[] args) {
        // checkpoint 0
        clearAll();
        add(603828L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(566612L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(529395L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(492179L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(454963L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(417746L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(380530L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(343313L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(306097L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(268880L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(231664L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(194447L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(157231L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(120014L);
        measure(13);
        // checkpoint 14
        clearAll();
        add(82798L);
        measure(14);
    }
}
