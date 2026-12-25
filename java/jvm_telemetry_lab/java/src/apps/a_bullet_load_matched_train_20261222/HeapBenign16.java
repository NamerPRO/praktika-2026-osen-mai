package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class HeapBenign16 {
    private HeapBenign16() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_TRAIN_HEAP_BENIGN_16", "benign", "heap_benign")
                .description("Heap benign ReportBuilderRelease: ограниченный по ёмкости/времени механизм; страта нагрузки medium.")
                .expected("Потребление heap ограничено сверху: после заполнения/вытеснения/истечения TTL или освобождения выходит на плато либо колеблется в коридоре; бесконечного роста нет.")
                .expectedGrowthPattern("benign_ephemeral_report_builder_stable")
                .expectedMemoryDomain("heap")
                .expectedDetection("Устойчивого неограниченного роста heap не ожидается: плато/колебания с возвратом; H_heap должен оставаться benign на фоне естественных YoungGC.")
                .retentionMechanism("ReportBuilderRelease: сборка отчёта в StringBuilder на 2 KiB на запрос и немедленное освобождение.")
                .classificationRationale("Ёмкость/время удержания ограничены (reportBytes=2048; StringBuilder локален для запроса, не удерживается); вытеснение или освобождение ссылок гарантировано, удержание не выходит за проектный предел.")
                .leakTypes("")
                .combination("bounded_structure:ReportBuilderRelease+transient_load_churn(LoadChurn)+load_band:medium")
                .seed(202612220016L)
                .param("load_band", "medium")
                .param("domain", "heap")
                .param("label", "benign")
                .param("variant", "ReportBuilderRelease")
                .param("mechanism", "HeapBenignMechanisms.ReportBuilderRelease")
                .param("load_profile", "linear")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 2.36)
                .param("extra_alloc_mibps_est", 0.15234)
                .param("churn_target_mibps", 1.90766)
                .param("churnBytes", 25645)
                .param("target_mean_rps", 78.0)
                .param("profile_mean_factor", 1.18264)
                .param("load_window_offset_sec", 622.0)
                .param("reportBytes", 2048)
                .profile(GrowthProfile.linear(0.00012))
                .load(65.9541, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new HeapBenignMechanisms.ReportBuilderRelease())
                .build();
    }
}
