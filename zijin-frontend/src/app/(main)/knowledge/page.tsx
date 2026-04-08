'use client';

import React, { useEffect, useState, useRef, useCallback } from 'react';
import {
  listKnowledgeBases,
  createKnowledgeBase,
  deleteKnowledgeBase,
  listDocuments,
  uploadDocument,
  addTextDocument,
  queryKnowledgeBase,
  KnowledgeBase,
  KnowledgeDocument
} from '@/lib/api/knowledge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/Dialog';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { useToast } from '@/components/ui/use-toast';
import { Badge } from '@/components/ui/badge';
import { TrashIcon, PlusIcon, MagnifyingGlassIcon, UploadIcon, FileTextIcon } from '@radix-ui/react-icons';

export default function KnowledgePage() {
  const [kbs, setKbs] = useState<KnowledgeBase[]>([]);
  const [selectedKb, setSelectedKb] = useState<KnowledgeBase | null>(null);
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [newKbName, setNewKbName] = useState('');
  const [docLoading, setDocLoading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  // RAG Test
  const [testQuery, setTestQuery] = useState('');
  const [testResults, setTestResults] = useState<any[]>([]);
  const [testing, setTesting] = useState(false);

  const { toast } = useToast();
  const loadingRef = useRef(false);
  const hasLoadedRef = useRef(false);

  const loadKbs = useCallback(async () => {
    if (loadingRef.current || hasLoadedRef.current) return;
    loadingRef.current = true;
    try {
      setLoading(true);
      const data = await listKnowledgeBases();
      setKbs(data);
      if (data.length > 0 && !selectedKb) {
        setSelectedKb(data[0]);
      }
      hasLoadedRef.current = true;
    } catch (error) {
      toast({ variant: 'destructive', title: '加载知识库失败', description: String(error) });
    } finally {
      setLoading(false);
      loadingRef.current = false;
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    loadKbs();
  }, [loadKbs]);

  useEffect(() => {
    if (selectedKb) {
      loadDocs(selectedKb.id);
      setTestResults([]);
      setTestQuery('');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedKb]);

  const loadDocs = async (kbId: string) => {
    try {
      setDocLoading(true);
      const data = await listDocuments(kbId);
      setDocuments(data);
    } catch (error) {
      toast({ variant: 'destructive', title: '加载文档失败', description: String(error) });
    } finally {
      setDocLoading(false);
    }
  };

  const handleCreateKb = async () => {
    if (!newKbName.trim()) return;
    try {
      await createKnowledgeBase({ name: newKbName });
      toast({ title: '知识库创建成功' });
      setShowCreateDialog(false);
      setNewKbName('');
      loadKbs();
    } catch (error) {
      toast({ variant: 'destructive', title: '创建失败', description: String(error) });
    }
  };

  const handleDeleteKb = async (id: string) => {
    if (!confirm('确认删除该知识库？这将清除所有索引数据。')) return;
    try {
      await deleteKnowledgeBase(id);
      toast({ title: '删除成功' });
      if (selectedKb?.id === id) setSelectedKb(null);
      loadKbs();
    } catch (error) {
      toast({ variant: 'destructive', title: '删除失败', description: String(error) });
    }
  };

  const handleUploadDoc = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selectedKb) return;

    try {
      await uploadDocument(selectedKb.id, file);
      toast({ title: '文档上传成功', description: '正在后台处理索引...' });
      loadDocs(selectedKb.id);
    } catch (error) {
      toast({ variant: 'destructive', title: '上传失败', description: String(error) });
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleTestQuery = async () => {
    if (!selectedKb || !testQuery.trim()) return;
    try {
      setTesting(true);
      const res = await queryKnowledgeBase(selectedKb.id, testQuery);
      setTestResults(res.results);
    } catch (error) {
      toast({ variant: 'destructive', title: '检索失败', description: String(error) });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="container mx-auto p-6 h-[calc(100vh-60px)] flex flex-col">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold">知识库管理 (Knowledge Base)</h1>
        <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
          <DialogTrigger asChild>
            <Button><PlusIcon className="mr-2" /> 新建知识库</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>创建新知识库</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <label className="text-sm font-medium">名称</label>
                <Input value={newKbName} onChange={(e) => setNewKbName(e.target.value)} placeholder="输入知识库名称..." />
              </div>
              <Button onClick={handleCreateKb} className="w-full">创建</Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      <div className="flex flex-1 gap-6 overflow-hidden">
        {/* Sidebar List */}
        <div className="w-64 border-r pr-4 overflow-y-auto flex flex-col gap-2">
          {loading ? (
            <div className="text-muted-foreground text-sm text-center mt-4">加载中...</div>
          ) : kbs.length === 0 ? (
            <div className="text-muted-foreground text-sm text-center mt-4">暂无知识库</div>
          ) : (
            kbs.map(kb => (
              <div
                key={kb.id}
                onClick={() => setSelectedKb(kb)}
                className={`p-3 rounded cursor-pointer flex justify-between items-center group ${
                  selectedKb?.id === kb.id ? 'bg-primary/10 border-primary border' : 'hover:bg-muted border border-transparent'
                }`}
              >
                <div className="truncate font-medium text-sm text-foreground">{kb.name}</div>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-6 w-6 opacity-0 group-hover:opacity-100 text-muted-foreground hover:text-destructive"
                  onClick={(e: React.MouseEvent) => { e.stopPropagation(); handleDeleteKb(kb.id); }}
                >
                  <TrashIcon className="h-3 w-3" />
                </Button>
              </div>
            ))
          )}
        </div>

        {/* Main Content */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {selectedKb ? (
            <Tabs defaultValue="documents" className="flex-1 flex flex-col">
              <div className="border-b pb-2 mb-4">
                <div className="flex justify-between items-end">
                  <div>
                    <h2 className="text-xl font-bold">{selectedKb.name}</h2>
                    <p className="text-sm text-muted-foreground">Collection: {selectedKb.collection_name} • Model: {selectedKb.embedding_model}</p>
                  </div>
                  <TabsList>
                    <TabsTrigger value="documents">文档列表</TabsTrigger>
                    <TabsTrigger value="test">检索测试</TabsTrigger>
                  </TabsList>
                </div>
              </div>

              <TabsContent value="documents" className="flex-1 overflow-hidden flex flex-col space-y-4">
                <div className="flex justify-between items-center">
                  <div className="text-sm text-muted-foreground">共 {documents.length} 个文档</div>
                  <div>
                    <input
                      type="file"
                      ref={fileInputRef}
                      onChange={handleUploadDoc}
                      className="hidden"
                      accept=".txt,.md,.pdf,.docx"
                    />
                    <Button size="sm" variant="outline" onClick={() => fileInputRef.current?.click()}>
                      <UploadIcon className="mr-2 h-4 w-4" /> 上传文档
                    </Button>
                  </div>
                </div>

                <div className="flex-1 overflow-y-auto border border-border rounded-md">
                  <table className="w-full text-sm">
                    <thead className="bg-muted sticky top-0">
                      <tr>
                        <th className="text-left p-3 font-medium text-foreground">文档标题</th>
                        <th className="text-left p-3 font-medium text-foreground">状态</th>
                        <th className="text-left p-3 font-medium text-foreground">类型</th>
                        <th className="text-left p-3 font-medium text-foreground">上传时间</th>
                      </tr>
                    </thead>
                    <tbody>
                      {docLoading ? (
                        <tr><td colSpan={4} className="p-8 text-center text-muted-foreground">加载中...</td></tr>
                      ) : documents.length === 0 ? (
                        <tr><td colSpan={4} className="p-8 text-center text-muted-foreground">暂无文档</td></tr>
                      ) : (
                        documents.map(doc => (
                          <tr key={doc.id} className="border-t border-border hover:bg-muted/50">
                            <td className="p-3 flex items-center gap-2">
                              <FileTextIcon className="text-muted-foreground" />
                              <span className="truncate max-w-[200px] text-foreground" title={doc.title}>{doc.title}</span>
                            </td>
                            <td className="p-3">
                              <Badge variant={
                                doc.status === 'indexed' ? 'default' : 
                                doc.status === 'failed' ? 'destructive' : 'secondary'
                              }>
                                {doc.status}
                              </Badge>
                              {doc.error_message && (
                                <span className="ml-2 text-xs text-red-500 truncate max-w-[150px] inline-block align-bottom" title={doc.error_message}>
                                  {doc.error_message}
                                </span>
                              )}
                            </td>
                            <td className="p-3 text-muted-foreground">{doc.source_type}</td>
                            <td className="p-3 text-muted-foreground">{new Date(doc.created_at).toLocaleDateString()}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </TabsContent>

              <TabsContent value="test" className="flex-1 flex flex-col space-y-4 overflow-hidden">
                <div className="flex gap-2">
                  <Input 
                    value={testQuery}
                    onChange={(e) => setTestQuery(e.target.value)}
                    placeholder="输入查询语句进行语义检索测试..."
                    onKeyDown={(e) => e.key === 'Enter' && handleTestQuery()}
                  />
                  <Button onClick={handleTestQuery} disabled={testing}>
                    {testing ? '检索中...' : <><MagnifyingGlassIcon className="mr-2" /> 搜索</>}
                  </Button>
                </div>

                <div className="flex-1 overflow-y-auto space-y-4 p-1">
                  {testResults.map((result, idx) => (
                    <Card key={idx}>
                      <CardHeader className="py-3 px-4 bg-muted/50 border-b border-border">
                        <div className="flex justify-between items-center">
                          <span className="text-sm font-medium text-primary">
                            {result.metadata?.title || 'Unknown Source'} (Chunk {result.metadata?.chunk_index})
                          </span>
                          <span className="text-xs text-muted-foreground">
                            Distance: {result.distance?.toFixed(4)}
                          </span>
                        </div>
                      </CardHeader>
                      <CardContent className="p-4 text-sm text-foreground leading-relaxed whitespace-pre-wrap">
                        {result.document}
                      </CardContent>
                    </Card>
                  ))}
                  {testResults.length === 0 && !testing && (
                    <div className="text-center text-muted-foreground mt-10">
                      输入查询词以测试 RAG 检索效果
                    </div>
                  )}
                </div>
              </TabsContent>
            </Tabs>
          ) : (
            <div className="flex-1 flex items-center justify-center text-muted-foreground">
              请选择或创建一个知识库
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

