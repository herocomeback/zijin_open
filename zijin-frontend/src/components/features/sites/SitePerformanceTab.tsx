import React, { useEffect, useState } from 'react';
import { useInsights } from '@/hooks/use-insights';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/Table';
import Link from 'next/link';

interface SitePerformanceTabProps {
  siteId: string;
}

export function SitePerformanceTab({ siteId }: SitePerformanceTabProps) {
  // Reuse existing insights hook but filter by site and tag
  const { insights, loading, refresh } = useInsights({ site_id: siteId }); // Assuming useInsights supports siteId filter in API or we filter client side

  // Client-side filter for now if hook doesn't support it
  const performanceInsights = insights.filter(
    (i) => i.site_id === siteId && i.tags?.some((t) => ['content', 'high_performer', 'low_performer', 'trending'].includes(t))
  );

  if (loading) return <div className="p-8 text-center text-gray-500">加载中...</div>;
  if (performanceInsights.length === 0) return <div className="p-8 text-center text-gray-500">暂无效果洞见</div>;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4">
        {performanceInsights.map((insight) => (
          <div key={insight.id} className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
            <div className="flex justify-between items-start">
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <h3 className="font-medium text-slate-900">{insight.title}</h3>
                  <span className={`px-2 py-0.5 text-xs rounded-full ${
                    insight.severity === 'info' ? 'bg-blue-100 text-blue-700' :
                    insight.severity === 'warning' ? 'bg-amber-100 text-amber-700' :
                    'bg-gray-100 text-gray-700'
                  }`}>
                    {insight.severity}
                  </span>
                </div>
                <p className="text-sm text-gray-600 mb-2">{insight.description}</p>
                {insight.primary_metric && (
                  <div className="text-sm font-mono text-slate-700 bg-slate-50 inline-block px-2 py-1 rounded">
                    {insight.primary_metric}
                  </div>
                )}
              </div>
              <div className="text-xs text-gray-400 whitespace-nowrap ml-4">
                {new Date(insight.created_at).toLocaleDateString()}
              </div>
            </div>
            {insight.next_action && (
              <div className="mt-3 text-xs text-blue-600 flex items-center gap-1">
                <span>💡 建议操作:</span>
                <span>{insight.next_action}</span>
              </div>
            )}
             {insight.tags && (
                <div className="mt-3 flex gap-2">
                  {insight.tags.map(tag => (
                    <span key={tag} className="text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded">#{tag}</span>
                  ))}
                </div>
             )}
          </div>
        ))}
      </div>
    </div>
  );
}

