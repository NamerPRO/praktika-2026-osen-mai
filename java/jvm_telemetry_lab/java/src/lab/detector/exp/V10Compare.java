package lab.detector.exp;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import lab.common.Json;
import lab.detector.Bundle;
import lab.detector.G1;
import lab.detector.G1FullOnly;
import lab.detector.Params;
import lab.detector.Warmup;

/**
 * v9 vs v10-A comparison on existing bundle.json files (no detector changes).
 *
 * <pre>java -cp build\classes lab.detector.exp.V10Compare &lt;bundle.json...&gt;</pre>
 *
 * Prints one TSV line per bundle:
 * scenario, nFull, tObs, bH, S_v9, seriesType_v9, S_v10A, status_v10.
 */
public final class V10Compare {

    public static void main(String[] args) throws Exception {
        System.out.println("scenario\tnFull\ttObs\tbH\tS_v9\tseries_v9\tS_v10A\tstatus_v10");
        for (String path : args) {
            String text = Files.readString(Path.of(path), StandardCharsets.UTF_8);
            Map<String, Object> root = Json.asMap(Json.parse(text));
            Map<String, Object> bj = root.containsKey("bundle") ? Json.asMap(root.get("bundle")) : root;
            Bundle b = Bundle.fromJson(bj);
            Params p = Params.defaults();
            Warmup.Result warm = Warmup.compute(b, p);
            G1.Result v9 = G1.compute(b, p, warm);
            G1FullOnly.Result v10 = G1FullOnly.compute(b, p, warm);

            System.out.println(String.join("\t",
                    b.scenarioId,
                    Integer.toString(v10.n),
                    fmt(v10.tObs, 0),
                    fmt(v10.bH, 4),
                    fmt(v9.sG1v2, 3),
                    String.valueOf(v9.seriesType),
                    fmt(v10.sRef, 3),
                    v10.status));
        }
    }

    static String fmt(double v, int digits) {
        if (Double.isNaN(v)) {
            return "NaN";
        }
        return String.format(java.util.Locale.ROOT, "%." + digits + "f", v);
    }
}
