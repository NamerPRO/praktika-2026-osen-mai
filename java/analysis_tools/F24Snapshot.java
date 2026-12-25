package lab.detector;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

import lab.telemetry.JfrReader;

/** Утилита: посчитать f24 (§7) по готовому снимку удержаний. */
public final class F24Snapshot {
    public static void main(String[] args) throws Exception {
        JfrReader.JfrData d = JfrReader.read(Path.of(args[0]), 0.0);
        Set<String> top = args.length > 1 ? Set.of(args[1].split(",")) : Set.of();
        List<Bundle.RetentionSample> rs = new ArrayList<>();
        for (Map<String, Object> s : d.oldSamples) {
            Object ch = s.get("referrerChain");
            if (ch instanceof List && ((List<?>) ch).size() >= 2) {
                List<String> chain = new ArrayList<>();
                for (Object e : (List<?>) ch) {
                    chain.add(String.valueOf(e));
                }
                rs.add(new Bundle.RetentionSample(String.valueOf(s.get("objectClass")), chain,
                        String.valueOf(s.getOrDefault("retentionRoot", ""))));
            }
        }
        System.out.println("f24=" + G2.f24(rs, top) + " n=" + rs.size() + " top=" + top);
    }
}
