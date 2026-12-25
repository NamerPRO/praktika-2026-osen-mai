// Proof program for synthetic scenario SYN_0028_leak
// Family: leak_decelerating_piecewise. Mechanism: retained chunks grow fast then slower but never released (decelerating leak)
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0028_leak {
    static final long BASE_BYTES = 7807692L;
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
        add(14822833L);
        measure(0);
        // checkpoint 1
        add(14822833L);
        measure(1);
        // checkpoint 2
        add(14822833L);
        measure(2);
        // checkpoint 3
        add(14822833L);
        measure(3);
        // checkpoint 4
        add(14822833L);
        measure(4);
        // checkpoint 5
        add(14822833L);
        measure(5);
        // checkpoint 6
        add(3590506L);
        measure(6);
        // checkpoint 7
        add(3590506L);
        measure(7);
        // checkpoint 8
        add(3590506L);
        measure(8);
        // checkpoint 9
        add(3590506L);
        measure(9);
        // checkpoint 10
        add(3590506L);
        measure(10);
        // checkpoint 11
        add(3590506L);
        measure(11);
        // checkpoint 12
        add(936595L);
        measure(12);
        // checkpoint 13
        add(936595L);
        measure(13);
        // checkpoint 14
        add(936595L);
        measure(14);
        // checkpoint 15
        add(936595L);
        measure(15);
    }
}
