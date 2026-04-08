import { makeRequest } from './client';

export interface SiteGroup {
  id: string;
  name: string;
  description?: string;
  shared_constitution?: any;
  shared_word_lists?: string[];
  created_at: string;
  updated_at: string;
}

export interface SiteGroupMember {
  site_id: string;
  group_id: string;
  role: 'owner' | 'member';
  created_at: string;
}

export interface CreateSiteGroupParams {
  name: string;
  description?: string;
  shared_constitution?: any;
  shared_word_lists?: string[];
}

export interface AddMemberParams {
  site_id: string;
  role: 'owner' | 'member';
}

export async function listSiteGroups(): Promise<SiteGroup[]> {
  return makeRequest<SiteGroup[]>('GET', '/site-groups');
}

export async function createSiteGroup(data: CreateSiteGroupParams): Promise<SiteGroup> {
  return makeRequest<SiteGroup>('POST', '/site-groups', { body: data });
}

export async function updateSiteGroup(id: string, data: Partial<CreateSiteGroupParams>): Promise<SiteGroup> {
  return makeRequest<SiteGroup>('PUT', `/site-groups/${id}`, { body: data });
}

export async function deleteSiteGroup(id: string): Promise<void> {
  return makeRequest<void>('DELETE', `/site-groups/${id}`);
}

export async function listGroupMembers(groupId: string): Promise<SiteGroupMember[]> {
  return makeRequest<SiteGroupMember[]>('GET', `/site-groups/${groupId}/members`);
}

export async function addGroupMember(groupId: string, data: AddMemberParams): Promise<SiteGroupMember> {
  return makeRequest<SiteGroupMember>('POST', `/site-groups/${groupId}/members`, { body: data });
}

export async function removeGroupMember(groupId: string, siteId: string): Promise<void> {
  return makeRequest<void>('DELETE', `/site-groups/${groupId}/members/${siteId}`);
}

