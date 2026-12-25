// Proof program for synthetic scenario SYN_0107_benign
// Family: benign_stable_jitter. Mechanism: bounded stable working set with tiny drift; observations scatter around the line
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0107_benign {
    static final long BASE_BYTES = 11172403L;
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
        add(695672L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(721262L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(746853L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(772443L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(798034L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(823624L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(849215L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(874805L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(900396L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(925986L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(951577L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(977167L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(1002758L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(1028348L);
        measure(13);
    }
}
