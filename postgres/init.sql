-- =========================
-- Entities (Factories / Stocks / Pharmacies / Physicians)
-- =========================
CREATE TABLE entities (
    id          SERIAL PRIMARY KEY,
    entity_id   VARCHAR(100) UNIQUE NOT NULL,
    entity_type VARCHAR(50)  NOT NULL, -- factory / stock / pharmacy / physician
    public_key  TEXT         NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- Nonce protection (replay attack prevention)
-- =========================
CREATE TABLE nonces (
    id         SERIAL PRIMARY KEY,
    nonce      VARCHAR(255) NOT NULL,
    entity_id  VARCHAR(100),
    topic      VARCHAR(128),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(entity_id, nonce)          -- same nonce can't be reused by same sender
);

-- =========================
-- Medicine Creation
-- =========================
CREATE TABLE medicine_creation_events (
    id              SERIAL PRIMARY KEY,
    medicine_name   VARCHAR(255) NOT NULL,
    factory         VARCHAR(255) NOT NULL,
    serial_number   VARCHAR(255) UNIQUE NOT NULL,
    production_date DATE,
    nonce           VARCHAR(255),
    signature       TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- Factory → Stock Transaction
-- =========================
CREATE TABLE factory_transactions (
    id             SERIAL PRIMARY KEY,
    source_factory VARCHAR(255) NOT NULL,
    target_medicine VARCHAR(255) NOT NULL,
    quantity       INT NOT NULL,
    target_stock   VARCHAR(255) NOT NULL,
    order_id       VARCHAR(255) UNIQUE,
    date           TIMESTAMP,
    nonce          VARCHAR(255),
    signature      TEXT,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- Stock → Factory Orders
-- =========================
CREATE TABLE stock_orders (
    id            SERIAL PRIMARY KEY,
    stock         VARCHAR(255) NOT NULL,
    medicine_name VARCHAR(255) NOT NULL,
    quantity      INT NOT NULL,
    order_date    DATE,
    order_id      VARCHAR(255) UNIQUE,
    nonce         VARCHAR(255),
    signature     TEXT,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- NEW: Pharmacy → Stock Orders
-- =========================
CREATE TABLE pharmacy_orders (
    id            SERIAL PRIMARY KEY,
    pharmacy      VARCHAR(255) NOT NULL,
    stock         VARCHAR(255) NOT NULL,
    medicine_name VARCHAR(255) NOT NULL,
    quantity      INT NOT NULL,
    order_date    DATE,
    order_id      VARCHAR(255) UNIQUE,
    nonce         VARCHAR(255),
    signature     TEXT,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- NEW: Stock → Pharmacy Transfer
-- =========================
CREATE TABLE stock_pharmacy_transactions (
    id              SERIAL PRIMARY KEY,
    source_stock    VARCHAR(255) NOT NULL,
    target_medicine VARCHAR(255) NOT NULL,
    quantity        INT NOT NULL,
    target_pharmacy VARCHAR(255) NOT NULL,
    order_id        VARCHAR(255) UNIQUE,
    date            TIMESTAMP,
    nonce           VARCHAR(255),
    signature       TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- NEW: Prescriptions
-- =========================
CREATE TABLE prescriptions (
    id              SERIAL PRIMARY KEY,
    prescription_id VARCHAR(100) UNIQUE NOT NULL,
    patient_ssn     VARCHAR(20)  NOT NULL,
    patient_name    VARCHAR(255),
    physician_ssn   VARCHAR(20)  NOT NULL,
    physician_name  VARCHAR(255),
    drug_name       VARCHAR(255) NOT NULL,
    frequency       VARCHAR(100),
    creation_date   DATE NOT NULL,
    expiry_date     DATE NOT NULL,
    status          VARCHAR(20) DEFAULT 'active', -- active | dispensed | expired | revoked
    signature       TEXT,
    nonce           VARCHAR(255),        -- add this
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- NEW: Dispensing Log
-- =========================
CREATE TABLE dispensing_log (
    id              SERIAL PRIMARY KEY,
    prescription_id VARCHAR(100) NOT NULL REFERENCES prescriptions(prescription_id),
    pharmacy_id     VARCHAR(100) NOT NULL,
    pharmacy_name   VARCHAR(255),
    pharmacist_id   VARCHAR(100) NOT NULL,
    pharmacist_name VARCHAR(255),
    patient_ssn     VARCHAR(20),
    medicine        VARCHAR(255),
    frequency       VARCHAR(100),
    prescription_status VARCHAR(20),
    signed_date     DATE,
    signature       TEXT,
    dispensed_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- NEW: Audit Events (append-only, never update or delete)
-- =========================
CREATE TABLE audit_events (
    id              BIGSERIAL PRIMARY KEY,
    event_time      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    topic           VARCHAR(128) NOT NULL,
    stream_type     VARCHAR(64)  NOT NULL,
    sender_id       VARCHAR(100),
    event_data      JSONB NOT NULL,
    authorized      BOOLEAN NOT NULL,
    deny_reason     TEXT,
    signature_valid BOOLEAN
);

-- =========================
-- Load CSV data
-- =========================
COPY entities(entity_id, entity_type, public_key)
FROM '/data/entities.csv'
DELIMITER ',' CSV HEADER;

-- COPY nonces(nonce, entity_id)
-- FROM '/data/nonces.csv'
-- DELIMITER ',' CSV HEADER;

COPY medicine_creation_events(
    medicine_name, factory, serial_number,
    production_date, nonce, signature
)
FROM '/data/medicine_creation_events.csv'
DELIMITER ',' CSV HEADER;

COPY factory_transactions(
    source_factory, target_medicine, quantity,
    target_stock, order_id, date, nonce, signature
)
FROM '/data/factory_transactions.csv'
DELIMITER ',' CSV HEADER;

COPY stock_orders(
    stock, medicine_name, quantity,
    order_date, order_id, nonce, signature
)
FROM '/data/stock_orders.csv'
DELIMITER ',' CSV HEADER;