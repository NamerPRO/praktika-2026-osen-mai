package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtCrossDomainLeak11 {
    private ExtCrossDomainLeak11() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_CROSS_DOMAIN_LEAK_11", "leak", "CrossDomainLeak")
                .description("Cross-domain leak ClassLoaderAndThreadLeak (metaspace;threads): генерируются и удерживаются ~4000 классов в новых ExtGenLoader (по 8 классов на loader), одновременно каждый 400-й запрос добавляет незавершающийся daemon-поток; страта high.")
                .expected("Metaspace/class space и loadedClassCount растут (~10–16 MiB, ~4000 классов) без ClassUnload; threadCount/daemonThreadCount/startedThreadCount растут на ~120–360 потоков; heap умеренно растёт только на метаданные/объекты потоков.")
                .expectedGrowthPattern("metaspace_linear:+4000classes+thread_count_growth (ClassLoaderAndThreadLeak)")
                .expectedMemoryDomain("metaspace,threads")
                .expectedDetection("Ожидается комбинированный сигнал metaspace+threads: рост metaspace used/class space, classLoading.loadedClassCount без unload, и рост threadCount/daemonThreadCount/startedThreadCount; deadlockedCount=0.")
                .retentionMechanism("ClassLoaderAndThreadLeak: каждый ExtGenLoader и Class удерживаются списками, поэтому классы не выгружаются; daemon-потоки удерживаются списком и спят вечно.")
                .classificationRationale("Загрузчики, классы и потоки остаются достижимыми и накапливаются без ограничения; выгрузка классов и завершение потоков невозможны до конца окна.")
                .leakTypes("metaspace_retention,classloader_leak,thread_leak")
                .combination("combined_retention:ClassLoaderAndThreadLeak(metaspace+threads)+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230056L)
                .param("load_band", "high")
                .param("domain", "metaspace;threads")
                .param("label", 1)
                .param("label_name", "leak")
                .param("scenario_type", "leak")
                .param("variant", "ClassLoaderAndThreadLeak")
                .param("mechanism", "ExtCrossDomainLeakMechanisms.ClassLoaderAndThreadLeak")
                .param("load_profile", "periodic")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 3.66)
                .param("extra_alloc_mibps_est", 0.00868)
                .param("churn_target_mibps", 3.35132)
                .param("churnBytes", 73211)
                .param("target_mean_rps", 48.0)
                .param("profile_mean_factor", 1.0)
                .param("load_window_offset_sec", 622.0)
                .param("totalClasses", 4000)
                .param("classesPerChunkMax", 8)
                .param("classesPerLoader", 8)
                .param("methodsPerClass", 2)
                .param("nopsPerMethod", 240)
                .param("fieldsPerClass", 2)
                .param("padStrings", 12)
                .param("padStringLen", 36)
                .param("shapeSeed", 830001)
                .param("everyNRequests", 400)
                .param("windowSec", 1800.0)
                .param("growthSchedule", "linear")
                .param("delaySec", 0.0)
                .param("burstSec", 60.0)
                .param("periodSec", 300.0)
                .param("tranches", 6)
                .profile(GrowthProfile.periodic(0.2, 600.0))
                .load(48.0, 4.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtCrossDomainLeakMechanisms.ClassLoaderAndThreadLeak())
                .build();
    }
}
