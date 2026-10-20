-- Run once as the migration owner in the TERRARISK database.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='terrarisk_reader') THEN
        CREATE ROLE terrarisk_reader NOLOGIN;
    END IF;
END $$;
GRANT USAGE ON SCHEMA terrarisk TO terrarisk_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA terrarisk TO terrarisk_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA terrarisk GRANT SELECT ON TABLES TO terrarisk_reader;
-- Create a separately credentialed LOGIN role through the deployment secret manager,
-- grant it membership in terrarisk_reader, and use that role for the production API.
-- Do not reuse the migration owner or the Compose development user for public serving.
