package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtOffheapBenign10 {
    private ExtOffheapBenign10() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_OFFHEAP_BENIGN_10", "benign", "OffheapBenign")
                .description("Offheap benign DirectByteBudgetLru: LRU-кэш direct-буферов по 256 KiB с жёстким бюджетом 28 MiB; при превышении вытесняется eldest и освобождается через Cleaner; keySpace=256; страта medium.")
                .expected("directMemoryMiB/directCapacityMiB ограничены бюджетом ~28 MiB и колеблются около плато; evictions растёт; heap/metaspace/threadCount стабильны.")
                .expectedGrowthPattern("offheap_benign_direct_byte_budget_lru_plateau (DirectByteBudgetLru)")
                .expectedMemoryDomain("offheap")
                .expectedDetection("Устойчивого роста offheap не ожидается: объём ограничен бюджетом 28 MiB, вытесненные буферы освобождаются; direct-канал benign; threads/heap стабильны.")
                .retentionMechanism("DirectByteBudgetLru: LinkedHashMap(accessOrder) с вытеснением eldest при cachedBytes>budgetBytes; вытесненные direct-буферы освобождаются Cleaner-ом.")
                .classificationRationale("Бюджет памяти жёстко ограничен, вытеснение гарантировано; удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_direct_lru:DirectByteBudgetLru+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612230115L)
                .param("load_band", "medium")
                .param("domain", "offheap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "benign")
                .param("variant", "DirectByteBudgetLru")
                .param("mechanism", "ExtOffheapBenignMechanisms.DirectByteBudgetLru")
                .param("load_profile", "sawtooth")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.5)
                .param("extra_alloc_mibps_est", 0.00412)
                .param("churn_target_mibps", 2.19588)
                .param("churnBytes", 38376)
                .param("target_mean_rps", 60.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("budgetMiB", 28.0)
                .param("chunkBytes", 262144)
                .param("keySpace", 256)
                .profile(GrowthProfile.sawtooth(0.0008, 600.0))
                .load(60.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtOffheapBenignMechanisms.DirectByteBudgetLru())
                .build();
    }
}
