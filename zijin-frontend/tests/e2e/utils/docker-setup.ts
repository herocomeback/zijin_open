/**
 * Docker Compose 服务准备脚本
 * 在运行 E2E 测试前确保所有服务都是最新的并正常运行
 */
import { execSync } from 'child_process';
import path from 'path';
import fs from 'fs';

// 从当前文件位置计算项目根目录
// 假设文件结构：zijin-frontend/tests/e2e/utils/docker-setup.ts
// 项目根目录在 zijin-frontend 的上一级
let PROJECT_ROOT: string;
try {
  // 尝试使用 __dirname（CommonJS 环境）
  PROJECT_ROOT = path.resolve(__dirname, '../../../../');
} catch {
  // 如果 __dirname 不可用，使用 process.cwd() 并假设在项目根目录运行
  PROJECT_ROOT = process.cwd();
  // 如果在 zijin-frontend 目录下运行，需要向上一级
  if (path.basename(PROJECT_ROOT) === 'zijin-frontend') {
    PROJECT_ROOT = path.resolve(PROJECT_ROOT, '..');
  }
}
const DOCKER_COMPOSE_FILE = path.join(PROJECT_ROOT, 'docker-compose.yaml');

interface ServiceStatus {
  name: string;
  status: string;
  health?: string;
}

/**
 * 检查 docker compose 文件是否存在
 */
function checkDockerComposeFile(): boolean {
  if (!fs.existsSync(DOCKER_COMPOSE_FILE)) {
    console.warn(`⚠️  Docker Compose 文件不存在: ${DOCKER_COMPOSE_FILE}`);
    return false;
  }
  return true;
}

/**
 * 检查 docker 和 docker compose 是否可用
 */
function checkDockerAvailable(): boolean {
  try {
    execSync('docker --version', { stdio: 'ignore' });
    execSync('docker compose version', { stdio: 'ignore' });
    return true;
  } catch {
    console.warn('⚠️  Docker 或 Docker Compose 不可用，跳过服务准备');
    return false;
  }
}

/**
 * 获取当前运行的服务状态
 */
function getServiceStatus(): ServiceStatus[] {
  try {
    const output = execSync(
      `docker compose -f ${DOCKER_COMPOSE_FILE} ps --format json`,
      { cwd: PROJECT_ROOT, encoding: 'utf-8' }
    );
    
    const lines = output.trim().split('\n').filter(Boolean);
    return lines.map((line) => {
      try {
        const data = JSON.parse(line);
        return {
          name: data.Service || data.Name || '',
          status: data.State || 'unknown',
          health: data.Health || undefined,
        };
      } catch {
        return { name: '', status: 'unknown' };
      }
    }).filter((s) => s.name);
  } catch {
    return [];
  }
}

/**
 * 检查关键服务是否健康
 */
function checkServicesHealthy(services: ServiceStatus[]): boolean {
  const criticalServices = ['zijin_backend', 'zijin_llm_gateway', 'zijin_db'];
  const runningServices = services.filter(
    (s) => s.status === 'running' && (!s.health || s.health === 'healthy')
  );
  
  const criticalRunning = criticalServices.every((name) =>
    runningServices.some((s) => s.name === name || s.name.includes(name))
  );
  
  return criticalRunning && runningServices.length >= 3;
}

/**
 * 等待服务健康
 */
function waitForServices(): void {
  console.log('⏳ 等待服务健康检查...');
  const maxWait = 60; // 减少到 60 秒
  const interval = 5;
  let waited = 0;
  
  while (waited < maxWait) {
    const services = getServiceStatus();
    if (checkServicesHealthy(services)) {
      console.log('✅ 所有关键服务已健康运行');
      return;
    }
    
    console.log(`  → 等待中... (${waited}/${maxWait}秒)`);
    try {
      execSync(`sleep ${interval}`, { stdio: 'ignore' });
    } catch {
      // 如果 sleep 不可用，使用 Node.js 延迟
      const start = Date.now();
      while (Date.now() - start < interval * 1000) {
        // 忙等待
      }
    }
    waited += interval;
  }
  
  console.warn('⚠️  服务健康检查超时，但继续执行测试');
}

/**
 * 构建并启动 docker compose 服务
 */
function buildAndStartServices(rebuild: boolean = false): void {
  console.log('🔨 构建 Docker Compose 服务...');
  
  try {
    // 检查服务是否已经在运行，如果是则跳过构建
    try {
      const psOutput = execSync(`docker compose -f ${DOCKER_COMPOSE_FILE} ps --format json`, {
        cwd: PROJECT_ROOT,
        encoding: 'utf-8',
      });
      const services = JSON.parse(`[${psOutput.trim().split('\n').join(',')}]`);
      const runningServices = services.filter((s: any) => s.State === 'running');
      
      if (runningServices.length > 0 && !rebuild) {
        console.log(`  ✅ 检测到 ${runningServices.length} 个服务正在运行，跳过构建`);
        console.log('🚀 启动 Docker Compose 服务...');
        execSync(`docker compose -f ${DOCKER_COMPOSE_FILE} up -d`, {
          cwd: PROJECT_ROOT,
          stdio: 'inherit',
        });
        waitForServices();
        return;
      }
    } catch {
      // 如果检查失败，继续正常构建流程
    }
    
    if (rebuild) {
      console.log('  → 执行 docker compose build --no-cache');
      execSync(`docker compose -f ${DOCKER_COMPOSE_FILE} build --no-cache`, {
        cwd: PROJECT_ROOT,
        stdio: 'inherit',
      });
    } else {
      console.log('  → 执行 docker compose build');
      execSync(`docker compose -f ${DOCKER_COMPOSE_FILE} build`, {
        cwd: PROJECT_ROOT,
        stdio: 'inherit',
      });
    }
    
    console.log('🚀 启动 Docker Compose 服务...');
    execSync(`docker compose -f ${DOCKER_COMPOSE_FILE} up -d`, {
      cwd: PROJECT_ROOT,
      stdio: 'inherit',
    });
    
    waitForServices();
  } catch (error) {
    console.error('❌ Docker Compose 操作失败:', error);
    throw error;
  }
}

/**
 * 主函数：准备 Docker Compose 服务
 * Playwright globalSetup 函数
 */
async function setupDockerServices(): Promise<void> {
  // 如果设置了跳过标志，直接返回
  if (process.env.PLAYWRIGHT_SKIP_DOCKER_SETUP === '1') {
    console.log('⏭️  跳过 Docker Compose 服务准备 (PLAYWRIGHT_SKIP_DOCKER_SETUP=1)');
    return;
  }
  
  console.log('🐳 准备 Docker Compose 服务...');
  
  // 检查前置条件
  if (!checkDockerComposeFile()) {
    console.warn('⚠️  跳过 Docker Compose 服务准备');
    return;
  }
  
  if (!checkDockerAvailable()) {
    console.warn('⚠️  跳过 Docker Compose 服务准备');
    return;
  }
  
  // 检查当前服务状态
  const currentServices = getServiceStatus();
  const isHealthy = checkServicesHealthy(currentServices);
  
  if (isHealthy) {
    console.log('✅ Docker Compose 服务已健康运行');
    
    // 默认跳过重建以加快测试速度
    // 如果设置了 PLAYWRIGHT_FORCE_REBUILD=1 才重建
    if (process.env.PLAYWRIGHT_FORCE_REBUILD === '1') {
      console.log('🔄 强制重建服务（使用 --no-cache）...');
      buildAndStartServices(true);
    } else {
      console.log('  → 使用现有服务（跳过重建，加快测试速度）');
      // 只启动服务，不构建
      execSync(`docker compose -f ${DOCKER_COMPOSE_FILE} up -d`, {
        cwd: PROJECT_ROOT,
        stdio: 'inherit',
      });
      waitForServices();
    }
  } else {
    console.log('🔧 服务未完全健康，开始构建和启动...');
    // 只在服务不健康时才构建
    buildAndStartServices(false); // 使用普通构建，不用 --no-cache
  }
  
  // 最终状态检查
  const finalServices = getServiceStatus();
  console.log('\n📊 服务状态:');
  finalServices.forEach((service) => {
    const health = service.health ? ` (${service.health})` : '';
    console.log(`  ${service.status === 'running' ? '✅' : '❌'} ${service.name}: ${service.status}${health}`);
  });
  
  console.log('\n✨ Docker Compose 服务准备完成\n');
}

// 导出默认函数供 Playwright globalSetup 使用
export default setupDockerServices;

