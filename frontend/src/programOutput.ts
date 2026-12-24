// Only a complete, unambiguous output instruction can give an integer a special meaning.
const rule =
  /^(?:输出\s*[:：]\s*)?(?:如果|若|当)?(?:无解|(?:不存在|没有)(?:满足条件的|合法|可行)?(?:方案|解))(?:时)?\s*[,，]?\s*(?:则)?(?:请)?输出\s*(?:整数)?\s*[:：]?\s*([+-]?\d+)\.?$/

export function noSolutionOutput(statement: string) {
  const values = new Set<string>()
  for (const clause of statement.split(/[。；;\n]/)) {
    const match = rule.exec(clause.trim())
    if (match) values.add(match[1])
  }
  return values.size === 1 ? values.values().next().value : undefined
}

const statuses: Record<string, string> = {
  timeout: '超时',
  runtime_error: '运行错误',
  output_limit: '输出过长',
  invalid_output: '格式错误',
}
export function executionLabel(status: string) {
  return statuses[status] || status
}
