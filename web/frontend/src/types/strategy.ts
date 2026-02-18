// ABOUTME: 策略配置模块的 TypeScript 类型定义。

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
