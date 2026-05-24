-- ── ENUM types (must be declared before tables that use them) ─
CREATE TYPE holder_status AS ENUM ('FACTORY', 'STOCK', 'PHARMACY', 'DISPENSED');
 
CREATE TYPE prescription_status AS ENUM ('NOT-DISPENSED', 'DISPENSED');
 
CREATE TYPE dispensing_status AS ENUM ('PARTIALLY-DISPENSED', 'DISPENSED');
 
CREATE TYPE stream_type AS ENUM (
    'medicine_production',
    'stock_order',
    'factory_transfer',
    'pharmacy_order',
    'stock_transfer',
    'prescription',
    'dispensing'
);
 
CREATE TYPE severity_level AS ENUM ('low', 'medium', 'high', 'critical');
 
CREATE TYPE flagged_status AS ENUM ('OPEN', 'REVIEWED', 'RESOLVED', 'FALSE_POSITIVE');
 

-- ============================================================
-- SECTION 1: REGISTRY TABLES
-- ============================================================

CREATE TABLE IF NOT EXISTS factories (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL
);
 
CREATE TABLE IF NOT EXISTS stocks (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL
);
 
CREATE TABLE IF NOT EXISTS pharmacies (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL
);
 
CREATE TABLE IF NOT EXISTS patients (
    id          SERIAL PRIMARY KEY,
    ssn         VARCHAR(50)  NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL
);
 
CREATE TABLE IF NOT EXISTS physicians (
    id          SERIAL PRIMARY KEY,
    ssn         VARCHAR(50)  NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL
);
 
CREATE TABLE IF NOT EXISTS medicines (
    id                            SERIAL PRIMARY KEY,
    name                          VARCHAR(255) NOT NULL UNIQUE,
    effective_ingredient          VARCHAR(255) NOT NULL,
    description_and_primary_usage TEXT,
    max_number_per_patient        SMALLINT     NOT NULL,
    max_number_per_stock          INTEGER      NOT NULL,
    max_number_per_pharmacy       SMALLINT     NOT NULL,
    CONSTRAINT chk_max_patient  CHECK (max_number_per_patient  > 0),
    CONSTRAINT chk_max_stock    CHECK (max_number_per_stock    > 0),
    CONSTRAINT chk_max_pharmacy CHECK (max_number_per_pharmacy > 0)
);
 
CREATE TABLE IF NOT EXISTS medicine_target_diseases (
    id          SERIAL PRIMARY KEY,
    medicine_id INTEGER NOT NULL,
    disease     VARCHAR(255) NOT NULL,
    CONSTRAINT uq_med_disease    UNIQUE (medicine_id, disease),
    CONSTRAINT fk_mtd_medicine   FOREIGN KEY (medicine_id) REFERENCES medicines (id) ON DELETE CASCADE
);

-- ============================================================
-- SECTION 2: SUPPLY CHAIN — STREAM TABLES
-- ============================================================
 
CREATE TABLE IF NOT EXISTS master_cartons (
    id              SERIAL PRIMARY KEY,
    serial_number   VARCHAR(255)   NOT NULL UNIQUE,
    medicine_id     INTEGER        NOT NULL,
    factory_id      INTEGER        NOT NULL,
    production_date DATE           NOT NULL,
    expiry_date     DATE           NOT NULL,
    quantity        SMALLINT       NOT NULL,
    current_holder  holder_status  NOT NULL DEFAULT 'FACTORY',
    CONSTRAINT chk_mc_quantity CHECK (quantity > 0),
    CONSTRAINT fk_mc_medicine  FOREIGN KEY (medicine_id) REFERENCES medicines (id),
    CONSTRAINT fk_mc_factory   FOREIGN KEY (factory_id)  REFERENCES factories (id)
);
 
CREATE INDEX idx_mc_serial_number ON master_cartons (serial_number);
CREATE INDEX idx_mc_medicine ON master_cartons (medicine_id);
CREATE INDEX idx_mc_factory  ON master_cartons (factory_id);
CREATE INDEX idx_mc_holder   ON master_cartons (current_holder);
CREATE INDEX idx_mc_expiry   ON master_cartons (expiry_date);
 
 
CREATE TABLE IF NOT EXISTS stock_orders (
    id          SERIAL PRIMARY KEY,
    order_id    VARCHAR(100) NOT NULL UNIQUE,
    stock_id    INTEGER      NOT NULL,
    factory_id  INTEGER      NOT NULL,
    medicine_id INTEGER      NOT NULL,
    quantity    INTEGER      NOT NULL,
    order_date  DATE         NOT NULL,
    CONSTRAINT chk_so_quantity CHECK (quantity > 0),
    CONSTRAINT fk_so_stock     FOREIGN KEY (stock_id)    REFERENCES stocks    (id),
    CONSTRAINT fk_so_factory   FOREIGN KEY (factory_id)  REFERENCES factories (id),
    CONSTRAINT fk_so_medicine  FOREIGN KEY (medicine_id) REFERENCES medicines (id)
);
 
CREATE INDEX idx_so_stock    ON stock_orders (stock_id);
CREATE INDEX idx_so_factory  ON stock_orders (factory_id);
CREATE INDEX idx_so_medicine ON stock_orders (medicine_id);
CREATE INDEX idx_so_order_id ON stock_orders (order_id);
 
 
CREATE TABLE IF NOT EXISTS factory_transfers (
    id            SERIAL PRIMARY KEY,
    order_id      VARCHAR(100) NOT NULL,
    quantity      INTEGER      NOT NULL,
    transfer_date DATE         NOT NULL,
    CONSTRAINT chk_ft_quantity CHECK (quantity > 0)
);
 
CREATE INDEX idx_ft_order ON factory_transfers (order_id);
 
 
CREATE TABLE IF NOT EXISTS factory_transfer_cartons (
    transfer_id INTEGER NOT NULL,
    carton_id   INTEGER NOT NULL,
    PRIMARY KEY (transfer_id, carton_id),
    CONSTRAINT fk_ftc_transfer FOREIGN KEY (transfer_id) REFERENCES factory_transfers (id),
    CONSTRAINT fk_ftc_carton   FOREIGN KEY (carton_id)   REFERENCES master_cartons    (id)
);
 
 
CREATE TABLE IF NOT EXISTS pharmacy_orders (
    id          SERIAL PRIMARY KEY,
    order_id    VARCHAR(100) NOT NULL UNIQUE,
    pharmacy_id INTEGER      NOT NULL,
    stock_id    INTEGER      NOT NULL,
    medicine_id INTEGER      NOT NULL,
    quantity    INTEGER      NOT NULL,
    order_date  DATE         NOT NULL,
    CONSTRAINT chk_po_quantity CHECK (quantity > 0),
    CONSTRAINT fk_po_pharmacy  FOREIGN KEY (pharmacy_id) REFERENCES pharmacies (id),
    CONSTRAINT fk_po_stock     FOREIGN KEY (stock_id)    REFERENCES stocks     (id),
    CONSTRAINT fk_po_medicine  FOREIGN KEY (medicine_id) REFERENCES medicines  (id)
);
 
CREATE INDEX idx_po_pharmacy ON pharmacy_orders (pharmacy_id);
CREATE INDEX idx_po_stock    ON pharmacy_orders (stock_id);
CREATE INDEX idx_po_medicine ON pharmacy_orders (medicine_id);
CREATE INDEX idx_po_order_id ON pharmacy_orders (order_id);
 
 
CREATE TABLE IF NOT EXISTS stock_transfers (
    id            SERIAL PRIMARY KEY,
    order_id      VARCHAR(100) NOT NULL,
    quantity      INTEGER      NOT NULL,
    transfer_date DATE         NOT NULL,
    CONSTRAINT chk_st_quantity CHECK (quantity > 0)
);
 
CREATE INDEX idx_st_order ON stock_transfers (order_id);
 
 
CREATE TABLE IF NOT EXISTS stock_transfer_cartons (
    transfer_id INTEGER NOT NULL,
    carton_id   INTEGER NOT NULL,
    PRIMARY KEY (transfer_id, carton_id),
    CONSTRAINT fk_stc_transfer FOREIGN KEY (transfer_id) REFERENCES stock_transfers (id),
    CONSTRAINT fk_stc_carton   FOREIGN KEY (carton_id)   REFERENCES master_cartons  (id)
);
 
 
CREATE TABLE IF NOT EXISTS prescriptions (
    id              SERIAL PRIMARY KEY,
    prescription_id VARCHAR(100)         NOT NULL UNIQUE,
    creation_date   DATE                 NOT NULL,
    expiry_date     DATE                 NOT NULL,
    status          prescription_status  NOT NULL DEFAULT 'NOT-DISPENSED',
    patient_id      INTEGER              NOT NULL,
    physician_id    INTEGER              NOT NULL,
    medicine_id     INTEGER              NOT NULL,
    frequency       SMALLINT             NOT NULL,
    CONSTRAINT chk_rx_frequency CHECK (frequency > 0),
    CONSTRAINT fk_rx_patient    FOREIGN KEY (patient_id)   REFERENCES patients   (id),
    CONSTRAINT fk_rx_physician  FOREIGN KEY (physician_id) REFERENCES physicians  (id),
    CONSTRAINT fk_rx_medicine   FOREIGN KEY (medicine_id)  REFERENCES medicines   (id)
);
 
CREATE INDEX idx_rx_patient   ON prescriptions (patient_id);
CREATE INDEX idx_rx_physician ON prescriptions (physician_id);
CREATE INDEX idx_rx_medicine  ON prescriptions (medicine_id);
CREATE INDEX idx_rx_status    ON prescriptions (status);
CREATE INDEX idx_rx_expiry    ON prescriptions (expiry_date);
 
 
CREATE TABLE IF NOT EXISTS dispensing_events (
    id              SERIAL PRIMARY KEY,
    pharmacy_id     INTEGER           NOT NULL,
    prescription_id INTEGER           NOT NULL,
    patient_id      INTEGER           NOT NULL,
    medicine_id     INTEGER           NOT NULL,
    frequency       SMALLINT          NOT NULL,
    status          dispensing_status NOT NULL,
    CONSTRAINT chk_de_frequency CHECK (frequency > 0),
    CONSTRAINT fk_de_pharmacy     FOREIGN KEY (pharmacy_id)     REFERENCES pharmacies    (id),
    CONSTRAINT fk_de_prescription FOREIGN KEY (prescription_id) REFERENCES prescriptions (id),
    CONSTRAINT fk_de_patient      FOREIGN KEY (patient_id)      REFERENCES patients      (id),
    CONSTRAINT fk_de_medicine     FOREIGN KEY (medicine_id)     REFERENCES medicines     (id)
);
 
CREATE INDEX idx_de_pharmacy     ON dispensing_events (pharmacy_id);
CREATE INDEX idx_de_prescription ON dispensing_events (prescription_id);
CREATE INDEX idx_de_patient      ON dispensing_events (patient_id);
CREATE INDEX idx_de_medicine     ON dispensing_events (medicine_id);
 
 
CREATE TABLE IF NOT EXISTS dispensing_event_cartons (
    dispensing_id INTEGER NOT NULL,
    carton_id     INTEGER NOT NULL,
    PRIMARY KEY (dispensing_id, carton_id),
    CONSTRAINT fk_dec_dispensing FOREIGN KEY (dispensing_id) REFERENCES dispensing_events (id),
    CONSTRAINT fk_dec_carton     FOREIGN KEY (carton_id)     REFERENCES master_cartons    (id)
);

-- ============================================================
-- SECTION 3: CARTON CUSTODY & PATIENT TRACKING
-- ============================================================
 
CREATE TABLE IF NOT EXISTS carton_custody (
    id          SERIAL PRIMARY KEY,
    ssn         VARCHAR(255) NOT NULL UNIQUE,
    factory_id  INTEGER      NOT NULL,
    stock_id    INTEGER,
    pharmacy_id INTEGER,
    CONSTRAINT fk_cc_carton   FOREIGN KEY (ssn)         REFERENCES master_cartons (serial_number),
    CONSTRAINT fk_cc_factory  FOREIGN KEY (factory_id)  REFERENCES factories      (id),
    CONSTRAINT fk_cc_stock    FOREIGN KEY (stock_id)    REFERENCES stocks         (id),
    CONSTRAINT fk_cc_pharmacy FOREIGN KEY (pharmacy_id) REFERENCES pharmacies     (id)
);
 
CREATE INDEX idx_cc_factory  ON carton_custody (factory_id);
CREATE INDEX idx_cc_stock    ON carton_custody (stock_id);
CREATE INDEX idx_cc_pharmacy ON carton_custody (pharmacy_id);
 
 
CREATE TABLE IF NOT EXISTS carton_patients (
    id         SERIAL PRIMARY KEY,
    ssn        VARCHAR(255) NOT NULL,
    patient_id INTEGER      NOT NULL,
    CONSTRAINT uq_carton_patient UNIQUE (ssn, patient_id),
    CONSTRAINT fk_cp_carton      FOREIGN KEY (ssn)        REFERENCES master_cartons (serial_number),
    CONSTRAINT fk_cp_patient     FOREIGN KEY (patient_id) REFERENCES patients       (id)
);
 
CREATE INDEX idx_cp_patient ON carton_patients (patient_id);
 
 
-- ============================================================
-- SECTION 4: FRAUD TABLES (header + lines)
-- ============================================================
 
CREATE TABLE IF NOT EXISTS flagged_events (
    id           SERIAL PRIMARY KEY,
    stream_type  stream_type    NOT NULL,
    stream_id    INTEGER        NOT NULL,
    fraud_score  NUMERIC(4, 3)  NOT NULL,
    max_severity severity_level NOT NULL,
    status       flagged_status NOT NULL DEFAULT 'OPEN',
    reviewed_by  VARCHAR(100),
    reviewed_at  TIMESTAMP,
    notes        TEXT,
    created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_flagged_event  UNIQUE (stream_type, stream_id),
    CONSTRAINT chk_fraud_score   CHECK  (fraud_score >= 0 AND fraud_score <= 1)
);
 
CREATE INDEX idx_fe_severity ON flagged_events (max_severity);
CREATE INDEX idx_fe_status   ON flagged_events (status);
CREATE INDEX idx_fe_created  ON flagged_events (created_at);
CREATE INDEX idx_fe_type     ON flagged_events (stream_type);
 
 
CREATE TABLE IF NOT EXISTS event_flags (
    id               SERIAL PRIMARY KEY,
    flagged_event_id INTEGER        NOT NULL,
    rule_id          VARCHAR(20)    NOT NULL,
    severity         severity_level NOT NULL,
    evidence         JSONB,
    CONSTRAINT fk_ef_flagged_event FOREIGN KEY (flagged_event_id)
        REFERENCES flagged_events (id) ON DELETE CASCADE
);
 
CREATE INDEX idx_ef_flagged_event ON event_flags (flagged_event_id);
CREATE INDEX idx_ef_rule          ON event_flags (rule_id);
CREATE INDEX idx_ef_severity      ON event_flags (severity);
 








