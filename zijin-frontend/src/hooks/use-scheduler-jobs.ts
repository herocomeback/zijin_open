import { useCallback, useEffect, useState } from 'react';
import { getSchedulerJobs } from '@/lib/api/scheduler/endpoints';
import type { SchedulerJob, SchedulerJobsQueryParams } from '@/lib/api/scheduler/types';

export function useSchedulerJobs(params?: SchedulerJobsQueryParams) {
  const [jobs, setJobs] = useState<SchedulerJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchJobs = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getSchedulerJobs(params);
      setJobs(data);
      setError(null);
    } catch (err) {
      const fallback = err instanceof Error ? err.message : '加载调度任务失败';
      setError(fallback);
    } finally {
      setLoading(false);
    }
  }, [params]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  return {
    jobs,
    setJobs,
    loading,
    error,
    refresh: fetchJobs,
  };
}
