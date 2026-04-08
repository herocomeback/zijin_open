/**
 * Gateway 表单校验规则
 * 与后端 Pydantic 模型规则一致
 */

import { z } from "zod";

/**
 * 模型创建/编辑表单
 */
export const modelFormSchema = z.object({
  provider: z.string().min(1, "提供商不能为空").max(50),
  model_id: z.string().min(1, "模型 ID 不能为空").max(100),
  display_name: z.string().max(200).optional(),
  description: z.string().max(500).optional(),
  capabilities: z.array(z.string()).optional(),
  input_cost_per_1k: z
    .number()
    .nonnegative("输入成本不能为负")
    .multipleOf(0.000001, "最多 6 位小数"),
  output_cost_per_1k: z
    .number()
    .nonnegative("输出成本不能为负")
    .multipleOf(0.000001, "最多 6 位小数"),
  is_active: z.boolean().optional().default(true),
});

export type ModelFormData = z.infer<typeof modelFormSchema>;

/**
 * 凭证创建表单
 */
export const credentialCreateFormSchema = z.object({
  provider: z.string().min(1, "提供商不能为空").max(50),
  name: z.string().min(1, "凭证名称不能为空").max(100),
  api_key: z.string().min(10, "API KEY 长度至少 10 个字符").max(500),
  organization_id: z.string().max(100).optional(),
});

export type CredentialCreateFormData = z.infer<typeof credentialCreateFormSchema>;

/**
 * 凭证编辑表单
 */
export const credentialEditFormSchema = z.object({
  name: z.string().min(1, "凭证名称不能为空").max(100).optional(),
  api_key: z.string().min(10, "API KEY 长度至少 10 个字符").max(500).optional(),
  organization_id: z.string().max(100).optional(),
  is_active: z.boolean().optional(),
});

export type CredentialEditFormData = z.infer<typeof credentialEditFormSchema>;

/**
 * 配额创建表单
 */
export const quotaFormSchema = z.object({
  credential_id: z.string().uuid("凭证 ID 格式错误"),
  model_id: z.string().min(1, "模型 ID 不能为空").max(100),
  provider: z.string().min(1, "提供商不能为空").max(50),
  monthly_budget_usd: z
    .number()
    .positive("预算必须大于 0")
    .multipleOf(0.01, "最多 2 位小数"),
  month: z
    .string()
    .regex(/^\d{4}-\d{2}$/, "月份格式错误，应为 YYYY-MM")
    .refine((date) => {
      const [year, month] = date.split("-").map(Number);
      return month >= 1 && month <= 12;
    }, "月份必须在 01-12 之间"),
});

export type QuotaFormData = z.infer<typeof quotaFormSchema>;

/**
 * 配额编辑表单
 */
export const quotaEditFormSchema = z.object({
  monthly_budget_usd: z
    .number()
    .positive("预算必须大于 0")
    .multipleOf(0.01, "最多 2 位小数")
    .optional(),
  is_active: z.boolean().optional(),
});

export type QuotaEditFormData = z.infer<typeof quotaEditFormSchema>;

/**
 * Chat Completions 请求表单
 */
export const chatCompletionsFormSchema = z.object({
  model: z.string().min(1, "模型不能为空"),
  messages: z.array(
    z.object({
      role: z.enum(["system", "user", "assistant"]),
      content: z.string().min(1, "消息内容不能为空"),
    })
  ).min(1, "至少需要一条消息"),
  temperature: z
    .number()
    .min(0, "温度最小 0")
    .max(2, "温度最大 2")
    .default(1.0),
  top_p: z
    .number()
    .min(0, "top_p 最小 0")
    .max(1, "top_p 最大 1")
    .default(1.0),
  max_tokens: z
    .number()
    .positive("最大 token 必须大于 0")
    .optional(),
});

export type ChatCompletionsFormData = z.infer<typeof chatCompletionsFormSchema>;

/**
 * Embeddings 请求表单
 */
export const embeddingsFormSchema = z.object({
  model: z.string().min(1, "模型不能为空"),
  input: z.union([
    z.string().min(1, "输入文本不能为空"),
    z.array(z.string().min(1)).min(1, "至少需要一条文本"),
  ]),
  dimensions: z
    .number()
    .positive("维度必须大于 0")
    .optional(),
});

export type EmbeddingsFormData = z.infer<typeof embeddingsFormSchema>;

/**
 * Images Generations 请求表单
 */
export const imagesFormSchema = z.object({
  model: z.enum(["dall-e-3", "dall-e-2"]).default("dall-e-3"),
  prompt: z.string().min(1, "提示词不能为空").max(4000),
  n: z
    .number()
    .min(1, "数量最少 1")
    .max(10, "数量最多 10")
    .default(1),
  size: z.enum(["1024x1024", "1792x1024", "1024x1792"]).default("1024x1024"),
  quality: z.enum(["standard", "hd"]).default("standard"),
});

export type ImagesFormData = z.infer<typeof imagesFormSchema>;

/**
 * 通用校验函数
 */
export function validateForm<T>(schema: z.ZodSchema<T>, data: unknown): { data?: T; errors?: Record<string, string> } {
  const result = schema.safeParse(data);

  if (result.success) {
    return { data: result.data };
  }

  const errors: Record<string, string> = {};
  result.error.issues.forEach((issue) => {
    const path = issue.path.join(".");
    errors[path] = issue.message;
  });

  return { errors };
}

/**
 * 表单字段级别的校验（用于实时反馈）
 */
export function validateField(schema: z.ZodSchema, fieldName: string, value: unknown): string | undefined {
  try {
    // 如果是对象类型的 schema，只验证指定字段
    if (schema instanceof z.ZodObject) {
      const fieldSchema = (schema as any).shape[fieldName];
      if (fieldSchema) {
        fieldSchema.parse(value);
      }
    }
    return undefined;
  } catch (error) {
    if (error instanceof z.ZodError) {
      return error.issues[0]?.message;
    }
    return "校验失败";
  }
}
