// Holdout cases carry the last repair round, but belong to a separate batch.
export function testStage(row: { phase?: string; round?: number }) {
  if (row.phase === '独立复检') return '独立复检'
  return row.round ? '第 ' + row.round + ' 轮修复后' : '首轮测试'
}
