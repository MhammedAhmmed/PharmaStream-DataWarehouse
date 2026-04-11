-- =========================
-- Entities (Factories / Stocks)
-- =========================

CREATE TABLE entities (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(100) UNIQUE NOT NULL,
    entity_type VARCHAR(50) NOT NULL,  -- factory / stock
    public_key TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- -- Nonce protection (prevent replay attacks)
-- -- =========================

-- CREATE TABLE nonces (
--     id SERIAL PRIMARY KEY,
--     nonce VARCHAR(255) UNIQUE NOT NULL,
--     entity_id VARCHAR(100),
--     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
-- );

-- =========================
-- Medicine Creation
-- =========================

CREATE TABLE medicine_creation_events (

    id SERIAL PRIMARY KEY,

    medicine_name VARCHAR(255) NOT NULL,

    factory VARCHAR(255) NOT NULL,

    serial_number VARCHAR(255) UNIQUE NOT NULL,

    production_date DATE,

    nonce VARCHAR(255),

    signature TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- Factory → Provider Transaction
-- =========================

CREATE TABLE factory_transactions (

    id SERIAL PRIMARY KEY,

    source_factory VARCHAR(255) NOT NULL,

    target_medicine VARCHAR(255) NOT NULL,

    quantity INT NOT NULL,

    target_stock VARCHAR(255) NOT NULL,

    order_id VARCHAR(255) UNIQUE,

    date TIMESTAMP,

    nonce VARCHAR(255),

    signature TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- Stock → Factory Orders
-- =========================

CREATE TABLE stock_orders (

    id SERIAL PRIMARY KEY,

    stock VARCHAR(255) NOT NULL,

    medicine_name VARCHAR(255) NOT NULL,

    quantity INT NOT NULL,

    order_date DATE,

    order_id VARCHAR(255) UNIQUE,

    nonce VARCHAR(255),

    signature TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- Load CSV data
-- =========================

COPY entities(entity_id, entity_type, public_key)
FROM '/data/entities.csv'
DELIMITER ','
CSV HEADER;

COPY nonces(nonce, entity_id)
FROM '/data/nonces.csv'
DELIMITER ','
CSV HEADER;

COPY medicine_creation_events(
    medicine_name,
    factory,
    serial_number,
    production_date,
    nonce,
    signature
)
FROM '/data/medicine_creation_events.csv'
DELIMITER ','
CSV HEADER;

COPY factory_transactions(
    source_factory,
    target_medicine,
    quantity,
    target_stock,
    order_id,
    date,
    nonce,
    signature
)
FROM '/data/factory_transactions.csv'
DELIMITER ','
CSV HEADER;

COPY stock_orders(
    stock,
    medicine_name,
    quantity,
    order_date,
    order_id,
    nonce,
    signature
)
FROM '/data/stock_orders.csv'
DELIMITER ','
CSV HEADER;