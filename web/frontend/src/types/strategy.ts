// ABOUTME: 策略配置模块的 TypeScript 类型定义，包括配置项、参数 schema 和更新请求类型。

/** 策略配置项（对应后端 GET /api/strategies）。 */
export interface StrategyConfigItem {
  /** 策略唯一标识名称 */
  name: string
  /** 策略描述 */
  description: string
  /** 是否启用 */
  enabled: boolean
  /** 策略参数键值对 */
  params: Record<string, any>
}

/** Feature #77: 单个策略参数的 schema 定义。 */
export interface StrategyParamSchema {
  name: string
  type: 'float' | 'int' | 'bool'
  default: any
  description: string
  min?: number
  max?: number
  step?: number
}

/** Feature #77: GET /api/strategies/{name}/schema 响应。 */
export interface StrategySchemaResponse {
  name: string
  description: string
  params: StrategyParamSchema[]
}

/** Feature #78: PUT /api/strategies/{name} 请求体。 */
export interface StrategyUpdateRequest {
  enabled?: boolean
  params?: Record<string, any>
}
