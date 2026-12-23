-- Lets v2's staff screens use the app server's tables when they live in their own database.
-- v2 queries app_users, app_requests, ... without a database prefix, so its database gets one
-- updatable view per table. Run as the database admin after backend/sql_migrations/*.sql, and
-- again after any migration that adds a column (SELECT * is expanded when the view is created).
--
--   sed 's/__V2_DB__/crm_db/g; s/__APP_DB__/ginger/g' v2_views.sql | mysql
--
-- It fails, changing nothing for that name, if __V2_DB__ already holds a real table of that name.
CREATE OR REPLACE VIEW `__V2_DB__`.`app_users` AS SELECT * FROM `__APP_DB__`.`app_users`;
CREATE OR REPLACE VIEW `__V2_DB__`.`app_profile_versions` AS SELECT * FROM `__APP_DB__`.`app_profile_versions`;
CREATE OR REPLACE VIEW `__V2_DB__`.`app_weekly_followups` AS SELECT * FROM `__APP_DB__`.`app_weekly_followups`;
CREATE OR REPLACE VIEW `__V2_DB__`.`app_requests` AS SELECT * FROM `__APP_DB__`.`app_requests`;
CREATE OR REPLACE VIEW `__V2_DB__`.`app_chat_messages` AS SELECT * FROM `__APP_DB__`.`app_chat_messages`;
CREATE OR REPLACE VIEW `__V2_DB__`.`app_foods` AS SELECT * FROM `__APP_DB__`.`app_foods`;
CREATE OR REPLACE VIEW `__V2_DB__`.`app_meal_alternatives` AS SELECT * FROM `__APP_DB__`.`app_meal_alternatives`;
CREATE OR REPLACE VIEW `__V2_DB__`.`app_subscriptions` AS SELECT * FROM `__APP_DB__`.`app_subscriptions`;
