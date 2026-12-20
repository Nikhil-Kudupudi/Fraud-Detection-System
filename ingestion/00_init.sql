-- 00_init.sql
INSTALL aws;

LOAD httpfs;
LOAD aws;
CREATE OR REPLACE SECRET aws_s3 (  -- not PERSISTENT: that would save the resolved AWS keys unencrypted on disk
    TYPE s3,
    PROVIDER credential_chain
);

