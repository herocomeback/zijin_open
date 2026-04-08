/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  swcMinify: true,
  eslint: {
    // 在容器化构建中忽略 ESLint，避免缺少 devDependencies 导致失败
    ignoreDuringBuilds: true,
  },
  // rewrites 已移除 - 采用标准 /gateway/* 路由
}

module.exports = nextConfig
