// Proof program for synthetic scenario SYN_0072_leak
// Family: leak_sawtooth_net. Mechanism: sawtooth leak: ramp then partial release retaining a growing fraction
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0072_leak {
    static final long BASE_BYTES = 7109211L;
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
        add(2813446L);
        measure(0);
        // checkpoint 1
        add(2813446L);
        measure(1);
        // checkpoint 2
        add(2813446L);
        measure(2);
        // checkpoint 3
        add(2813446L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(4290234L);
        measure(4);
        // checkpoint 5
        add(2813446L);
        measure(5);
        // checkpoint 6
        add(2813446L);
        measure(6);
        // checkpoint 7
        add(2813446L);
        measure(7);
        // checkpoint 8
        add(2813446L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(5925782L);
        measure(9);
        // checkpoint 10
        add(2813446L);
        measure(10);
        // checkpoint 11
        add(2813446L);
        measure(11);
        // checkpoint 12
        add(2813446L);
        measure(12);
        // checkpoint 13
        add(2813446L);
        measure(13);
        // checkpoint 14
        clearAll();
        add(6549295L);
        measure(14);
        // checkpoint 15
        add(2813446L);
        measure(15);
    }
}
