/**
 * 时序折线图组件
 * 使用 Recharts 渲染时序数据
 */
'use client';

import React from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import type { TimeseriesSeries, TimeseriesPoint } from '@/lib/api/gateway-admin/types';

interface TimeseriesChartProps {
  /**
   * 时序数据数组
   */
  series: TimeseriesSeries[];
  /**
   * 图表高度（像素），默认 400
   */
  height?: number;
  /**
   * 是否显示图例，默认 true
   */
  showLegend?: boolean;
  /**
   * 加载状态
   */
  isLoading?: boolean;
  /**
   * 错误消息
   */
  error?: string | null;
}

/**
 * 将 TimeseriesPoint[] 转换为 Recharts 所需的数据格式
 * 合并所有系列的数据，以时间戳为 key
 */
function transformData(seriesArray: TimeseriesSeries[]) {
  const dataMap: Record<string, Record<string, any>> = {};

  seriesArray.forEach((series) => {
    series.points.forEach((point) => {
      if (!dataMap[point.t]) {
        dataMap[point.t] = { timestamp: point.t };
      }
      // 使用 series.key 作为数据字段名
      dataMap[point.t][series.key] = point.v;
    });
  });

  // 按时间戳排序
  return Object.values(dataMap).sort(
    (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
  );
}

/**
 * 为每条线选择不同的颜色
 */
const CHART_COLORS = ['#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899'];

export const TimeseriesChart: React.FC<TimeseriesChartProps> = ({
  series,
  height = 400,
  showLegend = true,
  isLoading = false,
  error = null,
}) => {
  // 加载态
  if (isLoading) {
    return (
      <div style={{ height: `${height}px` }} className="flex items-center justify-center bg-gray-50 rounded">
        <div className="text-gray-500">加载中...</div>
      </div>
    );
  }

  // 错误态
  if (error) {
    return (
      <div
        style={{ height: `${height}px` }}
        className="flex items-center justify-center bg-red-50 rounded border border-red-200"
      >
        <div className="text-red-600 text-sm">图表加载失败：{error}</div>
      </div>
    );
  }

  // 空态
  if (!series || series.length === 0 || series.every((s) => s.points.length === 0)) {
    return (
      <div
        style={{ height: `${height}px` }}
        className="flex items-center justify-center bg-gray-50 rounded border border-gray-200"
      >
        <div className="text-gray-500">暂无数据</div>
      </div>
    );
  }

  const chartData = transformData(series);

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={chartData} margin={{ top: 5, right: 30, left: 0, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="timestamp"
          tick={{ fontSize: 12 }}
          tickFormatter={(value: string) => {
            // 格式化时间戳为 HH:mm 或 MM-dd
            const date = new Date(value);
            const now = new Date();
            const diffHours = (now.getTime() - date.getTime()) / (1000 * 60 * 60);

            if (diffHours < 24) {
              return date.toLocaleTimeString('zh-CN', {
                hour: '2-digit',
                minute: '2-digit',
              });
            } else {
              return date.toLocaleDateString('zh-CN', {
                month: '2-digit',
                day: '2-digit',
              });
            }
          }}
        />
        <YAxis tick={{ fontSize: 12 }} />
        <Tooltip
          formatter={(value: any) => {
            if (typeof value === 'number') {
              return value.toFixed(2);
            }
            return value;
          }}
          labelFormatter={(label: string) => {
            const date = new Date(label);
            return date.toLocaleString('zh-CN');
          }}
          contentStyle={{
            backgroundColor: '#fff',
            border: '1px solid #ccc',
            borderRadius: '4px',
            padding: '8px 12px',
          }}
        />
        {showLegend && <Legend />}

        {/* 为每条线渲染 Line 组件 */}
        {series.map((s, index) => (
          <Line
            key={s.key}
            type="monotone"
            dataKey={s.key}
            stroke={CHART_COLORS[index % CHART_COLORS.length]}
            dot={false}
            isAnimationActive={true}
            strokeWidth={2}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
};