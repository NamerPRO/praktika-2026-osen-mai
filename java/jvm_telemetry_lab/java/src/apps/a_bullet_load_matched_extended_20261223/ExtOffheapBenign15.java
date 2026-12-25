package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapBenign15 {
    private ExtOffheapBenign15() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_BENIGN_15", "benign", "OffheapBenign")
                .description("Offheap benign DirectByteBudgetLru: LRU-кэш direct-буферов по 256 KiB с жёстким бюджетом 28 MiB; при превышении вытесняется eldest и освобождается через Cleaner; keySpace=256; страта high.")
                .expected("directMemoryMiB/directCapacityMiB ограничены бюджетом ~28 MiB и колеблются около плато; evictions растёт; heap/metaspace/threadCount стабильны.")
                .expectedGrowthPattern("offheap_benign_direct_byte_budget_lru_plateau (DirectByteBudgetLru)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Устойчивого роста offheap не ожидается: объём ограничен бюджетом 28 MiB, вытесненные буферы освобождаются; direct-канал benign; threads/heap стабильны.")
                .retentionMechanism("DirectByteBudgetLru: LinkedHashMap(accessOrder) с вытеснением eldest при cachedBytes>budgetBytes; вытесненные direct-буферы освобождаются Cleaner-ом.")
                .classificationRationale("Бюджет памяти жёстко ограничен, вытеснение гарантировано; удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_direct_lru:DirectByteBudgetLru+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230120L)
                .param("load_band", "high")
                .param("domain", "offheap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "DirectByteBudgetLru")
                .param("mechanism", "ExtOffheapBenignMechanisms.DirectByteBudgetLru")
                .param("load_profile", "ramp_plateau")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.9)
                .param("extra_alloc_mibps_est", 0.00549)
                .param("churn_target_mibps", 3.59451)
                .param("churnBytes", 47114)
                .param("target_mean_rps", 80.0)
                .param("profile_mean_factor", 1.17145)
                .param("load_window_offset_sec", 622.0)
                .param("budgetMiB", 28.0)
                .param("chunkBytes", 262144)
                .param("keySpace", 256)
                .profile(GrowthProfile.rampThenPlateau(1500.0, 1.2, 0.0))
                .load(68.2915, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapBenignMechanisms.DirectByteBudgetLru())
                .build();
    }
}
