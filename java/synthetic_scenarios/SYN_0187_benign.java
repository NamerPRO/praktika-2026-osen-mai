// Proof program for synthetic scenario SYN_0187_benign
// Family: benign_oscillation_plateau. Mechanism: bounded churn alternates retained fragments between low and high states around a fixed plateau centre
// The program models retained Java-heap chunks (sizes in bytes) and
// prints retained MiB (base + live retained set) after each Full-GC checkpoint.
import java.util.*;

public class SYN_0187_benign {
    static final long BASE_BYTES = 0L;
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
        add(144259055L);
        measure(0);
        // checkpoint 1
        clearAll();
        add(98684905L);
        measure(1);
        // checkpoint 2
        clearAll();
        add(144259055L);
        measure(2);
        // checkpoint 3
        clearAll();
        add(98684905L);
        measure(3);
        // checkpoint 4
        clearAll();
        add(144259055L);
        measure(4);
        // checkpoint 5
        clearAll();
        add(98684905L);
        measure(5);
        // checkpoint 6
        clearAll();
        add(144259055L);
        measure(6);
        // checkpoint 7
        clearAll();
        add(98684905L);
        measure(7);
        // checkpoint 8
        clearAll();
        add(144259055L);
        measure(8);
        // checkpoint 9
        clearAll();
        add(98684905L);
        measure(9);
        // checkpoint 10
        clearAll();
        add(144259055L);
        measure(10);
        // checkpoint 11
        clearAll();
        add(98684905L);
        measure(11);
        // checkpoint 12
        clearAll();
        add(144259055L);
        measure(12);
        // checkpoint 13
        clearAll();
        add(98684905L);
        measure(13);
        // checkpoint 14
        clearAll();
        add(144259055L);
        measure(14);
        // checkpoint 15
        clearAll();
        add(98684905L);
        measure(15);
        // checkpoint 16
        clearAll();
        add(144259055L);
        measure(16);
        // checkpoint 17
        clearAll();
        add(98684905L);
        measure(17);
        // checkpoint 18
        clearAll();
        add(144259055L);
        measure(18);
        // checkpoint 19
        clearAll();
        add(98684905L);
        measure(19);
        // checkpoint 20
        clearAll();
        add(144259055L);
        measure(20);
        // checkpoint 21
        clearAll();
        add(98684905L);
        measure(21);
        // checkpoint 22
        clearAll();
        add(144259055L);
        measure(22);
        // checkpoint 23
        clearAll();
        add(98684905L);
        measure(23);
        // checkpoint 24
        clearAll();
        add(144259055L);
        measure(24);
        // checkpoint 25
        clearAll();
        add(98684905L);
        measure(25);
        // checkpoint 26
        clearAll();
        add(144259055L);
        measure(26);
        // checkpoint 27
        clearAll();
        add(98684905L);
        measure(27);
        // checkpoint 28
        clearAll();
        add(144259055L);
        measure(28);
    }
}
