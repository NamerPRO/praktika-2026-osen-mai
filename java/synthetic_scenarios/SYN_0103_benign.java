// Proof program for synthetic scenario SYN_0103_benign
// Family: benign_stable_jitter. Mechanism: bounded stable working set with tiny drift; observations scatter around the line
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0103_benign {
    static final long BASE_BYTES = 6751285L;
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
        add(1020457L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(1090055L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(1159653L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(1229251L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(1298849L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(1368447L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(1438045L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(1507643L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(1577241L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(1646839L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(1716436L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(1786034L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(1855632L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(1925230L);
        measure(13);
    }
}
