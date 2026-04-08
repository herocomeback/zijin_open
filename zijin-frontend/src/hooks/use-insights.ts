import { useCallback, useEffect, useMemo, useState } from 'react';
import { getInsights } from '@/lib/api/insights/endpoints';
import type { Insight, InsightsQueryParams, InsightSeverity } from '@/lib/api/insights/types';

export interface UseInsightsResult {
  insights: Insight[];
  loading: boolean;
  error: string | null;
  refresh: () => void;
  availableSeverities: InsightSeverity[];
}

export function useInsights(params?: InsightsQueryParams): UseInsightsResult {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchInsights = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getInsights(params);
      setInsights(data);
      setError(null);
    } catch (err) {
      const fallbackMessage = err instanceof Error ? err.message : '加载洞见失败';
      setError(fallbackMessage);
    } finally {
      setLoading(false);
    }
  }, [params]);

  useEffect(() => {
    fetchInsights();
  }, [fetchInsights]);

  const availableSeverities = useMemo(() => {
    const severitySet = new Set<InsightSeverity>();
    insights.forEach((item) => severitySet.add(item.severity));
    return Array.from(severitySet);
  }, [insights]);

  return {
    insights,
    loading,
    error,
    refresh: fetchInsights,
    availableSeverities,
  };
}
