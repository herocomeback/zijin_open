'use client';

import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { JsonViewer } from '@/components/ui/JsonViewer';
import type { MetaAgentReviewRead, ReviewIssue, ReviewSuggestion, ReviewSummary } from '@/lib/api/meta-agent/types';
import { CheckCircle2, XCircle, AlertTriangle, Info, Clock, DollarSign } from 'lucide-react';

interface ReviewReportViewerProps {
  review: MetaAgentReviewRead;
  compact?: boolean;
}

export function ReviewReportViewer({ review, compact = false }: ReviewReportViewerProps) {
  const summary = review.summary;

  const getSeverityBadge = (severity: string) => {
    const variants: Record<string, { variant: 'destructive' | 'default' | 'secondary'; icon: React.ReactNode }> = {
      blocking: { variant: 'destructive', icon: <XCircle className="w-3 h-3" /> },
      warning: { variant: 'default', icon: <AlertTriangle className="w-3 h-3" /> },
      info: { variant: 'secondary', icon: <Info className="w-3 h-3" /> },
    };
    const config = variants[severity] || variants.info;
    return (
      <Badge variant={config.variant} className="flex items-center gap-1">
        {config.icon}
        {severity}
      </Badge>
    );
  };

  const getPriorityBadge = (priority?: string) => {
    if (!priority) return null;
    const colors: Record<string, string> = {
      high: 'bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200',
      medium: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200',
      low: 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200',
    };
    return (
      <Badge className={colors[priority] || 'bg-gray-100 text-gray-800'}>
        {priority}
      </Badge>
    );
  };

  const getScoreColor = (score: number | null | undefined) => {
    if (score == null) return 'text-muted-foreground';
    if (score >= 0.8) return 'text-green-600 dark:text-green-400';
    if (score >= 0.6) return 'text-yellow-600 dark:text-yellow-400';
    return 'text-red-600 dark:text-red-400';
  };

  // 格式化审查类型显示名称
  const getReviewTypeLabel = (type: string) => {
    const labels: Record<string, string> = {
      'initial_review': '初始审查',
      'release_review': '发布审查',
      'manual_review': '手动审查',
    };
    return labels[type] || type;
  };

  // 格式化source显示名称
  const getSourceLabel = (source: string) => {
    const labels: Record<string, string> = {
      'gitea': 'Gitea',
      'generated': '生成代码',
    };
    return labels[source] || source;
  };

  return (
    <div className="space-y-4">
      {/* 审查摘要 */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex-1">
              <CardTitle className="text-lg mb-1">
                {getReviewTypeLabel(review.review_type)} - {getSourceLabel(review.source)}
              </CardTitle>
              <div className="text-sm text-muted-foreground">
                {new Date(review.created_at).toLocaleString('zh-CN', {
                  year: 'numeric',
                  month: '2-digit',
                  day: '2-digit',
                  hour: '2-digit',
                  minute: '2-digit',
                  second: '2-digit',
                })}
                {review.commit_sha && (
                  <span className="ml-2 font-mono text-xs">
                    ({review.commit_sha.substring(0, 8)})
                  </span>
                )}
              </div>
            </div>
            <div className="flex items-center gap-2">
              {review.passed !== undefined && (
                review.passed ? (
                  <Badge variant="default" className="bg-green-600">
                    <CheckCircle2 className="w-3 h-3 mr-1" />
                    通过
                  </Badge>
                ) : (
                  <Badge variant="destructive">
                    <XCircle className="w-3 h-3 mr-1" />
                    未通过
                  </Badge>
                )
              )}
              <Badge variant="outline">{getReviewTypeLabel(review.review_type)}</Badge>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* 评分 */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <div className="text-sm text-muted-foreground">完整度评分</div>
              <div className={`text-2xl font-bold ${getScoreColor(summary.completeness_score ?? 0)}`}>
                {summary.completeness_score != null ? `${(summary.completeness_score * 100).toFixed(0)}%` : '—'}
              </div>
            </div>
            <div>
              <div className="text-sm text-muted-foreground">质量评分</div>
              <div className={`text-2xl font-bold ${getScoreColor(summary.quality_score ?? 0)}`}>
                {summary.quality_score != null ? `${(summary.quality_score * 100).toFixed(0)}%` : '—'}
              </div>
            </div>
            <div>
              <div className="text-sm text-muted-foreground">阻塞性问题</div>
              <div className="text-2xl font-bold text-red-600 dark:text-red-400">
                {summary.blocking_issues_count}
              </div>
            </div>
            <div>
              <div className="text-sm text-muted-foreground">警告</div>
              <div className="text-2xl font-bold text-yellow-600 dark:text-yellow-400">
                {summary.warning_issues_count}
              </div>
            </div>
          </div>

          {/* 总体评估 */}
          {summary.overall_assessment && (
            <div className="pt-2 border-t">
              <div className="text-sm font-semibold mb-1">总体评估</div>
              <p className="text-sm text-muted-foreground">{summary.overall_assessment}</p>
            </div>
          )}

          {/* LLM 元数据 */}
          {review.llm_model && (
            <div className="pt-2 border-t space-y-2">
              <div className="text-sm font-semibold mb-2">审查信息</div>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                <div>
                  <div className="text-muted-foreground">模型</div>
                  <div className="font-mono">{review.llm_model}</div>
                </div>
                {review.llm_tokens_used !== undefined && (
                  <div>
                    <div className="text-muted-foreground">Token 数</div>
                    <div>{review.llm_tokens_used.toLocaleString()}</div>
                  </div>
                )}
                {review.llm_cost_usd != null && (
                  <div>
                    <div className="text-muted-foreground flex items-center gap-1">
                      <DollarSign className="w-3 h-3" />
                      成本
                    </div>
                    <div>${review.llm_cost_usd.toFixed(4)}</div>
                  </div>
                )}
                {review.review_time_ms != null && (
                  <div>
                    <div className="text-muted-foreground flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      耗时
                    </div>
                    <div>{(review.review_time_ms / 1000).toFixed(1)}s</div>
                  </div>
                )}
              </div>
            </div>
          )}

        </CardContent>
      </Card>

      {/* 问题列表 */}
      {review.issues && review.issues.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">
              问题列表 ({review.issues.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {review.issues.map((issue: ReviewIssue) => (
              <div key={issue.id} className="border rounded-lg p-4 space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      {getSeverityBadge(issue.severity)}
                      <span className="font-semibold">{issue.title}</span>
                    </div>
                    <div className="text-sm text-muted-foreground mb-2">{issue.description}</div>
                    {issue.location && (
                      <div className="text-xs text-muted-foreground font-mono mb-2">
                        {issue.location.file}
                        {issue.location.line_start !== undefined && (
                          `:${issue.location.line_start}${issue.location.line_end !== undefined ? `-${issue.location.line_end}` : ''}`
                        )}
                      </div>
                    )}
                    {issue.suggestion && (
                      <div className="text-sm bg-blue-50 dark:bg-blue-900/20 p-2 rounded border border-blue-200 dark:border-blue-800">
                        <div className="font-semibold text-blue-900 dark:text-blue-200 mb-1">建议</div>
                        <div className="text-blue-800 dark:text-blue-300">{issue.suggestion}</div>
                      </div>
                    )}
                    {issue.code_snippet && (
                      <div className="mt-2">
                        <div className="text-xs text-muted-foreground mb-1">代码片段</div>
                        <pre className="text-xs bg-muted p-2 rounded overflow-x-auto">
                          <code>{issue.code_snippet}</code>
                        </pre>
                      </div>
                    )}
                    {issue.suggested_fix && (
                      <div className="mt-2">
                        <div className="text-xs text-muted-foreground mb-1">建议修复</div>
                        <pre className="text-xs bg-green-50 dark:bg-green-900/20 p-2 rounded overflow-x-auto border border-green-200 dark:border-green-800">
                          <code>{issue.suggested_fix}</code>
                        </pre>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* 改进建议 */}
      {review.suggestions && review.suggestions.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">
              改进建议 ({review.suggestions.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {review.suggestions.map((suggestion: ReviewSuggestion) => (
              <div key={suggestion.id} className="border rounded-lg p-3 space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold">{suggestion.title}</span>
                  {getPriorityBadge(suggestion.priority)}
                  <Badge variant="outline" className="text-xs">{suggestion.category}</Badge>
                </div>
                <div className="text-sm text-muted-foreground">{suggestion.description}</div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* 完整 JSON（展开模式） */}
      {!compact && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">完整数据</CardTitle>
          </CardHeader>
          <CardContent>
            <JsonViewer data={review} />
          </CardContent>
        </Card>
      )}
    </div>
  );
}

