PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    province TEXT NOT NULL CHECK (province IN ('KDR','UZN','HLD','ZBL','BS')),
    region TEXT NOT NULL DEFAULT 'KDR' CHECK (region IN ('KDR','BLD','ZBL','UZN','HLD')),
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS site_dgs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id INTEGER NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
    capacity_text TEXT NOT NULL DEFAULT '',
    last_service_date TEXT,
    last_checkup_date TEXT,
    last_hours REAL,
    check_possible_second_dg INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS description_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS daily_activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_date TEXT NOT NULL,
    entry_date TEXT NOT NULL,
    day_type TEXT NOT NULL DEFAULT 'Working Day',
    shift TEXT NOT NULL DEFAULT 'Day',
    team_number INTEGER NOT NULL DEFAULT 1,
    visit_group_id TEXT,
    site_id INTEGER NOT NULL REFERENCES sites(id),
    dg_id INTEGER REFERENCES site_dgs(id) ON DELETE SET NULL,
    region TEXT NOT NULL DEFAULT 'KDR',
    activity_type TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Mechanical',
    description TEXT NOT NULL DEFAULT '',
    dg_hours REAL,
    out_of_province INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS activity_performers (
    activity_id INTEGER NOT NULL REFERENCES daily_activities(id) ON DELETE CASCADE,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    PRIMARY KEY (activity_id, employee_id)
);

CREATE TABLE IF NOT EXISTS item_catalog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT 'pcs'
);

CREATE TABLE IF NOT EXISTS activity_items_used (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id INTEGER NOT NULL REFERENCES daily_activities(id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES item_catalog(id),
    qty REAL NOT NULL DEFAULT 1,
    item_condition TEXT NOT NULL DEFAULT 'New',
    direction TEXT NOT NULL DEFAULT 'Installed',
    tag TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS used_parts_store (
    item_id INTEGER NOT NULL REFERENCES item_catalog(id),
    item_condition TEXT NOT NULL,
    qty REAL NOT NULL DEFAULT 0 CHECK (qty >= 0),
    PRIMARY KEY (item_id, item_condition)
);

CREATE TABLE IF NOT EXISTS store_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES item_catalog(id),
    item_condition TEXT NOT NULL,
    delta REAL NOT NULL,
    activity_id INTEGER,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS report_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    section TEXT NOT NULL CHECK (section IN ('top_issue','crq','key_target','project')),
    entry_date TEXT NOT NULL,
    col1 TEXT NOT NULL DEFAULT '',
    col2 TEXT NOT NULL DEFAULT '',
    col3 TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS calendar_days (
    day TEXT PRIMARY KEY,
    kind TEXT NOT NULL DEFAULT 'official_holiday'
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_act_date ON daily_activities(activity_date);
CREATE INDEX IF NOT EXISTS ix_act_site ON daily_activities(site_id, activity_date);
CREATE INDEX IF NOT EXISTS ix_dgs_site ON site_dgs(site_id);
CREATE INDEX IF NOT EXISTS ix_items_used_act ON activity_items_used(activity_id);
CREATE INDEX IF NOT EXISTS ix_report_section ON report_entries(section, entry_date);
