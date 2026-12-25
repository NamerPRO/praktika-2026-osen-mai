package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * SubList View: subList хранит ссылку на весь список событий (LEAK_009)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: subList-представление хранит ссылку на весь исходный список.</p>
 *
 * <p>Ожидаемое поведение: логически 10 элементов удерживают всю историю</p>
 * <p>Ожидаемые телеметрические признаки: G1: устойчивый рост удерживаемой родительской структуры</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak009 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_009", "leak", "heap_retention")
                .description("SubList View: subList хранит ссылку на весь список событий")
                .expected("логически 10 элементов удерживают всю историю")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: устойчивый рост удерживаемой родительской структуры")
                .retentionMechanism("subList-представление хранит ссылку на весь исходный список")
                .classificationRationale("логически 10 элементов удерживают миллион исторических элементов")
                .leakTypes("SubList View")
                .combination("single:SubListView")
                .param("eventKiB", 8)
                .param("eventsPerRequest", 4)
                .profile(GrowthProfile.constant())
                .load(60.0, 6.0)
                .seed(153L)
                .mechanism(Leaks.SubListView::new)
                .build();
    }
}
