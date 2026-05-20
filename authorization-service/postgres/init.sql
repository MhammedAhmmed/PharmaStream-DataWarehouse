-- =========================
-- 1. ENTITIES (Identity Registry)
-- =========================
CREATE TABLE entities IF NOT EXISTS(
    entity_id   VARCHAR(100) PRIMARY KEY,
    entity_type VARCHAR(50) NOT NULL CHECK (
        entity_type IN ('factory', 'stock', 'pharmacy', 'physician')
    ),
    public_key  TEXT NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- 2. NONCES (Replay Protection)
-- =========================
CREATE TABLE nonces IF NOT EXISTS(
    entity_id VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
    nonce     VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (entity_id, nonce)
);

-- -- =========================
-- -- 3. MASTER CARTONS (GLOBAL STATE OF ITEMS)
-- -- =========================
-- CREATE TABLE master_cartons (
--     serial_number   VARCHAR(255) PRIMARY KEY,
--     medicine_name   VARCHAR(255) NOT NULL,
--     production_date DATE,
--     expiry_date     DATE,

--     current_holder_id   VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     current_holder_type VARCHAR(50) NOT NULL CHECK (
--         current_holder_type IN ('factory', 'stock', 'pharmacy')
--     ),

--     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );

-- -- =========================
-- -- 4. MEDICINE CREATION EVENTS (IMMUTABLE LOG)
-- -- =========================
-- CREATE TABLE medicine_creation_events (
--     id              SERIAL PRIMARY KEY,
--     medicine_name   VARCHAR(255) NOT NULL,
--     factory_id      VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     serial_number   VARCHAR(255) UNIQUE NOT NULL,
--     production_date DATE,
--     expiry_date     DATE,

--     nonce           VARCHAR(255),
--     signature       TEXT,
--     created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );

-- -- =========================
-- -- 5. STOCK ORDERS
-- -- =========================
-- CREATE TABLE stock_orders (
--     order_id      VARCHAR(255) PRIMARY KEY,
--     stock_id      VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     factory_id    VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     medicine_name VARCHAR(255) NOT NULL,
--     quantity      INT NOT NULL CHECK (quantity > 0),
--     order_date    DATE,

--     nonce         VARCHAR(255),
--     signature     TEXT,
--     created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );

-- -- =========================
-- -- 6. PHARMACY ORDERS
-- -- =========================
-- CREATE TABLE pharmacy_orders (
--     order_id      VARCHAR(255) PRIMARY KEY,
--     pharmacy_id   VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     stock_id      VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     medicine_name VARCHAR(255) NOT NULL,
--     quantity      INT NOT NULL CHECK (quantity > 0),
--     order_date    DATE,

--     nonce         VARCHAR(255),
--     signature     TEXT,
--     created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );

-- -- =========================
-- -- 7. TRANSFERS (EVENT HEADER)
-- -- =========================
-- CREATE TABLE transfers (
--     id SERIAL PRIMARY KEY,

--     source_id   VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     source_type VARCHAR(50)  NOT NULL,

--     target_id   VARCHAR(100) NOT NULL REFERENCES entities(entity_id),
--     target_type VARCHAR(50)  NOT NULL,

--     order_id VARCHAR(255),
--     medicine_name VARCHAR(255) NOT NULL,

--     nonce      VARCHAR(255),
--     signature  TEXT,

--     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );

-- -- =========================
-- -- 8. TRANSFER ITEMS (INDIVIDUAL CARTON MOVEMENT)
-- -- =========================
-- CREATE TABLE transfer_items (
--     transfer_id   INT NOT NULL REFERENCES transfers(id) ON DELETE CASCADE,
--     serial_number VARCHAR(255) NOT NULL REFERENCES master_cartons(serial_number),

--     PRIMARY KEY (transfer_id, serial_number)
-- );

-- -- =========================
-- -- 9. PRESCRIPTIONS
-- -- =========================
-- CREATE TABLE prescriptions (
--     prescription_id VARCHAR(100) PRIMARY KEY,

--     patient_ssn   VARCHAR(20) NOT NULL,
--     patient_name  VARCHAR(255),

--     physician_id  VARCHAR(100) NOT NULL REFERENCES entities(entity_id),

--     medicine_name VARCHAR(255) NOT NULL,
--     frequency     VARCHAR(100),

--     creation_date DATE NOT NULL,
--     expiry_date   DATE NOT NULL,

--     status VARCHAR(20) DEFAULT 'active' CHECK (
--         status IN ('active', 'dispensed', 'expired', 'revoked')
--     ),

--     nonce     VARCHAR(255),
--     signature TEXT,
--     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );

-- -- =========================
-- -- 10. DISPENSING LOG
-- -- =========================
-- CREATE TABLE dispensing_log (
--     id SERIAL PRIMARY KEY,

--     prescription_id VARCHAR(100) REFERENCES prescriptions(prescription_id),
--     pharmacy_id     VARCHAR(100) REFERENCES entities(entity_id),

--     patient_ssn     VARCHAR(20),
--     medicine_name   VARCHAR(255),

--     signed_date DATE,
--     signature   TEXT,

--     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );
-- Load CSV data
-- =========================
-- COPY entities(entity_id, entity_type, public_key)
-- FROM '/data_files/entities.csv'
-- DELIMITER ',' CSV HEADER;

