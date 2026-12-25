package lab.appkit;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

import lab.common.Json;

/**
 * Opt-in parameter overlay for corpus calibration (v10 preparation).
 *
 * <p>Loads a JSON object keyed by scenario id, e.g.
 * {@code {"LEAK_007": {"cacheMiB": 0.005}}}, from the system property
 * {@code leaklab.params} or the environment variable {@code LEAKLAB_PARAMS}.
 * When absent, nothing changes (v9 behaviour is untouched).</p>
 *
 * <p>This lets us prepare/scale 84 scenarios without editing generated apps.
 * It is a stand-preparation mechanism, not a detector change.</p>
 */
public final class ParamOverrides {

    private static final Map<String, Map<String, Object>> MAP = load();

    private ParamOverrides() {
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Map<String, Object>> load() {
        String path = System.getProperty("leaklab.params");
        if (path == null || path.isBlank()) {
            path = System.getenv("LEAKLAB_PARAMS");
        }
        if (path == null || path.isBlank()) {
            return Map.of();
        }
        try {
            Map<String, Object> root = Json.asMap(Json.parse(Files.readString(Path.of(path))));
            Map<String, Map<String, Object>> out = new HashMap<>();
            for (Map.Entry<String, Object> e : root.entrySet()) {
                Map<String, Object> m = Json.asMap(e.getValue());
                if (m != null) {
                    out.put(e.getKey(), m);
                }
            }
            System.err.println("PARAM_OVERRIDES_LOADED: " + out.size() + " scenarios from " + path);
            return out;
        } catch (Exception ex) {
            System.err.println("PARAM_OVERRIDES_FAILED: " + ex);
            return Map.of();
        }
    }

    /** Override for (scenario, key), or null. */
    public static Object get(String scenarioId, String key) {
        Map<String, Object> m = MAP.get(scenarioId);
        return m == null ? null : m.get(key);
    }

    public static boolean active() {
        return !MAP.isEmpty();
    }
}
