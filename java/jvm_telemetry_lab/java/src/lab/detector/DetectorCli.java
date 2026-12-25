package lab.detector;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import lab.common.Json;

/**
 * CLI детектора: принимает пакет телеметрии (JSON), при необходимости параметры и
 * данные калибровки, выдаёт полный результат в JSON.
 *
 * <pre>
 *   DetectorCli --bundle bundle.json [--params params.json]
 *               [--calibration calib.json] [--window t0,t1] [--out result.json]
 * </pre>
 *
 * <p>Файл {@code bundle} может содержать ключи {@code bundle}, {@code params},
 * {@code calibration} и {@code thresholds}; отдельные файлы их переопределяют.</p>
 *
 * <p>{@code --window t0,t1} — офлайн-разрез ПОДПЕРИОДА той же записи (секунды
 * относительно {@code recording.startSec}): все временные ряды фильтруются по
 * $[t_0, t_1]$, окно записи переустанавливается. Назначение — политика
 * подтверждающих окон на одном живом процессе (BOUNDED_CACHE_SOLUTION-1.md §5-6):
 * вердикты подпериодов [0,T], [T,2T], [0,2T] снимаются с одной непрерывной
 * записи без перезапуска JVM.</p>
 */
public final class DetectorCli {

    public static void main(String[] args) throws Exception {
        String bundlePath = null;
        String paramsPath = null;
        String calibPath = null;
        String outPath = null;
        String windowArg = null;
        String g1Mode = null;
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--bundle": bundlePath = args[++i]; break;
                case "--params": paramsPath = args[++i]; break;
                case "--calibration": calibPath = args[++i]; break;
                case "--window": windowArg = args[++i]; break;
                case "--g1-mode": g1Mode = args[++i]; break;
                case "--out": outPath = args[++i]; break;
                case "--help": usage(); return;
                default:
                    if (bundlePath == null) {
                        bundlePath = args[i];
                    } else {
                        throw new IllegalArgumentException("Unknown argument: " + args[i]);
                    }
            }
        }
        if (bundlePath == null) {
            usage();
            System.exit(2);
            return;
        }

        String bundleText = read(bundlePath);
        Map<String, Object> root = Json.asMap(Json.parse(bundleText));
        Map<String, Object> bundleJson = root.containsKey("bundle")
                ? Json.asMap(root.get("bundle")) : root;
        if (windowArg != null) {
            applyWindow(bundleJson, windowArg);
        }
        Bundle b = Bundle.fromJson(bundleJson);

        Map<String, Object> paramsJson = root.containsKey("params")
                ? Json.asMap(root.get("params")) : null;
        if (paramsPath != null && !"-".equals(paramsPath)) {
            paramsJson = Json.asMap(Json.parse(read(paramsPath)));
        }
        Params p = paramsJson == null ? Params.defaults() : Params.fromJson(paramsJson);
        if (g1Mode != null) {
            p.g1Mode = g1Mode;
            p.validate();
        }

        Map<String, Object> calibJson = root.containsKey("calibration")
                ? Json.asMap(root.get("calibration")) : null;
        if (calibPath != null && !"-".equals(calibPath)) {
            calibJson = Json.asMap(Json.parse(read(calibPath)));
        }
        List<Calibration.Record> k1 = parseK1(calibJson);
        List<Double> k2 = parseK2(calibJson);
        Map<String, Object> thresholds = calibJson == null ? null
                : Json.asMap(calibJson.get("thresholds"));
        if (thresholds == null && root.containsKey("thresholds")) {
            thresholds = Json.asMap(root.get("thresholds"));
        }

        Map<String, Object> result = Detector.detect(b, p, k1, k2, thresholds);
        if (windowArg != null) {
            result.put("windowApplied", windowArg);
        }
        String json = Json.write(result, true);
        if (outPath == null || "-".equals(outPath)) {
            System.out.println(json);
        } else {
            Path out = Path.of(outPath);
            if (out.getParent() != null) {
                Files.createDirectories(out.getParent());
            }
            Files.writeString(out, json, StandardCharsets.UTF_8);
            System.out.println("Result written to " + out.toAbsolutePath());
        }
    }

    static List<Calibration.Record> parseK1(Map<String, Object> calib) {
        List<Calibration.Record> k1 = new ArrayList<>();
        if (calib == null) {
            return k1;
        }
        List<Object> l = Json.asList(calib.get("k1"));
        if (l == null) {
            return k1;
        }
        for (Object o : l) {
            Map<String, Object> m = Json.asMap(o);
            Calibration.Record rec = new Calibration.Record();
            rec.blockId = Json.str(m, "blockId", "default");
            rec.bH = nz(Json.dbl(m, "bH", 0.0));
            rec.tObs = nz(Json.dbl(m, "tObs", 0.0));
            rec.hMaxR = nz(Json.dbl(m, "hMaxR", 0.0));
            rec.nRecordsInBlock = (int) nz(Json.dbl(m, "nRecordsInBlock", 1.0));
            rec.tDurFix = nz(Json.dbl(m, "tDurFix", 0.0));
            k1.add(rec);
        }
        return k1;
    }

    static List<Double> parseK2(Map<String, Object> calib) {
        List<Double> k2 = new ArrayList<>();
        if (calib == null) {
            return k2;
        }
        List<Object> l = Json.asList(calib.get("k2LeakRatios"));
        if (l != null) {
            for (Object o : l) {
                if (o instanceof Number) {
                    k2.add(((Number) o).doubleValue());
                }
            }
        }
        return k2;
    }

    private static double nz(Double d) {
        return d == null ? 0.0 : d;
    }

    private static String read(String path) throws Exception {
        if ("-".equals(path)) {
            return new String(System.in.readAllBytes(), StandardCharsets.UTF_8);
        }
        return Files.readString(Path.of(path), StandardCharsets.UTF_8);
    }

    /**
     * Офлайн-разрез подпериода: все ряды, элементы которых имеют поле
     * {@code t}, фильтруются по абсолютному отрезку
     * $[startSec+t_0,\ startSec+t_1]$; окно записи переустанавливается
     * (jvmStartSec сохраняется — прогрев JVM не отменяется). Ряды без
     * {@code t} и не-списки не трогаются.
     */
    static void applyWindow(Map<String, Object> bundle, String windowArg) {
        String[] ab = windowArg.split(",");
        if (ab.length != 2) {
            throw new IllegalArgumentException("--window ожидает t0,t1 (сек от начала записи)");
        }
        double t0 = Double.parseDouble(ab[0].trim());
        double t1 = Double.parseDouble(ab[1].trim());
        if (!(t1 > t0)) {
            throw new IllegalArgumentException("--window: t1 должно быть больше t0");
        }
        Map<String, Object> rec = Json.asMap(bundle.get("recording"));
        double start = Json.dbl(rec, "startSec", Double.NaN);
        if (Double.isNaN(start)) {
            throw new IllegalArgumentException("recording.startSec отсутствует — разрез невозможен");
        }
        double abs0 = start + t0;
        double abs1 = start + t1;
        for (Map.Entry<String, Object> en : bundle.entrySet()) {
            Object v = en.getValue();
            if (!(v instanceof List)) {
                continue;
            }
            List<Object> l = (List<Object>) v;
            if (l.isEmpty() || !(l.get(0) instanceof Map)) {
                continue;
            }
            List<Object> kept = new ArrayList<>();
            for (Object o : l) {
                Map<String, Object> m = Json.asMap(o);
                double t = Json.dbl(m, "t", Double.NaN);
                if (!Double.isNaN(t) && (t < abs0 || t > abs1)) {
                    continue;
                }
                kept.add(o);
            }
            en.setValue(kept);
        }
        rec.put("startSec", abs0);
        rec.put("endSec", abs1);
        rec.put("durationSec", t1 - t0);
    }

    private static void usage() {
        System.out.println("Usage: DetectorCli --bundle <bundle.json> [--params <params.json>] "
                + "[--calibration <calib.json>] [--window <t0,t1>] "
                + "[--g1-mode V9|V10A] [--out <result.json>]");
    }
}
