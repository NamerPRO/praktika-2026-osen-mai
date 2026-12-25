# Обнаружение утечек памяти Java-приложений по телеметрии JVM

Автор: Авдиянц Петр Станиславович<br/>
Группа: М8О-206СВ-25<br/>
Московский авиационный институт<br/>
Email: mail@namerpro.me<br/>
GitHub: https://github.com/NamerPRO<br/>

## Обзор

В репозитории представлен сводный релиз исследовательской и инженерной работы по обнаружению утечек памяти в Java-приложениях по телеметрии JVM, JMX и контейнера. Пайплайн охватывает сбор телеметрии, управляемые Java-приложения-сценарии, предобработку и сегментацию временных рядов, извлечение признаков, формирование наборов данных, обучение моделей и внешнюю оценку.

Исследовательский этап рассматривает задачу как обнаружение на этапе 1: оценивается вероятность того, что окно телеметрии или сценарий содержит утечку памяти. Полученная оценка не заменяет диагностику этапа 2 по heap dump, записям JFR или анализу исходного кода.

Релиз включает следующие разделы:

- `python/` - стенд телеметрии, библиотека ML-исследований, извлечение признаков, скрипты обучения и оценки, скрипты экспериментов и вспомогательные инструменты.
- `java/` - лаборатория телеметрии на Java (проект Gradle), приложения-сценарии, прототипы детекторов и вспомогательные средства анализа.
- `datasets/` - табличные наборы данных, таблицы признаков, служебные поля, диагностики, манифесты разбиений и метаданные наборов данных.
- `models/` - обученные модели и метаданные моделей.
- `metrics/` - метрики, предсказания, таблицы калибровки и сводки экспериментов в форматах CSV, JSON и JSONL.
- `configs/` - определения признаков, протоколы оценки, манифесты обучения, снимки окружения, требования и YAML-файлы сценариев.

Идентичные файлы включены в релиз однократно по SHA-256. Если один и тот же артефакт входил в несколько пакетов, сохранялась одна каноническая копия. Содержимое, различающееся между ревизиями, сохранено в каталогах `python/experiments/legacy_revisions/`, `java/jvm_telemetry_lab/legacy_20261218/` и `models/earlier_build_20261223/`.

## Итоговый пакет HEAPHERO-12

Итоговым результатом является семейство моделей HEAPHERO-12 в `models/heaphero_hh12/`. Пакет является самодостаточным для выполнения инференса:

- `models/heaphero_hh12/predict.py` - интерфейс командной строки для инференса.
- `models/heaphero_hh12/config/feature_columns.json` - 12 колонок признаков.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG__HH12/` - логистическая регрессия с медианным заполнением пропусков и стандартизацией.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG_XGBOOST_50_50__HH12/` - среднее вероятностей логистической регрессии и XGBoost с весами 0.5 и 0.5.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12/` - среднее вероятностей логистической регрессии и RandomForest с весами 0.5 и 0.5.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG_CATBOOST_50_50__HH12/` - среднее вероятностей логистической регрессии и CatBoost с весами 0.5 и 0.5.

Двенадцать признаков включают 10 компактных сигналов, основанных на публикациях HeapHero (скорость роста heap, стохастическое отклонение, скорость аллокации, всплески аллокации, максимальная пауза GC, доля пауз GC, эффективность восстановления после GC, наклон базовой линии old generation после GC, скорость продвижения объектов в old generation и наклон числа потоков), и 2 аналогии для non-heap зон (скорость роста Metaspace и наклон остаточной off-heap компоненты). Формулы приведены в `configs/heaphero_hh12/feature_formulas.json`.

Все четыре модели обучены на одном и том же наборе из 300 сценариев: 150 сценариев load-matched обучения и 150 расширенных сценариев, по 75 leak и 75 benign в каждой половине. Порог принятия решения зафиксирован на уровне 0.5 и не подбирался по внешним тестам. Ансамбли используют фиксированное усреднение вероятностей без обучаемой мета-модели и без калибровки на тестовых данных.

Ключевые результаты при пороге 0.5, F1 / ROC-AUC:

| Модель | Train300 OOF | old228 |
|---|---|---|
| LogReg | 0.719 / 0.866 | 0.814 / 0.879 |
| LogReg + XGBoost 50/50 | 0.855 / 0.942 | 0.853 / 0.887 |
| LogReg + RandomForest 50/50 | 0.847 / 0.930 | 0.833 / 0.878 |
| LogReg + CatBoost 50/50 | 0.875 / 0.946 | 0.840 / 0.880 |

Подробные таблицы находятся в `metrics/heaphero_hh12/` (`metrics_oof_train300.csv`, `metrics_external_all.csv`, `old228_by_domain_metrics.csv`, `predictions_oof_train300.csv`, `predictions_external_all.csv`, `summary.json`). Внешняя оценка также охватывает подвыборки old75, old75_clean, old153, reverse90, ABSTH90, ABSTH30 и controlling_stake.

Поскольку идентичные компоненты моделей хранятся в единственном экземпляре, общий артефакт логистической регрессии размещен в каталоге CatBoost и разрешается в `predict.py` из соседних каталогов моделей. Это поведение реализовано в функции `resolve_component` в `models/heaphero_hh12/predict.py`.

Более раннее исследование компактных базовых моделей HEAPHERO сохранено для справки в `models/heaphero_compact/` (артефакты HH10 и HH12 для CatBoost, RandomForest и XGBoost) и `metrics/heaphero_compact/`. Его следует рассматривать как исследование абляций и базовых моделей, а не как итоговое семейство моделей. Файл RandomForest для HH12 из этого исследования совпадает с итоговым компонентом RandomForest и хранится в единственном экземпляре в `models/heaphero_hh12/models/`.

## Другие экспериментальные линии

- Clean-419 Heap и Metaspace: 419 сценариев, полученных после удаления смешанных, неподтвержденных и off-heap строк из набора из 444 сценариев. Наборы данных расположены в `datasets/clean_419_heap_metaspace/`, модели в `models/clean_419_heap_metaspace/`, метрики в `metrics/clean_419_heap_metaspace/`, код в `python/experiments/clean_419/`.
- Corrected-444: набор из 444 сценариев с исправленными метками и группировкой. Наборы данных расположены в `datasets/corrected_444/`, модели в `models/corrected_444/`, метрики в `metrics/corrected_444/`, код в `python/experiments/dataset_444/`.
- Исходные материалы M1 для 444 сценариев: наборы данных в `datasets/m1_444/`, модели в `models/m1_444/`, метрики в `metrics/m1_444/original_v1/`, более ранние метаданные моделей в `models/m1_analytic/` и `models/m1/`.
- Контрольные тесты: 100 независимых сценариев (50 leak и 50 benign, включая 14 сценариев с native или off-heap компонентами). Данные находятся в `datasets/control_tests/`, метрики в `metrics/control_tests/`, скрипты в `python/experiments/load_robustness/`. На полном контрольном наборе из 100 сценариев при пороге 0.5 лучшие модели clean-419 достигают F1 0.824 и ROC-AUC 0.813 для CatBoost и F1 0.837 и ROC-AUC 0.910 для RandomForest; сводка приведена в `metrics/summary/final_metrics_summary.csv`.
- Исследования устойчивости к нагрузке: коррекция нагрузки, абляция нагрузки, load-matched обучение и оценка, выравнивание нагрузки, протоколы load-robust v3 и v4 и проверки isolation forest. Наборы данных расположены в `datasets/load_correction/`, `datasets/load_even/`, `datasets/loadmatched/`, `datasets/load_robust/`, `datasets/load_invariant_features/`, `datasets/isolation_forest/`, `datasets/controlling_stake/` и `datasets/absth_reverse_f6_stress/`. Модели и метрики размещены в соответствующих тематических каталогах внутри `models/` и `metrics/`.
- Обучаемый стекинг LogReg и XGBoost: код в `python/experiments/stacking/stacking_experiment.py`, мета-модель в `models/stacking/meta_model.json`, метрики в `metrics/stacking/`. Итоговым вариантом ансамбля остается фиксированное среднее вероятностей 50/50; обучаемый стекинг не улучшил F1 на old228.
- Сегментация Young GC и базовые линии в стиле PRECOG: наборы данных в `datasets/young_gc_segments/`, `datasets/precog_young_gc_segments/` и `datasets/precog/`; модели в `models/younggc_abc/`, `models/younggc_g1_f_ablation/` и `models/precog/`; метрики в `metrics/experiments/younggc_abc_models_20261221/`, `metrics/experiments/younggc_g1_f_ablation_20261221/` и `metrics/experiments/precog_20261222/`.
- Признаки остатков и трендов, дообучение на old153 и ABSTH30, эксперименты new-collection и таблицы по отдельным экспериментам: наборы данных в `datasets/resid_trend/`, `datasets/retrain_old153/`, `datasets/new_collection/` и `datasets/unified_features/`; модели в `models/resid_trend/`, `models/retrain_old153/`, `models/new_collection/` и `models/new_collection_no_m1b/`; метрики по экспериментам в `metrics/experiments/`.
- Ранние исследовательские этапы (сегментация, фингерпринтинг, синтетический корпус, наборы данных M1): основной код в `python/ml_research/src/`, эксперименты в `python/experiments/segmentation/`, наборы данных в `datasets/ml_research/`, метрики в `metrics/experiments/phase1/`, `metrics/experiments/phase2/`, `metrics/experiments/phase3/`, `metrics/experiments/phase4/`, `metrics/experiments/phase5_stage8/`, `metrics/experiments/phase5_stage9/`, `metrics/experiments/attempt_2/` и `metrics/experiments/m1/`.

## Структура каталогов

```text
PRAKTIKA_2026_RELEASE/
  README.md
  .gitignore
  python/
    telemetry/            Стенд телеметрии на Python (bundles, catalog, collector, control, detector, export, storage)
    ml_research/          Базовая библиотека ML-исследований (ingestion, preprocessing, segmentation, features, dataset, models, evaluation) и тесты
    heaphero/             Скрипты извлечения признаков HEAPHERO-12, обучения и оценки
    abstention/           Скрипты калибровки и применения механизма abstention
    training/             Точки входа обучения для clean-419 и corrected-444
    experiments/          Скрипты экспериментов, сгруппированные по темам
    tools/                Анализ, проверка контрольных сумм, сбор, упаковка, построение графиков, генераторы документов, скрипты запуска
  java/
    jvm_telemetry_lab/    Проект Gradle: lab appkit, сборщик телеметрии, прототипы детекторов, приложения-сценарии
    analysis_tools/       Вспомогательные исходники для анализа Java и JVM и скрипты оболочки
    synthetic_scenarios/  Исходники синтетических Java-сценариев (200 файлов)
  datasets/               Табличные наборы данных, сгруппированные по темам
  models/                 Обученные модели, сгруппированные по темам
  metrics/                Метрики, предсказания и сводки экспериментов, сгруппированные по темам
  configs/                Определения признаков, протоколы, манифесты, окружения, требования, YAML-файлы сценариев
```

## Включенные данные

В дереве `datasets/` содержатся табличные данные в форматах CSV, Parquet, JSONL, TSV и CSV.GZ, а также JSON-метаданные: проверки наборов данных, сводки разбиений, описания колонок признаков и манифесты.

- `datasets/heaphero/` - таблицы обучения и оценки HEAPHERO-12: в `training/` находятся признаки, служебные поля и диагностики для train300, loadmatched150 и extended150; в `evaluation/` - таблицы old228, reverse90, ABSTH90, controlling_stake new и legacy, а также `extraction_validation.json`.
- `datasets/clean_419_heap_metaspace/`, `datasets/corrected_444/` и `datasets/m1_444/` - основные наборы сценариев, исключенные строки, таблицы групп источников и таблицы оконных рядов, используемые в пайплайне M1.
- `datasets/control_tests/` - контрольный набор из 100 сценариев и его манифесты.
- `datasets/load_robust/`, `datasets/loadmatched/`, `datasets/load_even/`, `datasets/load_correction/`, `datasets/load_invariant_features/`, `datasets/controlling_stake/`, `datasets/absth_reverse_f6_stress/`, `datasets/isolation_forest/`, `datasets/new_collection/`, `datasets/resid_trend/`, `datasets/retrain_old153/`, `datasets/unified_features/` и `datasets/precog/` - таблицы признаков и манифесты разбиений для отдельных экспериментов.
- `datasets/ml_research/` - наборы данных сегментации и ранних этапов, включая обработанные окна, сегменты, варианты базовых наборов, синтетические наборы и таблицы аудита.
- `datasets/young_gc_segments/` и `datasets/precog_young_gc_segments/` - индексы и сводки сегментов.

Сырая телеметрия в релиз не включена. В частности, намеренно исключены записи JFR (`.jfr`), логи прогонов, каталоги отдельных прогонов, дампы `bundle.json` и `raw_samples.jsonl`, виртуальные окружения, кэши, скомпилированные классы, скриншоты, отчеты, статьи и другие документы. В репозитории хранятся табличные наборы данных, обученные модели, метрики, конфигурации и исходный код, необходимые для изучения и использования результатов.

## Запуск

Итоговый пакет инференса использует Python 3.14 и зафиксированное окружение из `configs/heaphero_hh12/requirements-lock.txt`. Команды выполняются из корня репозитория:

```bash
python -m pip install -r configs/heaphero_hh12/requirements-lock.txt
python models/heaphero_hh12/predict.py --model logreg_xgboost --input datasets/heaphero/evaluation/features_old228.csv --output predictions.csv
```

Поддерживаются псевдонимы моделей `logreg`, `logreg_xgboost`, `logreg_random_forest` и `logreg_catboost`; полные идентификаторы моделей также принимаются. Флаг `--jsonl` позволяет записать результат в формате JSONL вместо CSV. Входная таблица должна содержать 12 колонок, перечисленных в `models/heaphero_hh12/config/feature_columns.json`; при наличии колонки `sample_id` она используется как идентификатор строки. Выходные колонки: `sample_id`, `model_id`, `probability`, `threshold`, `prediction` и `verdict`.

Другие файлы требований:

- `configs/requirements_ml_research.txt` - исследовательская библиотека, эксперименты и тесты.
- `configs/requirements_training.txt` - окружение обучения для пайплайнов clean-419 и corrected-444.
- `python/telemetry/requirements.txt` - стенд телеметрии на Python.
- `configs/load_robust/requirements-lock.txt` - окружение пакета load-robust v3.
- `configs/heaphero_compact/environment.json` и `configs/heaphero_hh12/environment.json` - зафиксированные версии интерпретатора и библиотек.

Лаборатория телеметрии на Java представляет собой проект Gradle в `java/jvm_telemetry_lab/` (`build.gradle`, `settings.gradle`, `gradle.properties`, скрипты оболочки, исходный код в `java/src/` и скрипты запуска в `scripts/`). Файл сборки настраивает наборы исходников `java/src` и `java/test` и рассчитан на JDK 24 и Gradle 9.9 или новее. Приложения-сценарии расположены в `java/src/apps/`; appkit, сборщик телеметрии и прототипы детекторов - в `java/src/lab/`.

Исследовательские скрипты в `python/experiments/`, `python/heaphero/` и `python/ml_research/` являются архивными скриптами экспериментов из исходного рабочего пространства. Они сохраняют исходные предположения о путях к входным корпусам и не переписывались под структуру релиза. Поддерживаемой точкой входа для запуска опубликованных моделей является итоговый интерфейс инференса, приведенный выше, а `configs/` документирует определения признаков, пороги и протоколы, использованные в экспериментах.

## Примечания по воспроизводимости

- Все метрики рассчитаны при фиксированном пороге вероятности 0.5, если в таблице явно не указан другой порог или калиброванный вариант.
- Артефакты моделей представлены файлами scikit-learn/joblib, CatBoost и XGBoost JSON; JSON-файлы метаданных описывают признаки, параметры, пороги и обучающие корпуса.
- Дедупликация по SHA-256 применена к коду, наборам данных, моделям, метрикам и конфигурациям.
- Некоторые общие артефакты моделей находятся в одном каноническом тематическом каталоге. Итоговый пакет HEAPHERO-12 разрешает общие компоненты, как описано выше.
- Таблицы наборов данных сохраняют исходные имена колонок и идентификаторы сценариев из исходных пакетов.
