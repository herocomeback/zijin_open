'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { getSite, getPlans } from '@/lib/api/registry/endpoints';
import type { SiteRead } from '@/lib/api/registry/types';
import { showErrorToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { SitePerformanceTab } from '@/components/features/sites/SitePerformanceTab';
import { SiteCostTab } from '@/components/features/sites/SiteCostTab';
import { ArrowLeftIcon, ExternalLinkIcon } from '@radix-ui/react-icons';

export default function SiteDetailPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;
  const [site, setSite] = useState<SiteRead | null>(null);
  const [planName, setPlanName] = useState<string>('-');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadSite() {
      try {
        const data = await getSite(id);
        setSite(data);
        
        if (data.default_plan_id) {
            try {
                // Optimistically fetch plans to resolve name, or fetch specific plan
                // Ideally we have getPlan(id), but for name resolution list might be cached/faster or just use getPlan
                // Let's just display ID for now or try to fetch if needed.
                // Actually, sidebar used a map from getPlans. Let's just show ID or fetch plan.
                // For simplicity, just ID or '-'
            } catch (e) {
                // ignore
            }
        }
      } catch (err) {
        showErrorToast(err, 'Failed to load site details');
        // router.push('/sites'); // Don't redirect automatically on error, let user see error
      } finally {
        setLoading(false);
      }
    }
    loadSite();
  }, [id]);

  if (loading) {
    return <div className="p-8 text-center text-muted-foreground">加载中...</div>;
  }

  if (!site) {
    return (
      <div className="p-8 text-center">
        <p className="text-red-500 mb-4">站点不存在或无法加载</p>
        <Link href="/sites">
          <Button variant="outline">返回列表</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="p-8 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Link href="/sites">
            <Button variant="ghost" size="icon">
              <ArrowLeftIcon className="h-5 w-5" />
            </Button>
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">{site.name}</h1>
            <div className="flex items-center gap-2 text-sm text-muted-foreground mt-1">
              <span className="font-mono">{site.url}</span>
              <span className="px-1.5 py-0.5 bg-muted rounded text-xs border border-slate-200">
                {site.status}
              </span>
            </div>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => window.open(site.url, '_blank')}>
            <ExternalLinkIcon className="mr-2 h-4 w-4" />
            访问站点
          </Button>
          {/* Edit button could go here, opening the dialog from parent context? 
              Or we replicate the dialog logic here. For now, focus on tabs. */}
        </div>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="overview" className="w-full">
        <TabsList className="w-full justify-start border-b rounded-none bg-transparent p-0 space-x-6">
          <TabsTrigger 
            value="overview" 
            className="rounded-none border-b-2 border-transparent px-4 py-2 data-[state=active]:border-blue-600 data-[state=active]:bg-transparent data-[state=active]:shadow-none"
          >
            概览
          </TabsTrigger>
          <TabsTrigger 
            value="performance" 
            className="rounded-none border-b-2 border-transparent px-4 py-2 data-[state=active]:border-blue-600 data-[state=active]:bg-transparent data-[state=active]:shadow-none"
          >
            内容效果
          </TabsTrigger>
          <TabsTrigger 
            value="cost" 
            className="rounded-none border-b-2 border-transparent px-4 py-2 data-[state=active]:border-blue-600 data-[state=active]:bg-transparent data-[state=active]:shadow-none"
          >
            成本报表
          </TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="mt-6 space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-card border border-border rounded-lg p-6 shadow-sm">
              <h3 className="text-lg font-semibold mb-4">站点宪法 (Constitution)</h3>
              <div className="bg-slate-50 rounded-md p-4 border border-slate-100">
                <JsonViewer data={site.constitution || {}} />
              </div>
            </div>
            <div className="space-y-6">
              <div className="bg-card border border-border rounded-lg p-6 shadow-sm">
                <h3 className="text-lg font-semibold mb-4">基本信息</h3>
                <dl className="space-y-4 text-sm">
                  <div>
                    <dt className="text-muted-foreground">ID</dt>
                    <dd className="font-mono text-xs break-all">{site.id}</dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">创建时间</dt>
                    <dd>{site.created_at ? new Date(site.created_at).toLocaleString() : '-'}</dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">默认计划</dt>
                    <dd className="font-mono text-xs break-all">
                        {site.default_plan_id ? (
                            <Link href={`/plans/editor/${site.default_plan_id}`} className="text-blue-600 hover:underline">
                                {site.default_plan_id}
                            </Link>
                        ) : '未设置'}
                    </dd>
                  </div>
                </dl>
              </div>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="performance" className="mt-6">
          <SitePerformanceTab siteId={id} />
        </TabsContent>

        <TabsContent value="cost" className="mt-6">
          <SiteCostTab siteId={id} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

