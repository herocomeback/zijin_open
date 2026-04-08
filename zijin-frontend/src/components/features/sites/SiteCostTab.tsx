import React, { useEffect, useState } from 'react';
import { getCostReport } from '@/lib/api/metrics/endpoints';
import type { CostReport } from '@/lib/api/metrics/types';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { showErrorToast } from '@/lib/toast';

interface SiteCostTabProps {
  siteId: string;
}

const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884d8'];

export function SiteCostTab({ siteId }: SiteCostTabProps) {
  const [report, setReport] = useState<CostReport | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const data = await getCostReport(siteId, 30);
        setReport(data);
      } catch (err) {
        showErrorToast(err, 'Failed to load cost report');
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [siteId]);

  if (loading) return <div className="p-8 text-center text-gray-500">加载中...</div>;
  if (!report) return <div className="p-8 text-center text-gray-500">暂无数据</div>;

  const dailyData = Object.entries(report.by_day)
    .map(([date, cost]) => ({ date, cost }))
    .sort((a, b) => a.date.localeCompare(b.date));

  const planData = Object.entries(report.by_plan).map(([planId, data]) => ({
    name: planId.slice(0, 8), // Shorten for display
    value: data.cost,
    fullId: planId,
  }));

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
          <div className="text-sm text-gray-500">总成本 (30天)</div>
          <div className="text-2xl font-bold text-slate-900">${report.total_cost_usd.toFixed(2)}</div>
        </div>
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
          <div className="text-sm text-gray-500">运行次数</div>
          <div className="text-2xl font-bold text-slate-900">{report.run_count}</div>
        </div>
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
          <div className="text-sm text-gray-500">平均单次成本</div>
          <div className="text-2xl font-bold text-slate-900">${report.avg_cost_per_run.toFixed(4)}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-white p-6 rounded-lg border border-slate-200 shadow-sm">
          <h3 className="text-lg font-semibold mb-4">日成本趋势</h3>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailyData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip formatter={(value: number) => [`$${value.toFixed(4)}`, 'Cost']} />
                <Bar dataKey="cost" fill="#8884d8" name="Cost (USD)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg border border-slate-200 shadow-sm">
          <h3 className="text-lg font-semibold mb-4">按计划分布</h3>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={planData}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={({ name, percent }: { name?: string; percent?: number }) =>
                    `${name || ''} ${((percent || 0) * 100).toFixed(0)}%`
                  }
                  outerRadius={80}
                  fill="#8884d8"
                  dataKey="value"
                >
                  {planData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(value: number) => [`$${value.toFixed(4)}`, 'Cost']} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}

