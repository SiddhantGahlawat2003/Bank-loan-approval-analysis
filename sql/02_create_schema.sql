USE bank_loan_analytics;

CREATE TABLE IF NOT EXISTS dim_education (
    education_id SMALLINT UNSIGNED NOT NULL,
    education VARCHAR(64) NOT NULL,
    PRIMARY KEY (education_id),
    UNIQUE KEY uq_education (education),
    CONSTRAINT ck_education CHECK (CHAR_LENGTH(TRIM(education)) > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

CREATE TABLE IF NOT EXISTS dim_employment (
    employment_id SMALLINT UNSIGNED NOT NULL,
    self_employed VARCHAR(64) NOT NULL,
    PRIMARY KEY (employment_id),
    UNIQUE KEY uq_employment (self_employed),
    CONSTRAINT ck_employment CHECK (CHAR_LENGTH(TRIM(self_employed)) > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

CREATE TABLE IF NOT EXISTS dim_loan_status (
    loan_status_id SMALLINT UNSIGNED NOT NULL,
    loan_status VARCHAR(64) NOT NULL,
    PRIMARY KEY (loan_status_id),
    UNIQUE KEY uq_loan_status (loan_status),
    CONSTRAINT ck_loan_status CHECK (CHAR_LENGTH(TRIM(loan_status)) > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

CREATE TABLE IF NOT EXISTS fact_loan_application (
    loan_id BIGINT UNSIGNED NOT NULL,
    no_of_dependents SMALLINT UNSIGNED NOT NULL,
    education_id SMALLINT UNSIGNED NOT NULL,
    employment_id SMALLINT UNSIGNED NOT NULL,
    income_annum DECIMAL(20,2) NOT NULL,
    loan_amount DECIMAL(20,2) NOT NULL,
    loan_term INT UNSIGNED NOT NULL,
    cibil_score SMALLINT UNSIGNED NOT NULL,
    residential_assets_value DECIMAL(20,2) NOT NULL,
    commercial_assets_value DECIMAL(20,2) NOT NULL,
    luxury_assets_value DECIMAL(20,2) NOT NULL,
    bank_asset_value DECIMAL(20,2) NOT NULL,
    loan_status_id SMALLINT UNSIGNED NOT NULL,
    negative_residential TINYINT GENERATED ALWAYS AS (residential_assets_value < 0) STORED,
    PRIMARY KEY (loan_id),
    KEY ix_education (education_id),
    KEY ix_employment (employment_id),
    KEY ix_status_score (loan_status_id, cibil_score),
    KEY ix_score (cibil_score),
    CONSTRAINT fk_education FOREIGN KEY (education_id) REFERENCES dim_education (education_id),
    CONSTRAINT fk_employment FOREIGN KEY (employment_id) REFERENCES dim_employment (employment_id),
    CONSTRAINT fk_status FOREIGN KEY (loan_status_id) REFERENCES dim_loan_status (loan_status_id),
    CONSTRAINT ck_id CHECK (loan_id > 0),
    CONSTRAINT ck_income CHECK (income_annum >= 0),
    CONSTRAINT ck_amount CHECK (loan_amount > 0),
    CONSTRAINT ck_term CHECK (loan_term > 0),
    CONSTRAINT ck_score CHECK (cibil_score BETWEEN 300 AND 900),
    CONSTRAINT ck_commercial CHECK (commercial_assets_value >= 0),
    CONSTRAINT ck_luxury CHECK (luxury_assets_value >= 0),
    CONSTRAINT ck_bank CHECK (bank_asset_value >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;
