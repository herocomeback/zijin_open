import Link from 'next/link';
import { ManifestGenerator } from '@/components/agents/ManifestGenerator';
import { Button } from '@/components/ui/Button';

export default function ManifestGeneratorPage() {
  return (
    <div className="p-8 space-y-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-xs uppercase tracking-wide text-primary">Agent 工厂 2.0</p>
          <h1 className="text-3xl font-bold">Manifest 生成器</h1>
          <p className="text-muted-foreground mt-1">
            填写基础信息即可生成 manifest.yaml，适合对接自定义 Pipeline。
          </p>
        </div>
        <Button asChild variant="outline">
          <Link href="/agents/getting-started">返回创建引导</Link>
        </Button>
      </div>
      <ManifestGenerator />
    </div>
  );
}

