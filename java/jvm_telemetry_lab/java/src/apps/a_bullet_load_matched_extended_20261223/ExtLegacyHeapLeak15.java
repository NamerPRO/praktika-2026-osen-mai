package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtLegacyHeapLeak15 {
    private ExtLegacyHeapLeak15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_LEGACY_HEAP_LEAK_EXTRA_15", "leak", "LegacyHeapLeakExtra")
                .description("Legacy heap leak HighCardinalityMetricsAndOpenStreamRetention (old228 HighCardinalityTags + UnboundedKeySet + ResultSetLeak + StreamLeak): paced-payload (~30 MiB) удерживается в реестре метрик с уникальными тегами, наборе ключей, открытых FakeStream и ResultSet-обёртках; heap растёт; страта high.")
                .expected("heapUsed/oldGen растут примерно на 30 MiB payload плюс ~20% метаданных строк/ключей/обёрток; threadCount/metaspace/offheap стабильны.")
                .expectedGrowthPattern("heap_two_phase:+30MiB_high_cardinality_stream_resultsets (HighCardinalityMetricsAndOpenStreamRetention)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается сигнал heap-домена: устойчивый рост heapUsed/oldGen и сохранение после YoungGC; retention покажет метрики/ключи/потоки/ResultSet; threads/metaspace стабильны.")
                .retentionMechanism("HighCardinalityMetricsAndOpenStreamRetention: ConcurrentHashMap метрик с уникальными ключами, keySet, списки FakeStream и byte[][] ResultSet удерживают каждый payload-чанк без вытеснения.")
                .classificationRationale("Кардинальность метрик и ключей не ограничена, открытые потоки и ResultSet не закрываются; heap-удержание монотонно и сохраняется до конца окна.")
                .leakTypes("heap_retention,high_cardinality_tags,unbounded_key_set,result_set_leak,stream_leak")
                .combination("single_retention_mechanism:HighCardinalityMetricsAndOpenStreamRetention+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230075L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "HighCardinalityMetricsAndOpenStreamRetention")
                .param("mechanism", "ExtLegacyHeapLeakMechanisms.HighCardinalityMetricsAndOpenStreamRetention")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.02)
                .param("churn_target_mibps", 3.58)
                .param("churnBytes", 46924)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("targetPayloadMiB", 30.0)
                .param("chunkMinBytes", 2048)
                .param("chunkMaxBytes", 65536)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "two_phase")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtLegacyHeapLeakMechanisms.HighCardinalityMetricsAndOpenStreamRetention())
                .build();
    }
}
