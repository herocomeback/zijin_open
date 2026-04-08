'use client';

import React, { useEffect, useState, useRef, useCallback } from 'react';
import { listAssets, uploadAsset, deleteAsset, Asset } from '@/lib/api/assets';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Card, CardContent } from '@/components/ui/card';
import { useToast } from '@/components/ui/use-toast';
import { TrashIcon, UploadIcon, FileIcon, ImageIcon, VideoIcon, FileTextIcon } from '@radix-ui/react-icons';

export default function AssetsPage() {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [search, setSearch] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { toast } = useToast();
  const loadingRef = useRef(false);
  const lastSearchRef = useRef<string>('');
  const hasLoadedRef = useRef(false);

  const loadAssets = useCallback(async () => {
    // 防止并发调用
    if (loadingRef.current) return;
    // 如果搜索词没有变化，且已经加载过，则跳过
    if (search === lastSearchRef.current && hasLoadedRef.current) return;
    
    loadingRef.current = true;
    lastSearchRef.current = search;
    
    try {
      setLoading(true);
      const data = await listAssets({ search });
      setAssets(data);
      hasLoadedRef.current = true;
    } catch (error) {
      toast({
        variant: 'destructive',
        title: '加载失败',
        description: String(error),
      });
    } finally {
      setLoading(false);
      loadingRef.current = false;
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  useEffect(() => {
    hasLoadedRef.current = false; // 搜索词变化时重置标志
    loadAssets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    try {
      setUploading(true);
      await uploadAsset(file);
      toast({
        title: '上传成功',
        description: `${file.name} 已上传`,
      });
      loadAssets();
    } catch (error) {
      toast({
        variant: 'destructive',
        title: '上传失败',
        description: String(error),
      });
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('确认删除该素材？')) return;
    try {
      await deleteAsset(id);
      toast({ title: '删除成功' });
      setAssets(prev => prev.filter(a => a.id !== id));
    } catch (error) {
      toast({
        variant: 'destructive',
        title: '删除失败',
        description: String(error),
      });
    }
  };

  const getIcon = (type: string) => {
    if (type.startsWith('image')) return <ImageIcon className="w-8 h-8 text-blue-500" />;
    if (type.startsWith('video')) return <VideoIcon className="w-8 h-8 text-purple-500" />;
    if (type.startsWith('text') || type.includes('document')) return <FileTextIcon className="w-8 h-8 text-green-500" />;
    return <FileIcon className="w-8 h-8 text-muted-foreground" />;
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">素材库 (Assets)</h1>
        <div className="flex gap-2">
          <Input
            placeholder="搜索素材..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-64"
          />
          <div className="relative">
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleUpload}
              className="hidden"
              disabled={uploading}
            />
            <Button disabled={uploading} onClick={() => fileInputRef.current?.click()}>
              {uploading ? '上传中...' : (
                <>
                  <UploadIcon className="mr-2 h-4 w-4" /> 上传素材
                </>
              )}
            </Button>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="text-center py-10 text-muted-foreground">加载中...</div>
      ) : assets.length === 0 ? (
        <div className="text-center py-10 text-muted-foreground bg-card border border-border rounded border-dashed">
          暂无素材，请上传
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
          {assets.map((asset) => (
            <Card key={asset.id} className="group hover:shadow-md transition-shadow relative">
              <CardContent className="p-4 flex flex-col items-center space-y-3">
                <div className="w-full aspect-square bg-muted rounded flex items-center justify-center overflow-hidden">
                  {asset.asset_type === 'image' && asset.url ? (
                    <img src={asset.url} alt={asset.name} className="object-cover w-full h-full" />
                  ) : (
                    getIcon(asset.asset_type)
                  )}
                </div>
                <div className="w-full text-center">
                  <p className="font-medium truncate text-sm text-foreground" title={asset.name}>{asset.name}</p>
                  <p className="text-xs text-muted-foreground">{asset.mime_type || 'Unknown type'}</p>
                </div>
                
                <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity">
                  <Button
                    variant="destructive"
                    size="icon"
                    className="h-8 w-8"
                    onClick={(e: React.MouseEvent) => { e.stopPropagation(); handleDelete(asset.id); }}
                  >
                    <TrashIcon className="h-4 w-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

