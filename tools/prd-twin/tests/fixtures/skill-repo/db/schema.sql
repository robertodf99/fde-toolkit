-- Logical items database, with a durable table queue.
CREATE DATABASE items;
CREATE TABLE items (id TEXT PRIMARY KEY, classification TEXT);
CREATE TABLE jobs (item_id TEXT, claimed_at TEXT, acknowledged_at TEXT);
CREATE TABLE audit (item_id TEXT);
