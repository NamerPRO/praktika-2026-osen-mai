-- Схема SQLite для хранения результатов прогонов стенда LEAKLAB.
--
-- Принципы:
--   * сырые сэмплы телеметрии хранятся дословно (TEXT с исходным JSON) и НИКОГДА
--     не теряют поля; дублирующие колонки seq/t нужны только для индексов и
--     быстрых выборок;
--   * документы (bundle/result) сохраняются целиком вместе с sha256;
--   * агрегаты детектора вынесены в отдельные колонки для быстрых запросов,
--     но полный JSON остаётся в *_json.

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------------ каталог
CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id             TEXT PRIMARY KEY,
    scenario_type           TEXT NOT NULL,
    scenario_class          TEXT,
    entrypoint              TEXT,
    description             TEXT,
    combination             TEXT,
    expected_growth_pattern TEXT,
    metadata_json           TEXT NOT NULL,
    catalog_version         TEXT
);

CREATE TABLE IF NOT EXISTS scenario_leak_types (
    scenario_id TEXT NOT NULL,
    leak_type   TEXT NOT NULL,
    PRIMARY KEY (scenario_id, leak_type),
    FOREIGN KEY (scenario_id) REFERENCES scenarios (scenario_id) ON DELETE CASCADE
);

-- ------------------------------------------------------------------- прогоны
CREATE TABLE IF NOT EXISTS runs (
    run_id      TEXT PRIMARY KEY,
    scenario_id TEXT,
    block_id    TEXT,
    app_id      TEXT,
    started_at  TEXT,
    finished_at TEXT,
    status      TEXT,
    seed        INTEGER,
    host        TEXT,
    container   TEXT,
    exit_code   INTEGER,
    image       TEXT,
    notes       TEXT,
    FOREIGN KEY (scenario_id) REFERENCES scenarios (scenario_id)
);

CREATE INDEX IF NOT EXISTS idx_runs_scenario ON runs (scenario_id);

-- Сырые сэмплы: sample_json — дословный JSON сэмпла из /telemetry/samples.
CREATE TABLE IF NOT EXISTS run_telemetry_raw (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      TEXT NOT NULL,
    seq         INTEGER,
    t           REAL,
    sample_json TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_raw_run_seq ON run_telemetry_raw (run_id, seq);

-- Документы пакета телеметрии (bundle.json и т.п.).
CREATE TABLE IF NOT EXISTS bundle_documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      TEXT NOT NULL,
    path        TEXT,
    sha256      TEXT,
    bytes       INTEGER,
    captured_at TEXT,
    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bundle_run ON bundle_documents (run_id);

-- ------------------------------------------------------------------ детектор
CREATE TABLE IF NOT EXISTS detector_results (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id           TEXT NOT NULL,
    detector_version TEXT,
    verdict          TEXT,
    path_used        TEXT,
    k                INTEGER,
    score            REAL,
    s_g1             REAL,
    s_g2             REAL,
    f0               REAL,
    f1               REAL,
    f2               REAL,
    global_status    TEXT,
    stage2_run       INTEGER,
    stage2_reason    TEXT,
    result_json      TEXT NOT NULL,
    created_at       TEXT,
    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_detector_results_run ON detector_results (run_id);

CREATE TABLE IF NOT EXISTS detector_channels (
    run_id       TEXT NOT NULL,
    channel      TEXT NOT NULL,
    status       TEXT,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (run_id, channel),
    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS detector_candidates (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT NOT NULL,
    channel      TEXT NOT NULL,
    object_class TEXT,
    metric_json  TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_candidates_run ON detector_candidates (run_id, channel);

CREATE TABLE IF NOT EXISTS detector_documents (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    path   TEXT,
    sha256 TEXT,
    bytes  INTEGER,
    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

-- --------------------------------------------------------------- наблюдения
CREATE TABLE IF NOT EXISTS collection_events (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id   TEXT NOT NULL,
    severity TEXT,
    code     TEXT,
    message  TEXT,
    t        REAL,
    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_events_run ON collection_events (run_id);

-- ------------------------------------------------------------- калибровка
CREATE TABLE IF NOT EXISTS calibration (
    name         TEXT PRIMARY KEY,
    payload_json TEXT NOT NULL,
    sha256       TEXT,
    created_at   TEXT,
    notes        TEXT
);
