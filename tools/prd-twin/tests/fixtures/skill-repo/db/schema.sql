-- Logical orders database, with a durable table queue.
CREATE DATABASE orders;
CREATE TABLE orders (id TEXT PRIMARY KEY, classification TEXT);
CREATE TABLE jobs (order_id TEXT, claimed_at TEXT, acknowledged_at TEXT);
CREATE TABLE audit (order_id TEXT);
