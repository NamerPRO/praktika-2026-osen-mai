// Proof program for synthetic scenario SYN_0112_benign
// Family: benign_stable_jitter. Mechanism: bounded stable working set with tiny drift; observations scatter around the line
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0112_benign {
    static final long BASE_BYTES = 31368795L;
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
        add(936058L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(876176L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(816294L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(756412L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(696530L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(636648L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(576766L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(516884L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(457002L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(397120L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(337238L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(277356L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(217474L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(157592L);
        measure(13);
        // checkpoint 14
        clearAll();
        add(97710L);
        measure(14);
        // checkpoint 15
        clearAll();
        add(52429L);
        measure(15);
    }
}
