/**
 * Shared Plan DSL schema + helpers for the plan editor.
 */
import { z, ZodError } from 'zod';

const RetryPolicySchema = z.object({
  max_attempts: z.number().int().nonnegative().optional(),
  backoff: z.string().optional(),
});

const StepObjectSchema = z.object({
  agent: z.string().min(1).nullish(), // Modified: nullish to handle null values from DB
  type: z.enum(['approval']).nullish(), // New: step type, nullish to handle null values
  id: z.string().min(1).nullish(),
  params: z.record(z.any()).nullish(), // nullish to handle null values from DB
  inputs: z.record(z.any()).nullish(), // nullish to handle null values from DB
  outputs: z.record(z.string()).nullish(), // nullish to handle null values from DB
  timeout_sec: z.number().int().nonnegative().nullish(),
  retries: RetryPolicySchema.nullish(),
  on_error: z.enum(['fail', 'skip', 'continue']).nullish(),
  
  // Approval specific fields
  title: z.string().nullish(),
  description: z.string().nullish(),
  reviewers: z.array(z.string()).nullish(),
  timeout_hours: z.number().int().nonnegative().nullish(),
  timeout_action: z.enum(['auto_approve', 'reject', 'escalate']).nullish(),
  
  llm_policy: z.string().nullish(),
});

const ParallelBlockSchema = z.object({
  parallel: z.array(StepObjectSchema).min(1),
  id: z.string().min(1).optional(),
  on_error: z.enum(['fail_fast', 'continue', 'collect']).optional(),
});

const StepSchema = z.union([z.string().min(1), StepObjectSchema, ParallelBlockSchema]);

const FinalizeSchema = z.object({
  output: z.record(z.any()).nullish(),
  post: z.array(z.record(z.any())).nullish(),
});

const BudgetPolicySchema = z.object({
  max_cost_usd: z.number().nonnegative().optional(),
  max_latency_ms: z.number().int().nonnegative().optional(),
});

const TelemetryPolicySchema = z.object({
  capture_fields: z.array(z.string()).optional(),
});

const PoliciesSchema = z.object({
  budget: BudgetPolicySchema.optional(),
  telemetry: TelemetryPolicySchema.optional(),
});

const LLMPPoliciesSchema = z.object({
  default: z.string().min(1),
  overrides: z.record(z.string()).optional(),
});

export const PlanDefinitionSchema = z.object({
  name: z.string().min(1),
  version: z.string().min(1),
  description: z.string().nullish(),
  tags: z.array(z.string()).nullish(),
  steps: z.array(StepSchema).min(1),
  finalize: FinalizeSchema.nullish(),
  policies: PoliciesSchema.nullish(),
  llm_policies: LLMPPoliciesSchema.nullish(),
});

export type PlanDefinition = z.infer<typeof PlanDefinitionSchema>;
export type PlanDefinitionStep = z.infer<typeof StepSchema>;
export type PlanDefinitionStepObject = z.infer<typeof StepObjectSchema>;
export type PlanDefinitionParallelBlock = z.infer<typeof ParallelBlockSchema>;

export function parsePlanDefinition(definitionText: string): PlanDefinition {
  let payload: unknown;
  try {
    payload = JSON.parse(definitionText);
  } catch (error) {
    throw new Error(
      `Plan DSL 不是合法 JSON：${error instanceof Error ? error.message : String(error)}`,
    );
  }

  try {
    return PlanDefinitionSchema.parse(payload);
  } catch (error) {
    if (error instanceof ZodError) {
      const message = error.errors
        .map((issue) => `${issue.path.join('/') || 'root'}: ${issue.message}`)
        .join('; ');
      throw new Error(`Plan DSL 校验失败：${message}`);
    }
    throw error;
  }
}

export function stringifyPlanDefinition(definition: PlanDefinition): string {
  return JSON.stringify(definition, null, 2);
}

export function clonePlanDefinition(definition: PlanDefinition): PlanDefinition {
  return JSON.parse(JSON.stringify(definition)) as PlanDefinition;
}

export function createDefaultPlanDefinition(): PlanDefinition {
  return {
    name: 'imperial_content_plan',
    version: '1.0.0',
    description: '示例：将输入主题扩写为一篇内阁通告',
    steps: [
      {
        id: 'outline',
        agent: 'scribe_outline_planner:1.0.0',
        params: {
          topic: '{{input.topic}}',
          audience: 'imperial_cabinet',
        },
      },
      {
        id: 'compose',
        agent: 'scribe_article_writer:1.0.0',
        params: {
          outline: '$.data.outline.output.sections',
          tone: 'authoritative',
        },
        timeout_sec: 90,
      },
    ],
    finalize: {
      output: {
        document: '$.data.compose.output.markdown',
        outline: '$.data.outline.output.sections',
      },
    },
  };
}
