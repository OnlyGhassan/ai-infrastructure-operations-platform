\set ON_ERROR_STOP on
\getenv app_password DB_APP_PASSWORD

CREATE ROLE aiops_app
    LOGIN PASSWORD :'app_password';

CREATE TABLE predictions (
    request_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    model_version TEXT NOT NULL,
    input_features JSONB NOT NULL,
    predicted_failure SMALLINT NOT NULL
        CHECK (predicted_failure IN (0, 1)),
    failure_score DOUBLE PRECISION NOT NULL
        CHECK (failure_score BETWEEN 0 AND 1),
    processing_ms DOUBLE PRECISION NOT NULL
        CHECK (processing_ms >= 0)
);

CREATE INDEX idx_predictions_created_at
    ON predictions (created_at);

GRANT CONNECT ON DATABASE aiops TO aiops_app;
GRANT USAGE ON SCHEMA public TO aiops_app;
GRANT SELECT, INSERT ON predictions TO aiops_app;
