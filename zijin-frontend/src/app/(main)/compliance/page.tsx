'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  listWordLists,
  createWordList,
  deleteWordList,
  updateWordList,
  type WordList,
} from '@/lib/api/registry/compliance';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/Table';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/components/ui/use-toast';
import { Badge } from '@/components/ui/badge';
import { ChevronDownIcon, ChevronUpIcon, TrashIcon } from '@radix-ui/react-icons';

function splitMultiline(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}

export default function ComplianceWordListsPage() {
  const { toast } = useToast();

  const [lists, setLists] = useState<WordList[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [siteFilter, setSiteFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState<'active' | 'inactive' | 'all'>('all');
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const [formState, setFormState] = useState({
    name: '',
    description: '',
    siteId: '',
    category: 'general',
    action: 'warn',
    replacement: '',
    words: '',
    regex_patterns: '',
  });
  const [creating, setCreating] = useState(false);

  const loadLists = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listWordLists({
        search: search || undefined,
        site_id: siteFilter || undefined,
        status: statusFilter === 'all' ? undefined : statusFilter,
      });
      setLists(data);
    } catch (error) {
      toast({
        variant: 'destructive',
        title: '加载失败',
        description: String(error),
      });
    } finally {
      setLoading(false);
    }
  }, [search, siteFilter, statusFilter, toast]);

  useEffect(() => {
    loadLists();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, siteFilter, statusFilter]);

  const sortedLists = useMemo(
    () => [...lists].sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()),
    [lists],
  );

  const handleCreate = async () => {
    if (!formState.name.trim()) {
      toast({ variant: 'destructive', title: '请输入词库名称' });
      return;
    }
    const words = splitMultiline(formState.words);
    const regexPatterns = splitMultiline(formState.regex_patterns);
    if (words.length === 0 && regexPatterns.length === 0) {
      toast({ variant: 'destructive', title: '至少填写一个词或正则' });
      return;
    }
    if (formState.action === 'replace' && !formState.replacement.trim()) {
      toast({ variant: 'destructive', title: '替换模式需要填写替换内容' });
      return;
    }
    try {
      setCreating(true);
      await createWordList({
        name: formState.name.trim(),
        description: formState.description.trim() || undefined,
        site_id: formState.siteId.trim() || undefined,
        category: formState.category,
        action: formState.action as 'warn' | 'block' | 'replace',
        replacement: formState.replacement.trim() || undefined,
        words,
        regex_patterns: regexPatterns,
      });
      toast({ title: '词库创建成功' });
      setFormState({
        name: '',
        description: '',
        siteId: '',
        category: 'general',
        action: 'warn',
        replacement: '',
        words: '',
        regex_patterns: '',
      });
      loadLists();
    } catch (error) {
      toast({ variant: 'destructive', title: '创建失败', description: String(error) });
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('确认删除该敏感词库？该操作不可恢复')) return;
    try {
      await deleteWordList(id);
      toast({ title: '已删除词库' });
      setLists((prev) => prev.filter((item) => item.id !== id));
    } catch (error) {
      toast({ variant: 'destructive', title: '删除失败', description: String(error) });
    }
  };

  const toggleStatus = async (list: WordList) => {
    const nextStatus = list.status === 'active' ? 'inactive' : 'active';
    try {
      const updated = await updateWordList(list.id, { status: nextStatus });
      setLists((prev) => prev.map((item) => (item.id === list.id ? updated : item)));
      toast({ title: nextStatus === 'active' ? '已启用' : '已停用' });
    } catch (error) {
      toast({ variant: 'destructive', title: '更新状态失败', description: String(error) });
    }
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-foreground">敏感词库管理</h1>
          <p className="text-sm text-muted-foreground">维护站点/全局敏感词集合，供合规 Agent 复用</p>
        </div>
        <div className="flex flex-col sm:flex-row gap-3 w-full lg:w-auto">
          <Input placeholder="搜索名称..." value={search} onChange={(e) => setSearch(e.target.value)} />
          <Input
            placeholder="按站点 ID 过滤"
            value={siteFilter}
            onChange={(e) => setSiteFilter(e.target.value)}
          />
          <Select value={statusFilter} onValueChange={(value) => setStatusFilter(value as any)}>
            <SelectTrigger className="w-32">
              <SelectValue placeholder="状态" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部</SelectItem>
              <SelectItem value="active">启用</SelectItem>
              <SelectItem value="inactive">停用</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="bg-card border border-border p-4 rounded-lg space-y-4">
        <h2 className="text-lg font-semibold text-foreground">新建词库</h2>
        <div className="grid md:grid-cols-2 gap-4">
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">词库名称 *</label>
            <Input
              value={formState.name}
              onChange={(e) => setFormState((prev) => ({ ...prev, name: e.target.value }))}
              placeholder="例如：站点-政务词库"
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">站点 ID (可选)</label>
            <Input
              value={formState.siteId}
              onChange={(e) => setFormState((prev) => ({ ...prev, siteId: e.target.value }))}
              placeholder="留空 = 全局"
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">分类</label>
            <Select
              value={formState.category}
              onValueChange={(value) => setFormState((prev) => ({ ...prev, category: value }))}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="general">通用</SelectItem>
                <SelectItem value="political">政治</SelectItem>
                <SelectItem value="violence">暴力</SelectItem>
                <SelectItem value="adult">成人</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">策略</label>
            <Select
              value={formState.action}
              onValueChange={(value) => setFormState((prev) => ({ ...prev, action: value }))}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="warn">警告</SelectItem>
                <SelectItem value="block">阻断</SelectItem>
                <SelectItem value="replace">替换</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
        {formState.action === 'replace' && (
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">替换为</label>
            <Input
              value={formState.replacement}
              onChange={(e) => setFormState((prev) => ({ ...prev, replacement: e.target.value }))}
              placeholder="例如：***"
            />
          </div>
        )}
        <div className="space-y-2">
          <label className="text-xs font-medium text-muted-foreground">描述</label>
          <Textarea
            value={formState.description}
            onChange={(e) => setFormState((prev) => ({ ...prev, description: e.target.value }))}
            rows={2}
          />
        </div>
        <div className="grid md:grid-cols-2 gap-4">
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">词列表 (一行一个)</label>
            <Textarea
              value={formState.words}
              onChange={(e) => setFormState((prev) => ({ ...prev, words: e.target.value }))}
              rows={4}
              placeholder="禁止词一\n禁止词二"
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-medium text-muted-foreground">正则列表 (一行一个)</label>
            <Textarea
              value={formState.regex_patterns}
              onChange={(e) => setFormState((prev) => ({ ...prev, regex_patterns: e.target.value }))}
              rows={4}
              placeholder="例如：(?i)禁止词.*"
            />
          </div>
        </div>
        <div className="flex justify-end">
          <Button onClick={handleCreate} disabled={creating}>
            {creating ? '创建中...' : '创建词库'}
          </Button>
        </div>
      </div>

      <div className="border rounded-md overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>名称</TableHead>
              <TableHead>作用域</TableHead>
              <TableHead>分类</TableHead>
              <TableHead>策略</TableHead>
              <TableHead>条目数</TableHead>
              <TableHead>状态</TableHead>
              <TableHead className="text-right">操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableRow>
                <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">
                  加载中...
                </TableCell>
              </TableRow>
            ) : sortedLists.length === 0 ? (
              <TableRow>
                <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">
                  暂无词库，可先创建
                </TableCell>
              </TableRow>
            ) : (
              sortedLists.map((list) => {
                const isExpanded = expandedId === list.id;
                const wordsCount = (list.words?.length || 0) + (list.regex_patterns?.length || 0);
                return (
                  <React.Fragment key={list.id}>
                    <TableRow className="cursor-pointer" onClick={() => setExpandedId(isExpanded ? null : list.id)}>
                      <TableCell className="font-medium flex items-center gap-2">
                        {isExpanded ? <ChevronUpIcon /> : <ChevronDownIcon />}
                        {list.name}
                      </TableCell>
                      <TableCell className="text-sm text-muted-foreground">{list.site_id ? '站点' : '全局'}</TableCell>
                      <TableCell>
                        <Badge variant="outline">{list.category}</Badge>
                      </TableCell>
                      <TableCell>
                        <Badge variant={list.action === 'block' ? 'destructive' : 'secondary'}>
                          {list.action.toUpperCase()}
                        </Badge>
                      </TableCell>
                      <TableCell>{wordsCount}</TableCell>
                      <TableCell>
                        <Badge variant={list.status === 'active' ? 'secondary' : 'outline'}>{list.status}</Badge>
                      </TableCell>
                      <TableCell className="text-right space-x-2">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={(e: React.MouseEvent) => {
                            e.stopPropagation();
                            toggleStatus(list);
                          }}
                        >
                          {list.status === 'active' ? '停用' : '启用'}
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="text-gray-400 hover:text-red-600"
                          onClick={(e: React.MouseEvent) => {
                            e.stopPropagation();
                            handleDelete(list.id);
                          }}
                        >
                          <TrashIcon />
                        </Button>
                      </TableCell>
                    </TableRow>
                    {isExpanded && (
                      <TableRow>
                        <TableCell colSpan={7} className="bg-muted/50">
                          <div className="p-4 space-y-3 text-sm text-foreground">
                            <div>
                              <span className="font-medium">描述：</span>
                              {list.description || '—'}
                            </div>
                            {list.replacement && (
                              <div>
                                <span className="font-medium">替换为：</span>
                                {list.replacement}
                              </div>
                            )}
                            <div className="grid md:grid-cols-2 gap-4">
                              <div>
                                <p className="font-semibold mb-1">词列表</p>
                                <div className="bg-card border rounded p-2 max-h-48 overflow-auto text-xs">
                                  {list.words && list.words.length > 0 ? (
                                    <ul className="space-y-1">
                                      {list.words.map((word, idx) => (
                                        <li key={idx}>{word}</li>
                                      ))}
                                    </ul>
                                  ) : (
                                    <p className="text-muted-foreground">无</p>
                                  )}
                                </div>
                              </div>
                              <div>
                                <p className="font-semibold mb-1">正则表达式</p>
                                <div className="bg-card border rounded p-2 max-h-48 overflow-auto text-xs">
                                  {list.regex_patterns && list.regex_patterns.length > 0 ? (
                                    <ul className="space-y-1">
                                      {list.regex_patterns.map((pattern, idx) => (
                                        <li key={idx}>{pattern}</li>
                                      ))}
                                    </ul>
                                  ) : (
                                    <p className="text-muted-foreground">无</p>
                                  )}
                                </div>
                              </div>
                            </div>
                            <div className="text-xs text-muted-foreground">
                              <span>上次更新：</span>
                              {new Date(list.updated_at).toLocaleString('zh-CN')}
                            </div>
                          </div>
                        </TableCell>
                      </TableRow>
                    )}
                  </React.Fragment>
                );
              })
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
