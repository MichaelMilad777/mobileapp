-- Packages granted for delivered company (CRM) orders. Additive and idempotent (safe to re-run).
-- MySQL has no ADD COLUMN IF NOT EXISTS, so check information_schema first.

SET @ddl := (
    SELECT IF(COUNT(*) = 0,
              'ALTER TABLE app_users ADD COLUMN crm_checked_at DATETIME(6) NULL',
              'SELECT 1')
    FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'app_users' AND column_name = 'crm_checked_at'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @ddl := (
    SELECT IF(COUNT(*) = 0,
              'ALTER TABLE app_subscriptions ADD COLUMN source ENUM(''app'',''crm'') NOT NULL DEFAULT ''app''',
              'SELECT 1')
    FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'app_subscriptions' AND column_name = 'source'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Re-running states the same definition.
ALTER TABLE app_subscriptions
    MODIFY COLUMN payment_method ENUM('vodafone_cash','instapay','fawaterk','crm') NOT NULL;
