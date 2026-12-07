-- Migration 002: Add TTL/retention support (expires_at column)
ALTER TABLE memories ADD COLUMN expires_at TEXT;

CREATE INDEX IF NOT EXISTS idx_memories_expires_at ON memories(expires_at);

-- Trigger to clean up expired memories on access (lazy cleanup)
-- This is supplemented by a periodic cleanup job in the application layer.