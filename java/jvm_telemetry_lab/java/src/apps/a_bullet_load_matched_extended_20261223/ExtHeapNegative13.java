package apps.a_bullet_load_matched_extended_20261223;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

public final class ExtHeapNegative13 {
    private ExtHeapNegative13() {
    }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_EXT_HEAP_TRANSIENT_BOUNDED_NEGATIVE_13", "non_leak_transient", "HeapTransientBoundedNegative")
                .description("Heap negative non_leak_transient NumberParseTransientBounded: каждый 32-й запрос парсит BigDecimal с exponent=32768, обрезает строку по capChars=65536, использует и отпускает её (не сохраняет в поле); страта high.")
                .expected("Кратковременная аллокация строки ~32 KiB на событие и её освобождение; capChars ограничивает размер; устойчивого роста heap нет; threads/metaspace/offheap стабильны.")
                .expectedGrowthPattern("transient_heap_string_parse_release (NumberParseTransientBounded)")
                .expectedMemoryDomain("heap")
                .expectedDetection("Ожидается отсутствие устойчивого роста: короткоживущие строки собираются YoungGC, OldGen без наклона; метка 0 (non_leak_transient).")
                .retentionMechanism("NumberParseTransientBounded: строка и BigDecimal локальны для события onRequest и не сохраняются в полях/статике; размер ограничен capChars.")
                .classificationRationale("Временный парсинг ограничен по размеру и времени жизни; устойчивого удержания нет — не утечка.")
                .leakTypes("")
                .combination("transient_retention:NumberParseTransientBounded+transient_load_churn(LoadChurn)+load_band:high")
                .seed(202612230148L)
                .param("load_band", "high")
                .param("domain", "heap")
                .param("label", 0)
                .param("label_name", "benign")
                .param("scenario_type", "non_leak_transient")
                .param("variant", "NumberParseTransientBounded")
                .param("mechanism", "ExtHeapNegativeMechanisms.NumberParseTransientBounded")
                .param("load_profile", "bursty")
                .param("planned_window_sec", 1800)
                .param("baseline_assumed_mibps", 0.3)
                .param("target_alloc_mibps", 4.0)
                .param("extra_alloc_mibps_est", 0.06348)
                .param("churn_target_mibps", 3.63652)
                .param("churnBytes", 59581)
                .param("target_mean_rps", 64.0)
                .param("profile_mean_factor", 1.08)
                .param("load_window_offset_sec", 622.0)
                .param("exponent", 32768)
                .param("capChars", 65536)
                .param("everyNRequests", 32)
                .profile(GrowthProfile.bursty(60.0, 1.4, 300.0))
                .load(59.2593, 6.0)
                .tickMs(200)
                .mechanism(() -> new LoadChurn())
                .mechanism(() -> new ExtHeapNegativeMechanisms.NumberParseTransientBounded())
                .build();
    }
}
