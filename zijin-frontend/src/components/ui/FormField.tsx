'use client'

import * as React from 'react'
import { cn } from '@/lib/utils'
import { AlertCircle, HelpCircle } from 'lucide-react'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from './tooltip'

// ==================== FormLabel ====================

export interface FormLabelProps extends React.LabelHTMLAttributes<HTMLLabelElement> {
  required?: boolean
  helpText?: string
}

const FormLabel = React.forwardRef<HTMLLabelElement, FormLabelProps>(
  ({ className, required, helpText, children, ...props }, ref) => (
    <div className="flex items-center gap-1">
      <label
        ref={ref}
        className={cn(
          'text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70',
          className
        )}
        {...props}
      >
        {children}
        {required && <span className="text-destructive ml-1">*</span>}
      </label>
      {helpText && (
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <HelpCircle className="h-3.5 w-3.5 text-muted-foreground cursor-help" />
            </TooltipTrigger>
            <TooltipContent>
              <p className="max-w-xs text-sm">{helpText}</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      )}
    </div>
  )
)
FormLabel.displayName = 'FormLabel'

// ==================== FormInput ====================

export interface FormInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  error?: string
}

const FormInput = React.forwardRef<HTMLInputElement, FormInputProps>(
  ({ className, type = 'text', error, ...props }, ref) => {
    return (
      <div className="space-y-1">
        <input
          type={type}
          className={cn(
            'flex h-9 w-full rounded-md border bg-background px-3 py-2 text-sm shadow-sm transition-colors',
            'file:border-0 file:bg-transparent file:text-sm file:font-medium',
            'placeholder:text-muted-foreground',
            'focus-visible:outline-none focus-visible:ring-1',
            'disabled:cursor-not-allowed disabled:opacity-50',
            error
              ? 'border-destructive focus-visible:ring-destructive'
              : 'border-input focus-visible:ring-ring',
            className
          )}
          ref={ref}
          aria-invalid={error ? 'true' : 'false'}
          {...props}
        />
        {error && (
          <p className="text-sm text-destructive flex items-center gap-1">
            <AlertCircle className="h-3 w-3 flex-shrink-0" />
            <span>{error}</span>
          </p>
        )}
      </div>
    )
  }
)
FormInput.displayName = 'FormInput'

// ==================== FormTextarea ====================

export interface FormTextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  error?: string
}

const FormTextarea = React.forwardRef<HTMLTextAreaElement, FormTextareaProps>(
  ({ className, error, ...props }, ref) => {
    return (
      <div className="space-y-1">
        <textarea
          className={cn(
            'flex min-h-[80px] w-full rounded-md border bg-background px-3 py-2 text-sm shadow-sm transition-colors',
            'placeholder:text-muted-foreground',
            'focus-visible:outline-none focus-visible:ring-1',
            'disabled:cursor-not-allowed disabled:opacity-50',
            error
              ? 'border-destructive focus-visible:ring-destructive'
              : 'border-input focus-visible:ring-ring',
            className
          )}
          ref={ref}
          aria-invalid={error ? 'true' : 'false'}
          {...props}
        />
        {error && (
          <p className="text-sm text-destructive flex items-center gap-1">
            <AlertCircle className="h-3 w-3 flex-shrink-0" />
            <span>{error}</span>
          </p>
        )}
      </div>
    )
  }
)
FormTextarea.displayName = 'FormTextarea'

// ==================== FormField ====================

export interface FormFieldProps {
  label: string
  required?: boolean
  helpText?: string
  error?: string
  description?: string
  children: React.ReactNode
  className?: string
  htmlFor?: string
}

function FormField({
  label,
  required,
  helpText,
  error,
  description,
  children,
  className,
  htmlFor,
}: FormFieldProps) {
  return (
    <div className={cn('space-y-2', className)}>
      <FormLabel required={required} helpText={helpText} htmlFor={htmlFor}>
        {label}
      </FormLabel>
      {description && <p className="text-xs text-muted-foreground">{description}</p>}
      {children}
      {error && (
        <p className="text-sm text-destructive flex items-center gap-1">
          <AlertCircle className="h-3 w-3 flex-shrink-0" />
          <span>{error}</span>
        </p>
      )}
    </div>
  )
}

// ==================== useFormValidation Hook ====================

import { z } from 'zod'

export interface ValidationRule {
  validate: (value: unknown) => boolean | Promise<boolean>
  message: string
}

export interface FieldConfig {
  required?: boolean
  rules?: ValidationRule[]
  schema?: z.ZodTypeAny
}

export function useFormValidation<T extends Record<string, unknown>>(
  initialValues: T,
  fieldConfigs?: Partial<Record<keyof T, FieldConfig>>
) {
  const [values, setValues] = React.useState<T>(initialValues)
  const [errors, setErrors] = React.useState<Partial<Record<keyof T, string>>>({})
  const [touched, setTouched] = React.useState<Partial<Record<keyof T, boolean>>>({})

  const setValue = React.useCallback((name: keyof T, value: unknown) => {
    setValues(prev => ({ ...prev, [name]: value }))
  }, [])

  const setFieldTouched = React.useCallback((name: keyof T) => {
    setTouched(prev => ({ ...prev, [name]: true }))
  }, [])

  const validateField = React.useCallback(
    async (name: keyof T, value: unknown): Promise<string | undefined> => {
      const config = fieldConfigs?.[name]
      if (!config) return undefined

      // 必填验证
      if (config.required) {
        if (value === undefined || value === null || value === '') {
          return '此字段为必填项'
        }
      }

      // Zod schema 验证
      if (config.schema) {
        const result = config.schema.safeParse(value)
        if (!result.success) {
          return result.error.errors[0]?.message || '验证失败'
        }
      }

      // 自定义规则验证
      if (config.rules) {
        for (const rule of config.rules) {
          const isValid = await rule.validate(value)
          if (!isValid) {
            return rule.message
          }
        }
      }

      return undefined
    },
    [fieldConfigs]
  )

  const validateFieldAndSetError = React.useCallback(
    async (name: keyof T) => {
      const error = await validateField(name, values[name])
      setErrors(prev => {
        if (error) {
          return { ...prev, [name]: error }
        }
        const newErrors = { ...prev }
        delete newErrors[name]
        return newErrors
      })
      return !error
    },
    [values, validateField]
  )

  const validateAll = React.useCallback(async (): Promise<boolean> => {
    if (!fieldConfigs) return true

    const newErrors: Partial<Record<keyof T, string>> = {}
    let isValid = true

    for (const name of Object.keys(fieldConfigs) as Array<keyof T>) {
      const error = await validateField(name, values[name])
      if (error) {
        newErrors[name] = error
        isValid = false
      }
    }

    setErrors(newErrors)
    // 标记所有字段为已触摸
    setTouched(
      Object.keys(fieldConfigs).reduce(
        (acc, key) => ({ ...acc, [key]: true }),
        {} as Partial<Record<keyof T, boolean>>
      )
    )

    return isValid
  }, [fieldConfigs, values, validateField])

  const reset = React.useCallback(() => {
    setValues(initialValues)
    setErrors({})
    setTouched({})
  }, [initialValues])

  const getFieldProps = React.useCallback(
    (name: keyof T) => ({
      value: values[name],
      onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
        setValue(name, e.target.value)
      },
      onBlur: () => {
        setFieldTouched(name)
        validateFieldAndSetError(name)
      },
      error: touched[name] ? errors[name] : undefined,
    }),
    [values, errors, touched, setValue, setFieldTouched, validateFieldAndSetError]
  )

  return {
    values,
    errors,
    touched,
    setValue,
    setFieldTouched,
    validateField: validateFieldAndSetError,
    validateAll,
    reset,
    getFieldProps,
    isValid: Object.keys(errors).length === 0,
  }
}

// ==================== 常用验证规则 ====================

export const ValidationRules = {
  // 小写字母和下划线
  snakeCase: {
    validate: (value: unknown) => /^[a-z][a-z0-9_]*$/.test(String(value)),
    message: '只能包含小写字母、数字和下划线，且必须以字母开头',
  },

  // 语义化版本
  semver: {
    validate: (value: unknown) => /^\d+\.\d+\.\d+$/.test(String(value)),
    message: '版本号格式：x.y.z（如 1.0.0）',
  },

  // URL 格式
  url: {
    validate: (value: unknown) => {
      try {
        new URL(String(value))
        return true
      } catch {
        return false
      }
    },
    message: '请输入有效的 URL',
  },

  // 有效 JSON
  json: {
    validate: (value: unknown) => {
      try {
        JSON.parse(String(value))
        return true
      } catch {
        return false
      }
    },
    message: 'JSON 格式不正确',
  },

  // 最小长度
  minLength: (min: number) => ({
    validate: (value: unknown) => String(value).length >= min,
    message: `至少需要 ${min} 个字符`,
  }),

  // 最大长度
  maxLength: (max: number) => ({
    validate: (value: unknown) => String(value).length <= max,
    message: `最多 ${max} 个字符`,
  }),

  // 数值范围
  range: (min: number, max: number) => ({
    validate: (value: unknown) => {
      const num = Number(value)
      return !isNaN(num) && num >= min && num <= max
    },
    message: `数值范围：${min} - ${max}`,
  }),

  // 正整数
  positiveInteger: {
    validate: (value: unknown) => {
      const num = Number(value)
      return Number.isInteger(num) && num > 0
    },
    message: '请输入正整数',
  },

  // Cron 表达式
  cron: {
    validate: (value: unknown) => {
      const parts = String(value).trim().split(/\s+/)
      return parts.length === 5 || parts.length === 6
    },
    message: 'Cron 表达式格式不正确',
  },
}

export { FormLabel, FormInput, FormTextarea, FormField }
