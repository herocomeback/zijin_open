# Zijin Frontend - 紫金平台前端应用

## 概述

这是紫金平台的前端应用，使用 Next.js 和 React 构建，提供交互式的用户界面。

## 本地运行

### 环境准备

1. 确保已安装 Node.js 18.0 及以上版本

### 安装依赖

```bash
npm install
```

### 开发模式运行

```bash
npm run dev
```

应用将在 `http://localhost:3000` 启动。

### 生产构建

```bash
npm run build
npm start
```

## 项目结构

详见根目录 `《紫金平台·绝对规范》`。

## 核心功能

- **计划编辑器** (`/plans/editor`): 基于 React Flow 的拓扑编辑器
- **运行台** (`/runs`): 实时监控和调试运行
- **Agent 管理** (`/agents`): 神祇名录
- **站点管理** (`/sites`): 站点配置
