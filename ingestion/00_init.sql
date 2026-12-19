-- 00_init.sql
INSTALL aws;

LOAD httpfs;
LOAD aws;
CREATE OR REPLACE PERSISTENT SECRET  aws_s3 (
    TYPE s3,
    PROVIDER credential_chain
);

