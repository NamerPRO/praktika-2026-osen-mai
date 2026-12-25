package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign19 {
    private HeapBenign19() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_19", "benign", "heap_benign")
                .description("Heap benign PagedRingBuffer: ограниченный по ёмкости/времени механизм; страта нагрузки high.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_paged_ring_fill_then_rotate_plateau")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("PagedRingBuffer: кольцевой буфер из 192 страниц по 256 KiB; после заполнения страницы переиспользуются.")
                .classificationRationale("Ёмкость/время удержания ограничены (ringMiB=48, pageBytes=256KiB (не humongous); число страниц фиксировано, старые перезаписываются); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:PagedRingBuffer+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612220019L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "PagedRingBuffer")
                .param("mechanism", "HeapBenignMechanisms.PagedRingBuffer")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.02667)
                .param("churn_target_mibps", 3.67333)
                .param("churnBytes", 60184)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("ringMiB", 48.0)
                .param("pageBytes", 262144)
                .param("pageMiB", 0.25)
                .param("windowSec", 180.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.PagedRingBuffer())
                .build();
    }
}
