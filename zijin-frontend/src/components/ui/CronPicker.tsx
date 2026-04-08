'use client';

import * as React from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Calendar, Clock, ChevronDown, ChevronUp } from 'lucide-react';
import cronstrue from 'cronstrue';
import 'cronstrue/locales/zh_CN';

type CronMode = 'hourly' | 'daily' | 'weekly' | 'monthly' | 'custom';

interface CronPickerProps {
  value: string;
  onChange: (value: string) => void;
  className?: string;
  showPreview?: boolean;
}

const WEEKDAYS = [
  { value: '1', label: '周一' },
  { value: '2', label: '周二' },
  { value: '3', label: '周三' },
  { value: '4', label: '周四' },
  { value: '5', label: '周五' },
  { value: '6', label: '周六' },
  { value: '0', label: '周日' },
];

const PRESETS = [
  { label: '每小时', cron: '0 * * * *', mode: 'hourly' as CronMode },
  { label: '每天 9:00', cron: '0 9 * * *', mode: 'daily' as CronMode },
  { label: '工作日 9:00', cron: '0 9 * * 1-5', mode: 'weekly' as CronMode },
  { label: '每周一 9:00', cron: '0 9 * * 1', mode: 'weekly' as CronMode },
  { label: '每月 1 日 9:00', cron: '0 9 1 * *', mode: 'monthly' as CronMode },
];

// 解析 Cron 表达式获取小时和分钟
function parseCronTime(cron: string): { hour: string; minute: string } {
  const parts = cron.split(' ');
  return {
    minute: parts[0] || '0',
    hour: parts[1] || '9',
  };
}

// 解析 Cron 表达式获取星期
function parseCronWeekdays(cron: string): string[] {
  const parts = cron.split(' ');
  const weekday = parts[4] || '*';
  if (weekday === '*') return [];
  if (weekday.includes('-')) {
    const [start, end] = weekday.split('-').map(Number);
    const days: string[] = [];
    for (let i = start; i <= end; i++) {
      days.push(String(i));
    }
    return days;
  }
  return weekday.split(',');
}

// 解析 Cron 描述
function describeCron(expression: string): string | null {
  try {
    return cronstrue.toString(expression, {
      locale: 'zh_CN',
      use24HourTimeFormat: true,
    });
  } catch {
    return null;
  }
}

// 计算下次执行时间
function getNextExecutions(cron: string, count = 3): Date[] {
  // 简单实现：仅支持基本格式
  const dates: Date[] = [];
  const now = new Date();
  const { hour, minute } = parseCronTime(cron);
  const parts = cron.split(' ');
  const dayOfMonth = parts[2];
  const weekday = parts[4];

  let date = new Date(now);
  date.setSeconds(0);
  date.setMilliseconds(0);

  if (hour !== '*') {
    date.setHours(parseInt(hour, 10));
  }
  if (minute !== '*') {
    date.setMinutes(parseInt(minute, 10));
  }

  // 如果时间已过，移到下一天
  if (date <= now) {
    date.setDate(date.getDate() + 1);
  }

  for (let i = 0; i < count && dates.length < count; i++) {
    // 检查是否符合星期条件
    if (weekday !== '*') {
      const allowedDays = parseCronWeekdays(cron);
      while (!allowedDays.includes(String(date.getDay()))) {
        date.setDate(date.getDate() + 1);
      }
    }

    // 检查是否符合日期条件
    if (dayOfMonth !== '*') {
      const targetDay = parseInt(dayOfMonth, 10);
      while (date.getDate() !== targetDay) {
        date.setDate(date.getDate() + 1);
      }
    }

    dates.push(new Date(date));
    date.setDate(date.getDate() + 1);
  }

  return dates;
}

export function CronPicker({
  value,
  onChange,
  className,
  showPreview = true,
}: CronPickerProps) {
  const [mode, setMode] = React.useState<CronMode>('daily');
  const [hour, setHour] = React.useState('9');
  const [minute, setMinute] = React.useState('0');
  const [selectedDays, setSelectedDays] = React.useState<string[]>(['1', '2', '3', '4', '5']);
  const [dayOfMonth, setDayOfMonth] = React.useState('1');
  const [showAdvanced, setShowAdvanced] = React.useState(false);

  // 根据当前设置生成 Cron 表达式
  const generateCron = React.useCallback((): string => {
    const m = minute.padStart(2, '0').replace(/^0+/, '') || '0';
    const h = hour.padStart(2, '0').replace(/^0+/, '') || '0';

    switch (mode) {
      case 'hourly':
        return `${m} * * * *`;
      case 'daily':
        return `${m} ${h} * * *`;
      case 'weekly':
        const days = selectedDays.length > 0 ? selectedDays.sort().join(',') : '*';
        return `${m} ${h} * * ${days}`;
      case 'monthly':
        return `${m} ${h} ${dayOfMonth} * *`;
      case 'custom':
        return value;
      default:
        return '0 9 * * *';
    }
  }, [mode, hour, minute, selectedDays, dayOfMonth, value]);

  // 当设置变化时更新 Cron
  React.useEffect(() => {
    if (mode !== 'custom') {
      const newCron = generateCron();
      if (newCron !== value) {
        onChange(newCron);
      }
    }
  }, [mode, hour, minute, selectedDays, dayOfMonth, generateCron, onChange, value]);

  // 初始化：从 value 解析设置
  React.useEffect(() => {
    if (value) {
      const { hour: h, minute: m } = parseCronTime(value);
      setHour(h === '*' ? '9' : h);
      setMinute(m === '*' ? '0' : m);

      const days = parseCronWeekdays(value);
      if (days.length > 0) {
        setSelectedDays(days);
      }

      const parts = value.split(' ');
      if (parts[2] !== '*') {
        setDayOfMonth(parts[2]);
      }
    }
  }, []);

  const description = describeCron(value);
  const nextExecutions = getNextExecutions(value);

  const toggleDay = (day: string) => {
    setSelectedDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  return (
    <div className={cn('space-y-4', className)}>
      {/* 模式选择 */}
      <div className="flex flex-wrap gap-2">
        {(['hourly', 'daily', 'weekly', 'monthly', 'custom'] as CronMode[]).map((m) => (
          <Button
            key={m}
            type="button"
            variant={mode === m ? 'default' : 'outline'}
            size="sm"
            onClick={() => setMode(m)}
          >
            {m === 'hourly' && '每小时'}
            {m === 'daily' && '每天'}
            {m === 'weekly' && '每周'}
            {m === 'monthly' && '每月'}
            {m === 'custom' && '自定义'}
          </Button>
        ))}
      </div>

      {/* 时间设置 */}
      {mode !== 'hourly' && mode !== 'custom' && (
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-muted-foreground" />
            <Label className="text-sm">执行时间:</Label>
          </div>
          <div className="flex items-center gap-1">
            <Select value={hour} onValueChange={setHour}>
              <SelectTrigger className="w-20">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Array.from({ length: 24 }, (_, i) => (
                  <SelectItem key={i} value={String(i)}>
                    {String(i).padStart(2, '0')}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <span className="text-lg">:</span>
            <Select value={minute} onValueChange={setMinute}>
              <SelectTrigger className="w-20">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {[0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55].map((m) => (
                  <SelectItem key={m} value={String(m)}>
                    {String(m).padStart(2, '0')}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
      )}

      {/* 星期选择 */}
      {mode === 'weekly' && (
        <div className="space-y-2">
          <Label className="text-sm">执行日期:</Label>
          <div className="flex flex-wrap gap-2">
            {WEEKDAYS.map((day) => (
              <Button
                key={day.value}
                type="button"
                variant={selectedDays.includes(day.value) ? 'default' : 'outline'}
                size="sm"
                onClick={() => toggleDay(day.value)}
              >
                {day.label}
              </Button>
            ))}
          </div>
        </div>
      )}

      {/* 日期选择 */}
      {mode === 'monthly' && (
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <Calendar className="h-4 w-4 text-muted-foreground" />
            <Label className="text-sm">每月:</Label>
          </div>
          <Select value={dayOfMonth} onValueChange={setDayOfMonth}>
            <SelectTrigger className="w-24">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {Array.from({ length: 31 }, (_, i) => (
                <SelectItem key={i + 1} value={String(i + 1)}>
                  {i + 1} 日
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}

      {/* 自定义模式 */}
      {mode === 'custom' && (
        <div className="space-y-2">
          <Label className="text-sm">Cron 表达式:</Label>
          <Input
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder="0 9 * * *"
            className="font-mono"
          />
          <p className="text-xs text-muted-foreground">
            格式: 分 时 日 月 周 (例如: 0 9 * * 1-5 表示工作日 9:00)
          </p>
        </div>
      )}

      {/* 预设快捷选项 */}
      <div>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="text-xs text-muted-foreground"
        >
          {showAdvanced ? <ChevronUp className="h-3 w-3 mr-1" /> : <ChevronDown className="h-3 w-3 mr-1" />}
          常用预设
        </Button>
        {showAdvanced && (
          <div className="flex flex-wrap gap-2 mt-2">
            {PRESETS.map((preset) => (
              <Badge
                key={preset.cron}
                variant={value === preset.cron ? 'default' : 'outline'}
                className="cursor-pointer"
                onClick={() => {
                  onChange(preset.cron);
                  setMode(preset.mode);
                }}
              >
                {preset.label}
              </Badge>
            ))}
          </div>
        )}
      </div>

      {/* 预览 */}
      {showPreview && (
        <div className="border rounded-lg p-3 bg-muted/30 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground">生成的 Cron:</span>
            <code className="text-sm font-mono bg-muted px-2 py-0.5 rounded">{value}</code>
          </div>
          {description && (
            <p className={cn('text-sm', description ? 'text-green-600' : 'text-red-600')}>
              {description || '无法解析该表达式'}
            </p>
          )}
          {nextExecutions.length > 0 && (
            <div className="space-y-1">
              <span className="text-xs text-muted-foreground">下次执行:</span>
              {nextExecutions.map((date, index) => (
                <p key={index} className="text-sm text-muted-foreground">
                  📅 {date.toLocaleString('zh-CN')}
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export { describeCron };
