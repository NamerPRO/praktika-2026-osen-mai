import java.lang.ref.SoftReference;
import java.util.HashMap;
import java.util.Map;

import jdk.jfr.Recording;

/**
 * Долгоживущее приложение для проверки, при каких условиях jcmd
 * JFR.dump path-to-gc-roots=true пишет реальные цепочки удержания.
 * Держит статическую мапу byte[] (прямое удержание) и мапу SoftReference.
 */
public class ChainApp {
    static final Map<String, byte[]> strong = new HashMap<>();
    static final Map<String, SoftReference<byte[]>> soft = new HashMap<>();

    public static void main(String[] args) throws Exception {
        int seconds = args.length > 0 ? Integer.parseInt(args[0]) : 90;
        Recording r = new Recording();
        r.setName("chainprobe");
        r.setToDisk(true);
        r.enable("jdk.OldObjectSample");
        r.enable("jdk.GarbageCollection");
        r.start();
        long end = System.currentTimeMillis() + seconds * 1000L;
        int i = 0;
        while (System.currentTimeMillis() < end) {
            for (int k = 0; k < 64; k++) {
                strong.put("k" + (i % 800), new byte[64 * 1024]);
                soft.put("s" + (i % 800), new SoftReference<>(new byte[64 * 1024]));
                @SuppressWarnings("unused")
                byte[] churn = new byte[256 * 1024];
            }
            i++;
            Thread.sleep(50);
        }
        r.stop();
        r.close();
        System.out.println("done, iterations=" + i);
    }
}
