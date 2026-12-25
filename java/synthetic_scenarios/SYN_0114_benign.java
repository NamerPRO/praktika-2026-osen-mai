// Proof program for synthetic scenario SYN_0114_benign
// Family: benign_stable_jitter. Mechanism: bounded stable working set with tiny drift; observations scatter around the line
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0114_benign {
    static final long BASE_BYTES = 97521458L;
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
        add(1181200L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(1431271L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(1681341L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(1931412L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(2181482L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(2431553L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(2681624L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(2931694L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(3181765L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(3431836L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(3681906L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(3931977L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(4182047L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(4432118L);
        measure(13);
    }
}
