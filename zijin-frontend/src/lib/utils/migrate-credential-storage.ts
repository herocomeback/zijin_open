/**
 * localStorage 凭证数据迁移到数据库
 * 将 localStorage 中的 credential_id 迁移到 platform_llm_engine_configs 表
 */
import { updateEngineConfig } from '@/lib/api/platform-engine';
import { showErrorToast, showSuccessToast } from '@/lib/toast';

interface MigrationConfig {
  localStorageKey: string;
  engineType: string;
  stage: string;
}

const MIGRATIONS: MigrationConfig[] = [
  {
    localStorageKey: 'meta_agent_default_credential_id',
    engineType: 'meta_agent',
    stage: 'generate',
  },
  {
    localStorageKey: 'plan_architect_default_credential_id',
    engineType: 'plan_architect',
    stage: 'decompose', // 第一阶段，后续阶段共用同一凭证
  },
];

/**
 * 迁移单个凭证配置
 * @returns 迁移的凭证 ID，如果迁移失败或没有需要迁移的数据则返回 null
 */
async function migrateCredential(
  localStorageKey: string,
  engineType: string,
  stage: string,
): Promise<string | null> {
  if (typeof window === 'undefined') {
    return null;
  }

  const credentialId = localStorage.getItem(localStorageKey);
  if (!credentialId) {
    return null; // 没有需要迁移的数据
  }

  try {
    // 构建配置 key（根据现有数据格式）
    const configKey = `${engineType}_${stage}`;

    // 调用 API 更新数据库中的 credential_id
    await updateEngineConfig(configKey, {
      credential_id: credentialId,
    });

    // 成功后删除 localStorage 中的值
    localStorage.removeItem(localStorageKey);

    console.log(`✅ 已迁移 ${localStorageKey} 到数据库 (${configKey})`);
    return credentialId;
  } catch (error: any) {
    console.error(`❌ 迁移 ${localStorageKey} 失败:`, error);
    // 保留 localStorage 值，下次继续尝试
    return null;
  }
}

/**
 * 迁移结果
 */
export interface MigrationResult {
  engineType: string;
  stage: string;
  credentialId: string;
}

/**
 * 执行所有迁移
 * @returns 迁移结果列表，包含成功迁移的凭证信息
 */
export async function migrateCredentialStorage(): Promise<MigrationResult[]> {
  if (typeof window === 'undefined') {
    return [];
  }

  const results: MigrationResult[] = [];

  for (const migration of MIGRATIONS) {
    const credentialId = await migrateCredential(
      migration.localStorageKey,
      migration.engineType,
      migration.stage,
    );
    if (credentialId) {
      results.push({
        engineType: migration.engineType,
        stage: migration.stage,
        credentialId,
      });
    }
  }

  if (results.length > 0) {
    console.log(`✅ 凭证迁移完成: ${results.length}/${MIGRATIONS.length} 个配置已迁移`);
  }

  return results;
}

/**
 * 检查是否有待迁移的数据
 */
export function hasPendingMigrations(): boolean {
  if (typeof window === 'undefined') {
    return false;
  }

  return MIGRATIONS.some((migration) => {
    return localStorage.getItem(migration.localStorageKey) !== null;
  });
}

