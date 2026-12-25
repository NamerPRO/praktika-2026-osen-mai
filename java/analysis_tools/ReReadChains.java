import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import lab.telemetry.JfrReader;

/**
 * Утилита диагностики: перечитать готовый снимок удержаний и напечатать
 * машиночитаемые строки {@code class \t root \t chain(через \u0001)}.
 */
public final class ReReadChains {
    public static void main(String[] args) throws Exception {
        JfrReader.JfrData d = JfrReader.read(Path.of(args[0]), 0.0);
        int n = 0;
        for (Map<String, Object> s : d.oldSamples) {
            Object ch = s.get("referrerChain");
            if (ch instanceof List && ((List<?>) ch).size() >= 2) {
                n++;
                StringBuilder sb = new StringBuilder();
                for (Object e : (List<?>) ch) {
                    if (sb.length() > 0) {
                        sb.append('\u0001');
                    }
                    sb.append(e);
                }
                System.out.println(s.get("objectClass") + "\t" + s.get("retentionRoot") + "\t" + sb);
            }
        }
        System.err.println("withChains=" + n);
    }
}
