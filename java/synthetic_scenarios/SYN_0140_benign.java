// Proof program for synthetic scenario SYN_0140_benign
// Family: benign_fill_plateau_release. Mechanism: bounded structure fills, holds, then explicit release drops heap to low plateau
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0140_benign {
    static final long BASE_BYTES = 6442652L;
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
        add(44273850L);
        measure(0);
        // checkpoint 1
        add(44273850L);
        measure(1);
        // checkpoint 2
        add(44273850L);
        measure(2);
        // checkpoint 3
        add(44273850L);
        measure(3);
        // checkpoint 4
        add(44273850L);
        measure(4);
        // checkpoint 5
        add(44273850L);
        measure(5);
        // checkpoint 6
        measure(6);
        // checkpoint 7
        measure(7);
        // checkpoint 8
        measure(8);
        // checkpoint 9
        measure(9);
        // checkpoint 10
        clearAll();
        add(964123L);
        measure(10);
        // checkpoint 11
        measure(11);
        // checkpoint 12
        measure(12);
        // checkpoint 13
        measure(13);
    }
}
