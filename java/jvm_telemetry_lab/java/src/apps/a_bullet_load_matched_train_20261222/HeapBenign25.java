package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign25 {
    private HeapBenign25() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_25", "benign", "heap_benign")
                .description("Heap benign ReusableStringBuilderPool: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_reusable_stringbuilder_pool_stable")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("ReusableStringBuilderPool: пул из 12 переиспользуемых StringBuilder (setLength(0)); ёмкость ограничена maxChars.")
                .classificationRationale("Ёмкость/время удержания ограничены (poolSize=12, maxChars=262144, appendChars=8192; пул фиксирован, ёмкость не растёт); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:ReusableStringBuilderPool+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220025L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "ReusableStringBuilderPool")
                .param("mechanism", "HeapBenignMechanisms.ReusableStringBuilderPool")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.86)
                .param("extra_alloc_mibps_est", 0.00167)
                .param("churn_target_mibps", 3.55833)
                .param("churnBytes", 33314)
                .param("target_mean_rps", 112.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("poolSize", 12)
                .param("maxChars", 262144)
                .param("appendChars", 8192)
                .profile(GrowthProfile.constant())
                .load(112.0, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.ReusableStringBuilderPool())
                .build();
    }
}
