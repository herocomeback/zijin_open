import { requestJSON } from '@/lib/api/http';
import type { 
  SchedulerJob, 
  SchedulerJobCreateRequest, 
  SchedulerJobUpdateRequest,
  SchedulerJobsQueryParams 
} from './types';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

export { SchedulerJob }; // Re-export for convenience if needed

export async function listSchedulerJobs(params?: SchedulerJobsQueryParams): Promise<SchedulerJob[]> {
  return requestJSON<SchedulerJob[]>({
    method: 'GET',
    path: '/scheduler/jobs',
    baseUrl: API_BASE_URL,
    params,
  });
}

export const getSchedulerJobs = listSchedulerJobs;

export async function createSchedulerJob(data: SchedulerJobCreateRequest): Promise<SchedulerJob> {
  return requestJSON<SchedulerJob>({
    method: 'POST',
    path: '/scheduler/jobs',
    baseUrl: API_BASE_URL,
    body: data,
  });
}

export async function updateSchedulerJob(id: string, data: SchedulerJobUpdateRequest): Promise<SchedulerJob> {
  return requestJSON<SchedulerJob>({
    method: 'PUT',
    path: `/scheduler/jobs/${id}`,
    baseUrl: API_BASE_URL,
    body: data,
  });
}

export async function deleteSchedulerJob(id: string): Promise<void> {
  return requestJSON<void>({
    method: 'DELETE',
    path: `/scheduler/jobs/${id}`,
    baseUrl: API_BASE_URL,
  });
}
