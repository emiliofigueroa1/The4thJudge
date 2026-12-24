-- FUTURE SNOWFLAKE ONLY. Replace every placeholder first.
-- Use the same SF_DATABASE as the dbt profile. No account creation or grants here.
-- Existing storage integration(s) must be scoped to read these three buckets.
-- Leave the stage URLs at bucket root so METADATA$FILENAME is the full object key.
USE DATABASE <SF_DATABASE>;
CREATE SCHEMA IF NOT EXISTS JUDGE_LANDING;

CREATE STAGE IF NOT EXISTS JUDGE_LANDING.FIGHT_ARCHIVE
  URL = 's3://<actual-all-fights-bucket>/'
  STORAGE_INTEGRATION = <existing_read_integration>
  FILE_FORMAT = (TYPE = JSON COMPRESSION = AUTO);
CREATE STAGE IF NOT EXISTS JUDGE_LANDING.DECISION_ARCHIVE
  URL = 's3://<actual-decisions-bucket>/'
  STORAGE_INTEGRATION = <existing_read_integration>
  FILE_FORMAT = (TYPE = JSON COMPRESSION = AUTO);
CREATE STAGE IF NOT EXISTS JUDGE_LANDING.ROUND_ARCHIVE
  URL = 's3://<actual-round-evidence-bucket>/'
  STORAGE_INTEGRATION = <existing_read_integration>
  FILE_FORMAT = (TYPE = JSON COMPRESSION = AUTO);
