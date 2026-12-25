package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Комбинация: периодический набор + TTL + окно (BENIGN_097)
 *
 * <p>Тип сценария: benign; класс: benign_periodic.
 * Домен памяти: heap.
 * Механизм: периодический рабочий набор: окно берётся и освобождается + кэш с истечением записей по TTL + скользящее окно на ArrayDeque фиксированного размера.</p>
 *
 * <p>Ожидаемое поведение: периодичность и ограниченные структуры</p>
 * <p>Ожидаемые телеметрические признаки: стабильно</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign097 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_097", "benign", "benign_periodic")
                .description("Комбинация: периодический набор + TTL + окно")
                .expected("периодичность и ограниченные структуры")
                .expectedGrowthPattern("periodic")
                .expectedMemoryDomain("heap")
                .expectedDetection("стабильно")
                .retentionMechanism("периодический рабочий набор: окно берётся и освобождается + кэш с истечением записей по TTL + скользящее окно на ArrayDeque фиксированного размера")
                .classificationRationale("пилообразный профиль без накопления | записи удаляются, объём ограничен | окно ограничено, старое вытесняется")
                .leakTypes("")
                .combination("PeriodicWorkingSet, BoundedTtlCache, SlidingWindowDeque")
                .param("periodSec", 25)
                .param("windowMiB", 16)
                .param("keySpace", 40000)
                .param("ttlSec", 30)
                .param("valueKiB", 8)
                .param("eventKiB", 4)
                .param("maxWindow", 64)
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2649L)
                .mechanism(Benign.PeriodicWorkingSet::new)
                .mechanism(Benign.BoundedTtlCache::new)
                .mechanism(Benign.SlidingWindowDeque::new)
                .build();
    }
}
