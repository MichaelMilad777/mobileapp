-- Account deletion: flag anonymized users. Additive and idempotent (safe to re-run).
-- MySQL has no ADD COLUMN IF NOT EXISTS, so check information_schema first.

SET @ddl := (
    SELECT IF(COUNT(*) = 0,
              'ALTER TABLE app_users ADD COLUMN is_deleted BOOL NOT NULL DEFAULT 0',
              'SELECT 1')
    FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'app_users' AND column_name = 'is_deleted'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
