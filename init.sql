CREATE TABLE master_carton (
    ssn VARCHAR(255) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    assigned_to VARCHAR(255) NOT NULL,
    assigned_id VARCHAR(255),
    expiry_date DATE,
    amount INT
);