# Plan DSL 校验用法（Ajv / Pydantic）

本指南演示如何基于 `docs/spec/plan-dsl.schema.json` 对 Plan DSL 进行结构校验；仅为文档补充，不改变既有 DSL 设计与字段。

## 示例（YAML）
```yaml
name: plan_hello
version: "1.0.0"
steps:
  - "scribe_blog_writer:1.1.0"
finalize:
  output:
    content: $.data.scribe.output
```

> 说明：steps 既可用字符串（`<agent>[:x.y.z]`），也可用对象：
> ```yaml
> steps:
>   - agent: scribe_blog_writer
>     id: write
>     timeout_sec: 120
>     on_error: fail
> ```

---

## Node（Ajv）校验示例
依赖：`ajv`、`js-yaml`
```bash
npm i ajv js-yaml
```

代码：
```js
// validate-plan.js
import fs from 'node:fs'
import yaml from 'js-yaml'
import Ajv from 'ajv'

const schema = JSON.parse(fs.readFileSync('docs/spec/plan-dsl.schema.json','utf8'))
const ajv = new Ajv({allErrors:true, strict:false})
const validate = ajv.compile(schema)

const y = fs.readFileSync(process.argv[2], 'utf8')
const data = yaml.load(y)

if (validate(data)) {
  console.log('OK')
} else {
  console.error('INVALID:', validate.errors)
  process.exit(1)
}
```
运行：
```bash
node validate-plan.js path/to/plan.yaml
```

---

## Python（Pydantic）校验示例
Pydantic 更适合“定义模型 → 校验字典”。若需与 JSON Schema 严格对齐，建议使用 `jsonschema`；此处给出 Pydantic 示例模型以快速校验核心字段。

```python
# validate_plan.py
from typing import List, Optional, Union, Literal
from pydantic import BaseModel, Field
import yaml, sys

class RetryPolicy(BaseModel):
    max_attempts: Optional[int] = Field(0, ge=0)
    backoff: Optional[str] = None

class StepObject(BaseModel):
    agent: str  # 形如 scribe_blog_writer 或 scribe_blog_writer:1.1.0
    id: Optional[str] = None
    params: Optional[dict] = None
    timeout_sec: Optional[int] = Field(None, ge=0)
    retries: Optional[RetryPolicy] = None
    on_error: Optional[Literal['fail','skip','continue']] = None

Step = Union[str, StepObject]

class Finalize(BaseModel):
    output: Optional[dict] = None
    post: Optional[List[dict]] = None

class Plan(BaseModel):
    name: str
    version: str
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    steps: List[Step]
    finalize: Optional[Finalize] = None
    policies: Optional[dict] = None
    llm_policies: Optional[dict] = None

if __name__ == '__main__':
    y = yaml.safe_load(open(sys.argv[1], 'r'))
    plan = Plan.model_validate(y)
    print('OK:', plan.name, plan.version)
```
运行：
```bash
pip install pydantic pyyaml
python validate_plan.py path/to/plan.yaml
```

> 备注：Pydantic 模型是“结合当前需求的示例模型”，与 JSON Schema 的差异以 Schema 为准；两者并存可提升本地与前端的开发体验。

---

## CLI 快速校验（Ajv）
```bash
npx ajv validate \
  -s docs/spec/plan-dsl.schema.json \
  -d path/to/plan.json
```
> 若是 YAML，可先用 `yq`/`js-yaml` 转 JSON 后校验。
