package lab.appkit;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;

import lab.common.Json;

/**
 * Описание экспериментального приложения: идентификация, разметка, параметры,
 * набор механизмов, профиль интенсивности и параметры нагрузки. Единый контракт
 * для 200 приложений (§8 задания).
 */
public final class AppDefinition {

    public String experimentId = System.getenv().getOrDefault("EXPERIMENT_ID", "local");
    public String scenarioId = "UNKNOWN";
    public String scenarioType = "benign";     // leak | benign | resource_exhaustion
    public String scenarioClass = "unknown";
    public String leakTypes = "";              // через запятую
    public String combination = "";            // описание комбинации
    public String description = "";
    public String expectedBehavior = "";
    public String expectedGrowthPattern = "";
    public String expectedMemoryDomain = "";   // heap,offheap,metaspace,native,threads,...
    public String expectedDetection = "";
    public String retentionMechanism = "";
    public String classificationRationale = "";
    public long seed = 1L;
    public final Map<String, Object> params = new LinkedHashMap<>();
    public final List<Supplier<Mechanism>> mechanisms = new ArrayList<>();
    public GrowthProfile profile = GrowthProfile.constant();
    public double baseRps = 50;
    public double baseConc = 4;
    public long tickMs = 200;
    public long sampleMs = 1000;
    public boolean leakInjectionDelayed = false;

    public static Builder of(String scenarioId, String type, String scenarioClass) {
        return new Builder(scenarioId, type, scenarioClass);
    }

    public static final class Builder {
        private final AppDefinition d = new AppDefinition();

        Builder(String scenarioId, String type, String cls) {
            d.scenarioId = scenarioId;
            d.scenarioType = type;
            d.scenarioClass = cls;
        }

        public Builder leakTypes(String v) {
            d.leakTypes = v;
            return this;
        }

        public Builder combination(String v) {
            d.combination = v;
            return this;
        }

        public Builder description(String v) {
            d.description = v;
            return this;
        }

        public Builder expected(String v) {
            d.expectedBehavior = v;
            return this;
        }

        public Builder expectedGrowthPattern(String v) {
            d.expectedGrowthPattern = v;
            return this;
        }

        public Builder expectedMemoryDomain(String v) {
            d.expectedMemoryDomain = v;
            return this;
        }

        public Builder expectedDetection(String v) {
            d.expectedDetection = v;
            return this;
        }

        public Builder retentionMechanism(String v) {
            d.retentionMechanism = v;
            return this;
        }

        public Builder classificationRationale(String v) {
            d.classificationRationale = v;
            return this;
        }

        public Builder seed(long s) {
            d.seed = s;
            return this;
        }

        public Builder param(String k, Object v) {
            d.params.put(k, v);
            return this;
        }

        public Builder params(Map<String, Object> m) {
            d.params.putAll(m);
            return this;
        }

        public Builder mechanism(Supplier<Mechanism> s) {
            d.mechanisms.add(s);
            return this;
        }

        public Builder profile(GrowthProfile p) {
            d.profile = p;
            return this;
        }

        public Builder load(double rps, double conc) {
            d.baseRps = rps;
            d.baseConc = conc;
            return this;
        }

        public Builder tickMs(long v) {
            d.tickMs = v;
            return this;
        }

        public Builder sampleMs(long v) {
            d.sampleMs = v;
            return this;
        }

        public Builder experimentId(String v) {
            d.experimentId = v;
            return this;
        }

        public AppDefinition build() {
            return d;
        }
    }

    /** Метаданные сценария для контрольного API (§8 задания). */
    public Map<String, Object> metadata() {
        Map<String, Object> m = Json.obj();
        m.put("experiment_id", experimentId);
        m.put("scenario_id", scenarioId);
        m.put("scenario_type", scenarioType);
        m.put("scenario_class", scenarioClass);
        m.put("leak_types", leakTypes.isEmpty() ? Json.arr() : List.of((Object[]) leakTypes.split(",")));
        m.put("combination", combination);
        m.put("description", description);
        m.put("expected_behavior", expectedBehavior);
        m.put("expected_growth_pattern", expectedGrowthPattern);
        m.put("expected_memory_domain", expectedMemoryDomain.isEmpty()
                ? Json.arr() : List.of((Object[]) expectedMemoryDomain.split(",")));
        m.put("expected_detection_characteristics", expectedDetection);
        m.put("retention_mechanism", retentionMechanism);
        m.put("classification_rationale", classificationRationale);
        m.put("seed", seed);
        m.put("parameters", new LinkedHashMap<>(params));
        m.put("base_rps", baseRps);
        m.put("base_concurrency", baseConc);
        m.put("profile", profile.kind);
        return m;
    }
}
