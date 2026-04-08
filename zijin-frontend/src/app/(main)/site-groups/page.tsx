'use client';

import React, { useEffect, useState } from 'react';
import {
  listSiteGroups,
  createSiteGroup,
  updateSiteGroup,
  deleteSiteGroup,
  listGroupMembers,
  addGroupMember,
  removeGroupMember,
  SiteGroup,
  SiteGroupMember
} from '@/lib/api/registry/site-groups';
import { listSites, Site } from '@/lib/api/registry/endpoints';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogTrigger } from '@/components/ui/Dialog';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { useToast } from '@/components/ui/use-toast';
import { PlusIcon, TrashIcon, ReloadIcon, PersonIcon } from '@radix-ui/react-icons';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';

export default function SiteGroupsPage() {
  const [groups, setGroups] = useState<SiteGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [sites, setSites] = useState<Site[]>([]);
  
  // Create Group Form
  const [openCreate, setOpenCreate] = useState(false);
  const [newGroupName, setNewGroupName] = useState('');
  const [newGroupDesc, setNewGroupDesc] = useState('');
  
  // Manage Members Form
  const [selectedGroup, setSelectedGroup] = useState<SiteGroup | null>(null);
  const [members, setMembers] = useState<SiteGroupMember[]>([]);
  const [memberLoading, setMemberLoading] = useState(false);
  const [newMemberSiteId, setNewMemberSiteId] = useState('');

  const { toast } = useToast();

  const loadData = async () => {
    try {
      setLoading(true);
      const [groupsData, sitesData] = await Promise.all([
        listSiteGroups(),
        listSites(),
      ]);
      // 确保 groupsData 是数组
      setGroups(Array.isArray(groupsData) ? groupsData : []);
      setSites(sitesData?.sites || []);
    } catch (error) {
      toast({ variant: 'destructive', title: '加载失败', description: String(error) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async () => {
    if (!newGroupName) return;
    try {
      await createSiteGroup({ name: newGroupName, description: newGroupDesc });
      toast({ title: '站点组创建成功' });
      setOpenCreate(false);
      loadData();
    } catch (error) {
      toast({ variant: 'destructive', title: '创建失败', description: String(error) });
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('确认删除该站点组？')) return;
    try {
      await deleteSiteGroup(id);
      setGroups(prev => prev.filter(g => g.id !== id));
      toast({ title: '删除成功' });
    } catch (error) {
      toast({ variant: 'destructive', title: '删除失败', description: String(error) });
    }
  };

  const openManageMembers = async (group: SiteGroup) => {
    setSelectedGroup(group);
    setMemberLoading(true);
    try {
      const membersData = await listGroupMembers(group.id);
      setMembers(membersData);
    } catch (error) {
      toast({ variant: 'destructive', title: '加载成员失败', description: String(error) });
    } finally {
      setMemberLoading(false);
    }
  };

  const handleAddMember = async () => {
    if (!selectedGroup || !newMemberSiteId) return;
    try {
      await addGroupMember(selectedGroup.id, { site_id: newMemberSiteId, role: 'member' });
      toast({ title: '成员添加成功' });
      // Refresh members
      const membersData = await listGroupMembers(selectedGroup.id);
      setMembers(membersData);
      setNewMemberSiteId('');
    } catch (error) {
      toast({ variant: 'destructive', title: '添加失败', description: String(error) });
    }
  };

  const handleRemoveMember = async (siteId: string) => {
    if (!selectedGroup) return;
    try {
      await removeGroupMember(selectedGroup.id, siteId);
      setMembers(prev => prev.filter(m => m.site_id !== siteId));
      toast({ title: '成员移除成功' });
    } catch (error) {
      toast({ variant: 'destructive', title: '移除失败', description: String(error) });
    }
  };

  const getSiteName = (siteId: string) => {
    const site = sites.find(s => s.id === siteId);
    return site ? site.name : siteId;
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">站点组管理 (Site Groups)</h1>
        <div className="flex gap-2">
          <Button variant="outline" onClick={loadData} disabled={loading}>
            <ReloadIcon className={`mr-2 h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> 刷新
          </Button>
          <Dialog open={openCreate} onOpenChange={setOpenCreate}>
            <DialogTrigger asChild>
              <Button><PlusIcon className="mr-2" /> 新建站点组</Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>新建站点组</DialogTitle>
              </DialogHeader>
              <div className="space-y-4 py-4">
                <div className="space-y-2">
                  <Label>名称</Label>
                  <Input value={newGroupName} onChange={e => setNewGroupName(e.target.value)} placeholder="e.g. 医疗内容矩阵" />
                </div>
                <div className="space-y-2">
                  <Label>描述</Label>
                  <Input value={newGroupDesc} onChange={e => setNewGroupDesc(e.target.value)} placeholder="可选描述" />
                </div>
              </div>
              <DialogFooter>
                <Button onClick={handleCreate}>创建</Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {loading ? (
        <div className="text-center py-10 text-muted-foreground">加载中...</div>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {groups.map(group => (
            <Card key={group.id}>
              <CardHeader>
                <CardTitle className="flex justify-between items-center">
                  {group.name}
                  <Button variant="ghost" size="icon" onClick={() => handleDelete(group.id)}>
                    <TrashIcon className="h-4 w-4 text-gray-400 hover:text-red-500" />
                  </Button>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground mb-4">{group.description || '无描述'}</p>
                <div className="flex justify-end">
                  <Button variant="outline" size="sm" onClick={() => openManageMembers(group)}>
                    <PersonIcon className="mr-2 h-4 w-4" /> 管理成员
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
          {groups.length === 0 && (
            <div className="col-span-full text-center py-10 text-gray-400 border border-dashed rounded-lg">
              暂无站点组
            </div>
          )}
        </div>
      )}

      {/* Manage Members Dialog */}
      <Dialog open={!!selectedGroup} onOpenChange={(open: boolean) => !open && setSelectedGroup(null)}>
        <DialogContent className="sm:max-w-[600px]">
          <DialogHeader>
            <DialogTitle>管理成员: {selectedGroup?.name}</DialogTitle>
          </DialogHeader>
          
          <div className="space-y-6 py-4">
            {/* Add Member */}
            <div className="flex gap-2 items-end">
              <div className="flex-1 space-y-2">
                <Label>添加站点</Label>
                <Select value={newMemberSiteId} onValueChange={setNewMemberSiteId}>
                  <SelectTrigger><SelectValue placeholder="选择要添加的站点" /></SelectTrigger>
                  <SelectContent>
                    {sites
                      .filter(s => !members.some(m => m.site_id === s.id))
                      .map(s => (
                        <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>
                      ))}
                  </SelectContent>
                </Select>
              </div>
              <Button onClick={handleAddMember} disabled={!newMemberSiteId}>添加</Button>
            </div>

            {/* Member List */}
            <div className="space-y-2">
              <Label>现有成员 ({members.length})</Label>
              <div className="border rounded-md divide-y max-h-[300px] overflow-y-auto">
                {memberLoading ? (
                  <div className="p-4 text-center text-muted-foreground">加载中...</div>
                ) : members.length === 0 ? (
                  <div className="p-4 text-center text-muted-foreground">暂无成员</div>
                ) : (
                  members.map(member => (
                    <div key={member.site_id} className="p-3 flex justify-between items-center">
                      <div>
                        <div className="font-medium">{getSiteName(member.site_id)}</div>
                        <div className="text-xs text-muted-foreground">ID: {member.site_id}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant="secondary">{member.role}</Badge>
                        <Button variant="ghost" size="icon" onClick={() => handleRemoveMember(member.site_id)}>
                          <TrashIcon className="h-4 w-4 text-red-500" />
                        </Button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

