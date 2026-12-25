// Proof program for synthetic scenario SYN_0173_benign
// Family: benign_temp_spike_release. Mechanism: temporary large allocation (report/spike) held for a bounded period then released
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0173_benign {
    static final long BASE_BYTES = 4564243L;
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
        add(1388054L);
        measure(0);
        // checkpoint 1
        measure(1);
        // checkpoint 2
        measure(2);
        // checkpoint 3
        clearAll();
        add(125424248L);
        measure(3);
        // checkpoint 4
        measure(4);
        // checkpoint 5
        measure(5);
        // checkpoint 6
        measure(6);
        // checkpoint 7
        measure(7);
        // checkpoint 8
        clearAll();
        add(1388054L);
        measure(8);
        // checkpoint 9
        measure(9);
        // checkpoint 10
        measure(10);
        // checkpoint 11
        measure(11);
        // checkpoint 12
        measure(12);
        // checkpoint 13
        measure(13);
        // checkpoint 14
        measure(14);
        // checkpoint 15
        measure(15);
        // checkpoint 16
        measure(16);
    }
}
