// Proof program for synthetic scenario SYN_0111_benign
// Family: benign_stable_jitter. Mechanism: bounded stable working set with tiny drift; observations scatter around the line
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0111_benign {
    static final long BASE_BYTES = 50837483L;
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
        add(760530L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(987089L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(1213649L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(1440208L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(1666767L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(1893327L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(2119886L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(2346445L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(2573005L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(2799564L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(3026123L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(3252683L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(3479242L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(3705801L);
        measure(13);
        // checkpoint 14
        clearAll();
        add(3932361L);
        measure(14);
    }
}
