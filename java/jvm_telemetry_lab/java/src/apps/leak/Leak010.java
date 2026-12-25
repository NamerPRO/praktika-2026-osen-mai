package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * SubList View с крупными событиями и большим числом подписок (LEAK_010)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: subList-представление хранит ссылку на весь исходный список.</p>
 *
 * <p>Ожидаемое поведение: быстрый рост родительского списка</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — ArrayList родительского списка</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak010 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_010", "leak", "heap_retention")
                .description("SubList View с крупными событиями и большим числом подписок")
                .expected("быстрый рост родительского списка")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — ArrayList родительского списка")
                .retentionMechanism("subList-представление хранит ссылку на весь исходный список")
                .classificationRationale("логически 10 элементов удерживают миллион исторических элементов")
                .leakTypes("SubList View")
                .combination("single:SubListView")
                .param("eventKiB", 16)
                .param("eventsPerRequest", 20)
                .profile(GrowthProfile.constant())
                .load(30.0, 8.0)
                .seed(170L)
                .mechanism(Leaks.SubListView::new)
                .build();
    }
}
