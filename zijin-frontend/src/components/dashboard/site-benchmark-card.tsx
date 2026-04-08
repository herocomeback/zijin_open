import React, { useEffect, useState } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { getSiteBenchmark, SiteBenchmark } from '@/lib/api/metrics/benchmark';
import { listSites, Site } from '@/lib/api/registry/endpoints';

export function SiteBenchmarkCard() {
  const [sites, setSites] = useState<Site[]>([]);
  const [selectedSiteId, setSelectedSiteId] = useState<string>('');
  const [benchmark, setBenchmark] = useState<SiteBenchmark | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    // Load sites initially
    listSites({ limit: 50 }).then(data => {
      setSites(data.sites || []);
      if (data.sites?.length > 0) {
        setSelectedSiteId(data.sites[0].id);
      }
    });
  }, []);

  useEffect(() => {
    if (!selectedSiteId) return;

    setLoading(true);
    getSiteBenchmark(selectedSiteId)
      .then(setBenchmark)
      .catch(() => setBenchmark(null))
      .finally(() => setLoading(false));
  }, [selectedSiteId]);

  if (!sites.length) return null;

  return (
    <Card className="col-span-1 lg:col-span-2">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-lg font-semibold">站点对标 (Benchmark)</CardTitle>
        <Select value={selectedSiteId} onValueChange={setSelectedSiteId}>
          <SelectTrigger className="w-[180px] h-8">
            <SelectValue placeholder="选择站点" />
          </SelectTrigger>
          <SelectContent>
            {sites.map(s => (
              <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </CardHeader>
      <CardContent className="pt-4 space-y-4">
        {loading ? (
          <div className="text-sm text-muted-foreground text-center py-4">加载中...</div>
        ) : !benchmark?.benchmark_available ? (
          <div className="text-sm text-muted-foreground text-center py-4 border border-dashed rounded-lg">
            {benchmark?.error === 'No peers in group' 
              ? '该站点所在组没有其他站点可对标' 
              : benchmark?.error || '暂无对标数据'}
          </div>
        ) : (
          <div className="space-y-4">
             <div className="flex justify-between text-xs text-muted-foreground mb-2">
               <span>同组站点数: {benchmark.peer_count}</span>
               <span>组数: {benchmark.group_count}</span>
             </div>

            {/* Metrics Grid */}
            <div className="grid grid-cols-2 gap-4">
              <MetricItem 
                label="内容评分 (Avg Score)" 
                myVal={benchmark.my_metrics?.avg_score || 0} 
                peerVal={benchmark.peer_avg?.avg_score || 0}
                rank={benchmark.ranking?.avg_score}
                format={v => v.toFixed(1)}
              />
              <MetricItem 
                label="执行成功率 (Success Rate)" 
                myVal={benchmark.my_metrics?.success_rate || 0} 
                peerVal={benchmark.peer_avg?.success_rate || 0}
                rank={benchmark.ranking?.success_rate}
                format={v => `${v.toFixed(1)}%`}
              />
               <MetricItem 
                label="平均成本 (Avg Cost)" 
                myVal={benchmark.my_metrics?.avg_cost || 0} 
                peerVal={benchmark.peer_avg?.avg_cost || 0}
                rank={benchmark.ranking?.avg_cost}
                format={v => `$${v.toFixed(4)}`}
                inverse // Lower is better
              />
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function MetricItem({ 
  label, 
  myVal, 
  peerVal, 
  rank, 
  format,
  inverse = false 
}: { 
  label: string; 
  myVal: number; 
  peerVal: number; 
  rank?: string;
  format: (v: number) => string;
  inverse?: boolean;
}) {
  // Simple calc for bar width relative to peer (peer is 50% mark if possible, but let's just do simple linear)
  // Let's assume max scale is max(my, peer) * 1.2
  const max = Math.max(myVal, peerVal) * 1.2 || 1;
  const myPct = Math.min((myVal / max) * 100, 100);
  const peerPct = Math.min((peerVal / max) * 100, 100);

  const isBetter = inverse ? myVal < peerVal : myVal > peerVal;
  const colorClass = isBetter ? "bg-green-500" : "bg-yellow-500";

  return (
    <div className="border rounded-md p-3 space-y-2">
      <div className="flex justify-between items-start">
        <span className="text-xs font-medium text-foreground">{label}</span>
        {rank && <span className="text-[10px] px-1.5 py-0.5 rounded bg-muted text-muted-foreground">{rank}</span>}
      </div>
      <div className="flex items-baseline gap-2">
        <span className="text-lg font-bold text-foreground">{format(myVal)}</span>
        <span className="text-xs text-muted-foreground">vs {format(peerVal)}</span>
      </div>
      
      <div className="space-y-1 pt-1">
        {/* My Bar */}
        <div className="h-1.5 w-full bg-muted rounded-full overflow-hidden">
          <div className={`h-full ${colorClass}`} style={{ width: `${myPct}%` }} />
        </div>
        {/* Peer Marker (using a second bar for simplicity in this MVP) */}
        <div className="h-1.5 w-full bg-muted rounded-full overflow-hidden opacity-50">
           <div className="h-full bg-muted-foreground/50" style={{ width: `${peerPct}%` }} />
        </div>
      </div>
    </div>
  )
}

