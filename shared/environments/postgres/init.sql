-- Default init script for postgres environment.
-- Task-specific setup.sh scripts handle per-task schema/data creation.
-- This file can be used for shared extensions or schemas.

CREATE SCHEMA IF NOT EXISTS staging;
