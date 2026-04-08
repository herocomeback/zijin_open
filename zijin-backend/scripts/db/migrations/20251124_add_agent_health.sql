-- PRB8 Migration: Add health status and heartbeat tracking to agents table
-- Date: 2025-11-24
-- Purpose: Support agent health monitoring and heartbeat mechanism

-- Step 1: Add new columns if not exist
ALTER TABLE agents
ADD COLUMN IF NOT EXISTS health_status VARCHAR(50) DEFAULT 'healthy' CHECK (health_status IN ('healthy', 'degraded', 'unhealthy')),
ADD COLUMN IF NOT EXISTS last_heartbeat_at TIMESTAMPTZ DEFAULT NULL;

-- Step 2: Create index on health status for filtering
CREATE INDEX IF NOT EXISTS idx_agents_health_status ON agents(health_status);

-- Step 3: Create index on last_heartbeat for monitoring
CREATE INDEX IF NOT EXISTS idx_agents_last_heartbeat ON agents(last_heartbeat_at);

-- Step 4: Add constraint to ensure last_heartbeat_at is not in future
ALTER TABLE agents
ADD CONSTRAINT check_heartbeat_not_future
CHECK (last_heartbeat_at IS NULL OR last_heartbeat_at <= NOW());

-- Rollback script (if needed):
-- ALTER TABLE agents DROP CONSTRAINT IF EXISTS check_heartbeat_not_future;
-- DROP INDEX IF EXISTS idx_agents_last_heartbeat;
-- DROP INDEX IF EXISTS idx_agents_health_status;
-- ALTER TABLE agents DROP COLUMN IF EXISTS last_heartbeat_at;
-- ALTER TABLE agents DROP COLUMN IF EXISTS health_status;
