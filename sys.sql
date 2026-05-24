-- ============================================================
-- SECTION 1: REGISTRY TABLES
-- ============================================================
 
CREATE TABLE IF NOT EXISTS factories (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL,
) COMMENT 'Registered medicine manufacturers';
 
 
CREATE TABLE IF NOT EXISTS stocks (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL,
) COMMENT 'Registered medicine warehouses / distributors';
 
 
CREATE TABLE IF NOT EXISTS pharmacies (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(255) NOT NULL UNIQUE,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL,
) COMMENT 'Registered pharmacies';
 
 
CREATE TABLE IF NOT EXISTS patients (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ssn         VARCHAR(50)  NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL,
) COMMENT 'Registered patients';
 
 
CREATE TABLE IF NOT EXISTS physicians (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ssn         VARCHAR(50)  NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    governorate VARCHAR(100) NOT NULL,
    region      VARCHAR(100) NOT NULL,
) COMMENT 'Registered physicians';
 
 
CREATE TABLE IF NOT EXISTS medicines (
    id                            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name                          VARCHAR(255) NOT NULL UNIQUE,
    effective_ingredient          VARCHAR(255) NOT NULL,
    description_and_primary_usage TEXT,
    max_number_per_patient        SMALLINT UNSIGNED NOT NULL COMMENT 'Max cans a patient may receive',
    max_number_per_stock          INT UNSIGNED      NOT NULL COMMENT 'Max cartons a stock may hold',
    max_number_per_pharmacy       SMALLINT UNSIGNED NOT NULL COMMENT 'Max cartons a pharmacy may hold',
) COMMENT 'Registered medicine types (catalogue)';
 
 
CREATE TABLE IF NOT EXISTS medicine_target_diseases (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    medicine_id INT UNSIGNED NOT NULL,
    disease     VARCHAR(255) NOT NULL,
    UNIQUE KEY uq_med_disease (medicine_id, disease),
    CONSTRAINT fk_mtd_medicine FOREIGN KEY (medicine_id) REFERENCES medicines (id) ON DELETE CASCADE
) COMMENT 'Target diseases per medicine (1-to-many)';
 
 
-- ============================================================
-- SECTION 2: SUPPLY CHAIN — STREAM TABLES
-- ============================================================
 
-- ── Topic: medicine_production ────────────────────────────────
-- Each row = one master-carton produced by a factory.
-- quantity field = number of medicine units inside the carton.
CREATE TABLE IF NOT EXISTS master_cartons (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    serial_number   VARCHAR(255) NOT NULL UNIQUE  COMMENT 'Globally unique carton SSN',
    medicine_id     INT UNSIGNED NOT NULL,
    factory_id      INT UNSIGNED NOT NULL,
    production_date DATE         NOT NULL,
    expiry_date     DATE         NOT NULL,
    quantity        SMALLINT UNSIGNED NOT NULL     COMMENT 'Medicine units inside this carton',
    current_holder  ENUM('FACTORY','STOCK','PHARMACY','DISPENSED') NOT NULL DEFAULT 'FACTORY' COMMENT 'Updated on each transfer/dispense',
    
    INDEX idx_mc_medicine (medicine_id),
    INDEX idx_mc_factory  (factory_id),
    INDEX idx_mc_holder   (current_holder),
    INDEX idx_mc_expiry   (expiry_date),
    CONSTRAINT fk_mc_medicine FOREIGN KEY (medicine_id) REFERENCES medicines (id),
    CONSTRAINT fk_mc_factory  FOREIGN KEY (factory_id)  REFERENCES factories (id)
) COMMENT 'Topic: medicine_production — one row per master-carton created';
 
 
-- ── Topic: stock_orders ───────────────────────────────────────
-- Stock requests cartons from a factory.
-- Fulfilled when the matching factory_transfers event arrives.
CREATE TABLE IF NOT EXISTS stock_orders (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id         VARCHAR(100) NOT NULL UNIQUE  COMMENT 'Business order ID from stream',
    stock_id         INT UNSIGNED NOT NULL,
    factory_id       INT UNSIGNED NOT NULL,
    medicine_id      INT UNSIGNED NOT NULL,
    quantity         INT UNSIGNED NOT NULL,
    order_date       DATE         NOT NULL,
    
    INDEX idx_so_stock    (stock_id),
    INDEX idx_so_factory  (factory_id),
    INDEX idx_so_medicine (medicine_id),
    INDEX idx_so_order_id (order_id),
    CONSTRAINT fk_so_stock    FOREIGN KEY (stock_id)    REFERENCES stocks    (id),
    CONSTRAINT fk_so_factory  FOREIGN KEY (factory_id)  REFERENCES factories (id),
    CONSTRAINT fk_so_medicine FOREIGN KEY (medicine_id) REFERENCES medicines (id)
) COMMENT 'Topic: stock_orders — stock requests cartons from factory';
 
 
-- ── Topic: factory_transfers ──────────────────────────────────
-- Factory ships specific cartons (ssn_list) to a stock.
-- Fulfils a stock_orders row via order_id.
CREATE TABLE IF NOT EXISTS factory_transfers (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id         VARCHAR(100) NOT NULL          COMMENT 'References stock_orders.order_id',
    quantity         INT UNSIGNED NOT NULL,
    transfer_date    DATE         NOT NULL,
 
    INDEX idx_ft_order    (order_id)
) COMMENT 'Topic: factory_transfers — factory ships cartons to stock';
 
 
-- Explicit carton list per factory transfer (from ssn_list in stream)
CREATE TABLE IF NOT EXISTS factory_transfer_cartons (
    transfer_id   INT UNSIGNED  NOT NULL,
    carton_id     INT UNSIGNED  NOT NULL,
    PRIMARY KEY (transfer_id, carton_id),
    CONSTRAINT fk_ftc_transfer FOREIGN KEY (transfer_id) REFERENCES factory_transfers (id),
    CONSTRAINT fk_ftc_carton   FOREIGN KEY (carton_id)   REFERENCES master_cartons    (id)
) COMMENT 'Which cartons (by SSN) were included in each factory transfer';
 
 
-- ── Topic: pharmacy_orders ────────────────────────────────────
-- Pharmacy requests cartons from a stock.
CREATE TABLE IF NOT EXISTS pharmacy_orders (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id         VARCHAR(100) NOT NULL UNIQUE,
    pharmacy_id      INT UNSIGNED NOT NULL,
    stock_id         INT UNSIGNED NOT NULL,
    medicine_id      INT UNSIGNED NOT NULL,
    quantity         INT UNSIGNED NOT NULL,
    order_date       DATE         NOT NULL,
 
    INDEX idx_po_pharmacy (pharmacy_id),
    INDEX idx_po_stock    (stock_id),
    INDEX idx_po_medicine (medicine_id),
    INDEX idx_po_order_id (order_id),
    CONSTRAINT fk_po_pharmacy FOREIGN KEY (pharmacy_id) REFERENCES pharmacies (id),
    CONSTRAINT fk_po_stock    FOREIGN KEY (stock_id)    REFERENCES stocks     (id),
    CONSTRAINT fk_po_medicine FOREIGN KEY (medicine_id) REFERENCES medicines  (id)
) COMMENT 'Topic: pharmacy_orders — pharmacy requests cartons from stock';
 
 
-- ── Topic: stock_transfers ────────────────────────────────────
-- Stock ships specific cartons (ssn_list) to a pharmacy.
CREATE TABLE IF NOT EXISTS stock_transfers (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id         VARCHAR(100) NOT NULL          COMMENT 'References pharmacy_orders.order_id',
    quantity         INT UNSIGNED NOT NULL,
    transfer_date    DATE         NOT NULL,
 
    INDEX idx_st_order    (order_id)
) COMMENT 'Topic: stock_transfers — stock ships cartons to pharmacy';
 
 
-- Explicit carton list per stock transfer (from ssn_list in stream)
CREATE TABLE IF NOT EXISTS stock_transfer_cartons (
    transfer_id   INT UNSIGNED NOT NULL,
    carton_id     INT UNSIGNED NOT NULL,
    PRIMARY KEY (transfer_id, carton_id),
    CONSTRAINT fk_stc_transfer FOREIGN KEY (transfer_id) REFERENCES stock_transfers (id),
    CONSTRAINT fk_stc_carton   FOREIGN KEY (carton_id)   REFERENCES master_cartons  (id)
) COMMENT 'Which cartons (by SSN) were included in each stock transfer';
 
 
-- ── Topic: patient-prescription-generation ───────────────────
CREATE TABLE IF NOT EXISTS prescriptions (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    prescription_id VARCHAR(100) NOT NULL UNIQUE,
    creation_date   DATE NOT NULL,
    expiry_date     DATE NOT NULL,
    status          ENUM('NOT-DISPENSED','DISPENSED') NOT NULL DEFAULT 'NOT-DISPENSED',
    patient_id      INT UNSIGNED NOT NULL,
    physician_id    INT UNSIGNED NOT NULL,
    medicine_id     INT UNSIGNED NOT NULL,
    frequency       TINYINT UNSIGNED NOT NULL      COMMENT 'Number of medicine units prescribed',
 
    INDEX idx_rx_patient   (patient_id),
    INDEX idx_rx_physician (physician_id),
    INDEX idx_rx_medicine  (medicine_id),
    INDEX idx_rx_status    (status),
    INDEX idx_rx_expiry    (expiry_date),
    CONSTRAINT fk_rx_patient   FOREIGN KEY (patient_id)   REFERENCES patients   (id),
    CONSTRAINT fk_rx_physician FOREIGN KEY (physician_id) REFERENCES physicians  (id),
    CONSTRAINT fk_rx_medicine  FOREIGN KEY (medicine_id)  REFERENCES medicines   (id)
) COMMENT 'Topic: patient-prescription-generation';
 
 
-- ── Topic: patient-prescription-dispensing ───────────────────
-- Pharmacy dispenses cartons (ssn_list) against a prescription.
CREATE TABLE IF NOT EXISTS dispensing_events (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    pharmacy_id     INT UNSIGNED NOT NULL,
    prescription_id INT UNSIGNED NOT NULL,
    patient_id      INT UNSIGNED NOT NULL,
    medicine_id     INT UNSIGNED NOT NULL,
    frequency       TINYINT UNSIGNED NOT NULL      COMMENT 'Units dispensed in this event',
    status          ENUM('PARTIALLY-DISPENSED','DISPENSED') NOT NULL,
 
    INDEX idx_de_pharmacy     (pharmacy_id),
    INDEX idx_de_prescription (prescription_id),
    INDEX idx_de_patient      (patient_id),
    INDEX idx_de_medicine     (medicine_id),
    CONSTRAINT fk_de_pharmacy     FOREIGN KEY (pharmacy_id)     REFERENCES pharmacies    (id),
    CONSTRAINT fk_de_prescription FOREIGN KEY (prescription_id) REFERENCES prescriptions (id),
    CONSTRAINT fk_de_patient      FOREIGN KEY (patient_id)      REFERENCES patients      (id),
    CONSTRAINT fk_de_medicine     FOREIGN KEY (medicine_id)     REFERENCES medicines     (id)
) COMMENT 'Topic: patient-prescription-dispensing — header row';
 
 
-- Explicit carton list per dispensing event (from ssn_list in stream)
CREATE TABLE IF NOT EXISTS dispensing_event_cartons (
    dispensing_id INT UNSIGNED NOT NULL,
    carton_id     INT UNSIGNED NOT NULL,
    PRIMARY KEY (dispensing_id, carton_id),
    CONSTRAINT fk_dec_dispensing FOREIGN KEY (dispensing_id) REFERENCES dispensing_events (id),
    CONSTRAINT fk_dec_carton     FOREIGN KEY (carton_id)     REFERENCES master_cartons    (id)
) COMMENT 'Which cartons (by SSN) were dispensed in each dispensing event';
 
 
-- ============================================================
-- SECTION 3: CARTON CUSTODY & PATIENT TRACKING
-- ============================================================
 
-- Tracks the full custody chain for each carton SSN:
-- populated progressively as factory_transfers and stock_transfers arrive.
-- factory_id is set at production, stock_id on factory_transfer,
-- pharmacy_id on stock_transfer.
CREATE TABLE IF NOT EXISTS carton_custody (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ssn         VARCHAR(255) NOT NULL UNIQUE       COMMENT 'master_cartons.serial_number',
    factory_id  INT UNSIGNED NOT NULL,
    stock_id    INT UNSIGNED                       COMMENT 'NULL until factory_transfers received',
    pharmacy_id INT UNSIGNED                       COMMENT 'NULL until stock_transfers received',
 
    INDEX idx_cc_factory  (factory_id),
    INDEX idx_cc_stock    (stock_id),
    INDEX idx_cc_pharmacy (pharmacy_id),
    CONSTRAINT fk_cc_carton   FOREIGN KEY (ssn)         REFERENCES master_cartons (serial_number),
    CONSTRAINT fk_cc_factory  FOREIGN KEY (factory_id)  REFERENCES factories      (id),
    CONSTRAINT fk_cc_stock    FOREIGN KEY (stock_id)    REFERENCES stocks         (id),
    CONSTRAINT fk_cc_pharmacy FOREIGN KEY (pharmacy_id) REFERENCES pharmacies     (id)
) COMMENT 'Full custody chain per carton SSN: factory → stock → pharmacy';
 
 
-- Records which patient received medicine from which carton.
-- Populated when dispensing_event_cartons row is inserted.
CREATE TABLE IF NOT EXISTS carton_patients (
    id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ssn        VARCHAR(255) NOT NULL               COMMENT 'master_cartons.serial_number',
    patient_id INT UNSIGNED NOT NULL,
 
    UNIQUE KEY uq_carton_patient (ssn, patient_id),
    INDEX idx_cp_patient (patient_id),
    CONSTRAINT fk_cp_carton  FOREIGN KEY (ssn)        REFERENCES master_cartons (serial_number),
    CONSTRAINT fk_cp_patient FOREIGN KEY (patient_id) REFERENCES patients       (id)
) COMMENT 'Which patient received medicine from each carton SSN';
 


-- ============================================================
-- SECTION 4: FRAUD TABLES (header + lines)
-- ============================================================
 
-- One row per stream event that triggered at least one fraud rule.
-- stream_type + stream_id identify which stream table row this relates to.
-- No FK constraint (polymorphic association by design).

 CREATE TABLE IF NOT EXISTS flagged_events (
    id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    stream_type   ENUM(
                     'medicine_production',
                     'stock_order',
                     'factory_transfer',
                     'pharmacy_order',
                     'stock_transfer',
                     'prescription',
                     'dispensing'
                 ) NOT NULL                        COMMENT 'Identifies which stream table to look up',
    stream_id    INT UNSIGNED NOT NULL             COMMENT 'PK in the corresponding stream table',
    fraud_score  DECIMAL(4,3) NOT NULL             COMMENT 'Aggregate score across all flags (0-1)',
    max_severity ENUM('low','medium','high','critical') NOT NULL,
    status       ENUM('OPEN','REVIEWED','RESOLVED','FALSE_POSITIVE') NOT NULL DEFAULT 'OPEN',
    reviewed_by  VARCHAR(100),
    reviewed_at  DATETIME,
    notes        TEXT,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 
    UNIQUE KEY uq_flagged_event (stream_type, stream_id),
    INDEX idx_fe_severity (max_severity),
    INDEX idx_fe_status   (status),
    INDEX idx_fe_created  (created_at),
    INDEX idx_fe_type     (stream_type)
) COMMENT 'One row per stream event with at least one fraud flag';
 
 
-- One row per rule that fired on a flagged event.
CREATE TABLE IF NOT EXISTS event_flags (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    flagged_event_id INT UNSIGNED NOT NULL,
    rule_id          VARCHAR(20)  NOT NULL         COMMENT 'e.g. MC-001, FS-002',
    severity         ENUM('low','medium','high','critical') NOT NULL,
    evidence         JSON                          COMMENT 'Structured evidence from rule engine',

    INDEX idx_ef_flagged_event (flagged_event_id),
    INDEX idx_ef_rule          (rule_id),
    INDEX idx_ef_severity      (severity),
    CONSTRAINT fk_ef_flagged_event
        FOREIGN KEY (flagged_event_id) REFERENCES flagged_events (id)
        ON DELETE CASCADE
) COMMENT 'One row per rule that fired — child of flagged_events';
