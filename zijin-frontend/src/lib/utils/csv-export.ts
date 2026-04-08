/**
 * CSV 导出工具函数
 * 支持将数据转换为 CSV 格式并触发下载
 */

/**
 * 转义 CSV 字段值（处理逗号、引号、换行）
 */
function escapeCSVField(field: any): string {
  if (field === null || field === undefined) {
    return '';
  }

  const stringValue = String(field);

  // 如果字段包含逗号、引号或换行，需要用双引号包装，并将字段内的双引号转义
  if (stringValue.includes(',') || stringValue.includes('"') || stringValue.includes('\n')) {
    return `"${stringValue.replace(/"/g, '""')}"`;
  }

  return stringValue;
}

/**
 * 将对象数组转换为 CSV 格式字符串
 * @param data 数据对象数组
 * @param headers 列标题数组（如果不提供，从第一个对象的 key 推断）
 * @param keys 要导出的字段名数组（如果不提供，使用所有 key）
 * @returns CSV 格式的字符串
 */
export function convertToCSV<T extends Record<string, any>>(
  data: T[],
  options?: {
    headers?: string[];
    keys?: (keyof T)[];
  }
): string {
  if (data.length === 0) {
    return '';
  }

  const keys = options?.keys || (Object.keys(data[0]) as (keyof T)[]);
  const headers = options?.headers || keys.map(String);

  // 创建 CSV 头
  const csvHeaders = headers.map(h => escapeCSVField(h)).join(',');

  // 创建 CSV 数据行
  const csvRows = data.map(row =>
    keys.map(key => escapeCSVField(row[key])).join(',')
  );

  return [csvHeaders, ...csvRows].join('\n');
}

/**
 * 触发浏览器下载 CSV 文件
 * @param csvContent CSV 格式的字符串内容
 * @param fileName 下载文件名（不包含 .csv 扩展名）
 */
export function downloadCSV(csvContent: string, fileName: string): void {
  if (!csvContent) {
    // 空内容不触发下载
    return;
  }

  // 创建 Blob 对象（指定 UTF-8 编码）
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });

  // 创建临时下载链接
  const link = document.createElement('a');
  const url = URL.createObjectURL(blob);

  link.href = url;
  link.download = `${fileName}.csv`;

  // 触发下载
  document.body.appendChild(link);
  link.click();

  // 清理资源
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

/**
 * 一次性完成：转换数据为 CSV 并触发下载
 * @param data 数据对象数组
 * @param fileName 下载文件名（不包含 .csv 扩展名）
 * @param options 转换选项（headers 和 keys）
 */
export function exportToCSV<T extends Record<string, any>>(
  data: T[],
  fileName: string,
  options?: {
    headers?: string[];
    keys?: (keyof T)[];
  }
): void {
  const csvContent = convertToCSV(data, options);
  downloadCSV(csvContent, fileName);
}
