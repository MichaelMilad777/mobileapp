-- MySQL 8.0.13+ or MariaDB 10.6+ / utf8mb4. Additive and idempotent. Only app_* tables.
-- All DATETIME values are UTC.

CREATE TABLE IF NOT EXISTS app_users (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	phone VARCHAR(20) NOT NULL, 
	normalized_phone VARCHAR(11) NOT NULL, 
	crm_cust_code VARCHAR(64), 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	last_login_at DATETIME(6), 
	is_blocked BOOL NOT NULL DEFAULT 0,
	PRIMARY KEY (id), 
	UNIQUE (phone), 
	UNIQUE (normalized_phone)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_otp_codes (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	normalized_phone VARCHAR(11) NOT NULL, 
	code_hash VARCHAR(64) NOT NULL, 
	expires_at DATETIME(6) NOT NULL, 
	attempts INTEGER NOT NULL DEFAULT 0,
	consumed_at DATETIME(6), 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	KEY ix_app_otp_phone (normalized_phone, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_refresh_tokens (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	expires_at DATETIME(6) NOT NULL, 
	revoked_at DATETIME(6), 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	UNIQUE (token_hash), 
	KEY ix_app_refresh_tokens_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_profile_versions (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	version INTEGER NOT NULL, 
	data JSON NOT NULL, 
	source ENUM('app','crm') NOT NULL DEFAULT 'app',
	changed_by BIGINT, 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	is_current BOOL NOT NULL DEFAULT 1,
	PRIMARY KEY (id), 
	CONSTRAINT uq_app_profile_version UNIQUE (user_id, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_subscriptions (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	tier VARCHAR(16) NOT NULL, 
	crm_order_code VARCHAR(64) NOT NULL, 
	status ENUM('awaiting_payment','active','expired','cancelled') NOT NULL DEFAULT 'awaiting_payment',
	payment_method ENUM('vodafone_cash','instapay','fawaterk') NOT NULL, 
	payment_url TEXT NOT NULL, 
	starts_at DATETIME(6), 
	ends_at DATETIME(6), 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	UNIQUE (crm_order_code), 
	KEY ix_app_sub_status_end (status, ends_at), 
	KEY ix_app_subscriptions_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_weight_logs (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	weight_kg FLOAT NOT NULL, 
	source ENUM('manual','health','followup') NOT NULL DEFAULT 'manual',
	logged_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	KEY ix_app_weight_user (user_id, logged_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_water_logs (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	day DATE NOT NULL, 
	ml INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	KEY ix_app_water_user_day (user_id, day)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_step_logs (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	day DATE NOT NULL, 
	steps INTEGER NOT NULL, 
	source VARCHAR(32) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_app_steps UNIQUE (user_id, day, source)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_weekly_followups (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	weight_kg FLOAT NOT NULL, 
	measurements_changed BOOL NOT NULL DEFAULT 0,
	measurements JSON, 
	notes TEXT, 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	KEY ix_app_followup_user (user_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_cycle_profiles (
	user_id BIGINT NOT NULL, 
	last_period_start DATE NOT NULL, 
	cycle_length_days INTEGER NOT NULL, 
	period_length_days INTEGER NOT NULL, 
	updated_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_requests (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	kind ENUM('request','complaint','inquiry') NOT NULL, 
	body TEXT NOT NULL, 
	status ENUM('open','answered','closed') NOT NULL DEFAULT 'open',
	staff_reply TEXT, 
	replied_by BIGINT, 
	replied_at DATETIME(6), 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	KEY ix_app_req_user (user_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_chat_messages (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	sender ENUM('customer','staff') NOT NULL, 
	staff_user_id BIGINT, 
	body TEXT NOT NULL, 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	read_at DATETIME(6), 
	PRIMARY KEY (id), 
	KEY ix_app_chat_user (user_id, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_push_tokens (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	expo_token VARCHAR(191) NOT NULL, 
	platform VARCHAR(16) NOT NULL, 
	created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	last_seen_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	UNIQUE (expo_token), 
	KEY ix_app_push_tokens_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_notifications_sent (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	kind VARCHAR(64) NOT NULL, 
	ref VARCHAR(64) NOT NULL, 
	sent_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	CONSTRAINT uq_app_notif UNIQUE (user_id, kind, ref)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_foods (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	name_ar VARCHAR(191) NOT NULL, 
	category VARCHAR(100) NOT NULL, 
	serving_desc VARCHAR(191), 
	serving_grams FLOAT, 
	calories FLOAT NOT NULL, 
	protein_g FLOAT NOT NULL DEFAULT 0,
	carbs_g FLOAT NOT NULL DEFAULT 0,
	fat_g FLOAT NOT NULL DEFAULT 0,
	fiber_g FLOAT NOT NULL DEFAULT 0,
	is_active BOOL NOT NULL DEFAULT 1,
	updated_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	KEY ix_app_foods_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_meal_alternatives (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	group_name_ar VARCHAR(100) NOT NULL, 
	item_name_ar VARCHAR(191) NOT NULL, 
	portion_desc VARCHAR(191), 
	calories FLOAT, 
	sort_order INTEGER NOT NULL DEFAULT 0,
	is_active BOOL NOT NULL DEFAULT 1,
	PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_v2_events (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	event_id VARCHAR(128) NOT NULL, 
	type VARCHAR(64) NOT NULL, 
	payload JSON NOT NULL, 
	received_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	UNIQUE (event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS app_plan_checks (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT NOT NULL, 
	day DATE NOT NULL, 
	item_key VARCHAR(100) NOT NULL, 
	checked_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
	PRIMARY KEY (id), 
	CONSTRAINT uq_app_plan_check UNIQUE (user_id, day, item_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
