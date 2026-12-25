// Proof program for synthetic scenario SYN_0110_benign
// Family: benign_stable_jitter. Mechanism: bounded stable working set with tiny drift; observations scatter around the line
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0110_benign {
    static final long BASE_BYTES = 143784118L;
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
        add(1043438L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(1027568L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(1011697L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(995827L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(979956L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(964086L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(948215L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(932345L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(916474L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(900604L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(884733L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(868862L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(852992L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(837121L);
        measure(13);
    }
}
