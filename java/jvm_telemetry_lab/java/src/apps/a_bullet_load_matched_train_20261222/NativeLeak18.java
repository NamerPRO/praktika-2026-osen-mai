package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class NativeLeak18 {
    private NativeLeak18() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_NATIVE_LEAK_18", "leak", "native_leak")
                .description("Native leak DirectSliceViewLeak: slice-представления прямых буферов удерживают родительские буферы; целевой рост ~42 MiB offheap за 1800 с; профиль с задержкой старта; драйвер step; страта high.")
                .expected("Direct/mapped memory растёт примерно на 42 MiB за 1800 с; страницы затронуты (committed); heap ограничен churn и служебными объектами буферов.")
                .expectedGrowthPattern("native_delayed: +42MiB_offheap_over_1800s (DirectSliceViewLeak)")
                .expectedMemoryDomain("native")
                .expectedDetection("Ожидается сигнал native/offheap-домена: рост direct/mapped buffer pool и container/RSS; heap-канал без утечки; естественные G1New присутствуют.")
                .retentionMechanism("DirectSliceViewLeak: slice-представления прямых буферов удерживают родительские буферы; ссылки на буферы/отображения хранятся в долгоживущей коллекции до конца окна.")
                .classificationRationale("Буферы/отображения достижимы из долгоживущего контейнера и не освобождаются; объём offheap монотонно растёт (24–80 MiB) и сохраняется до конца окна.")
                .leakTypes("native_retention,direct_slice_views")
                .combination("offheap_retention:DirectSliceViewLeak+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220143L)
                .param("load_band", "high")
                .param("domain", "native")
                .param("label", "leak")
                .param("variant", "DirectSliceViewLeak")
                .param("mechanism", "NativeLeakMechanisms.DirectSliceViewLeak")
                .param("load_profile", "constant")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.84)
                .param("extra_alloc_mibps_est", 0.0)
                .param("churn_target_mibps", 3.54)
                .param("churnBytes", 66285)
                .param("target_mean_rps", 56.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("targetMiB", 42.0)
                .param("chunkMinBytes", 1048576)
                .param("chunkMaxBytes", 1048576)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "delayed")
                .param("delaySec", 450.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.constant())
                .load(56.0, 5.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new NativeLeakMechanisms.DirectSliceViewLeak())
                .build();
    }
}
