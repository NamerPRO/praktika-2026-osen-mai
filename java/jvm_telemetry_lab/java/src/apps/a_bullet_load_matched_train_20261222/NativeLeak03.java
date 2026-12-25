package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak03 {
    private NativeLeak03() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_03", "leak", "native_leak")
                .description("Native leak DirectStepTrancheLeak: крупные транши прямых буферов, удерживаемые без возврата; целевой рост ~36 MiB offheap за 1800 с; профиль ступенчатый (stepwise); драйвер step; страта low.")
                .expected("Direct/mapped memory растёт примерно на 36 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_stepwise: +36MiB_offheap_over_1800s (DirectStepTrancheLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectStepTrancheLeak: крупные транши прямых буферов, удерживаемые без возврата; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_tranche_growth")
                .combination("offheap_retention:DirectStepTrancheLeak+transient_load_churn(LoadChurn)+load_band:low")
                .seed(202612220128L)
                .param("load_band", "low")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectStepTrancheLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectStepTrancheLeak")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 1.7)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 1.4)
                .param("churnBytes", 40778)
                .param("target_mean_rps", 36.0)
                .param("profile_mean_factor", 1.09)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 36.0)
                .param("chunkMinBytes", 4194304)
                .param("chunkMaxBytes", 4194304)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "stepwise")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(45.0, 1.6, 300.0))
                .load(33.0275, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectStepTrancheLeak())
                .build();
    }
}
