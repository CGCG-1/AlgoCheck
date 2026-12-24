type Row = Record<string, any>
export type Destination = 'problem' | 'candidate' | 'reference' | 'tests' | 'relations' | 'diff'
interface Result {
  text: string
  to?: Destination
  link?: string
}

const targets: Record<string, string> = { candidate: '待检程序', reference: '参考程序' }

// Only used at the end of the timeline. During playback the node shows its last visible event.
export function agentResult(id: string, job: Row): Result | undefined {
  const metrics = job.metrics
  switch (id) {
    case 'author':
      if (job.problem)
        return {
          text: '《' + job.problem.title + '》 · ' + job.problem.examples.length + ' 组样例',
          to: 'problem',
          link: '查看题面',
        }
      break
    case 'solver':
    case 'reference': {
      const key = id === 'solver' ? 'candidate' : 'reference'
      if (!job[key]) return
      const count = job.repairs.filter((r: Row) => r.target === key).length
      const origin =
        job.provider === 'demo'
          ? '来自内置示例'
          : key === 'candidate' && job.request?.candidate?.trim()
            ? '由用户提交'
            : '由模型生成'
      return {
        text: targets[key] + origin + (count ? '，修改了 ' + count + ' 次。' : '，沿用初版。'),
        to: key,
        link: '查看代码',
      }
    }
    case 'tester':
      if (metrics?.initial_total) {
        const stages = ['首轮 ' + metrics.initial_passed + '/' + metrics.initial_total]
        if (metrics.repair_rounds) stages.push('回归 ' + metrics.final_passed + '/' + metrics.final_total)
        if (metrics.holdout_total)
          stages.push('独立复检 ' + metrics.holdout_passed + '/' + metrics.holdout_total)
        return { text: stages.join('　→　'), to: 'tests', link: '查看用例' }
      }
      break
    case 'relation':
      if (metrics?.relation_total) {
        const count = metrics.relation_total
        let text = '首轮通过 ' + (count - metrics.relation_initial_failed) + '/' + count
        if (metrics.repair_rounds)
          text += '，最后一轮通过 ' + (count - metrics.relation_final_failed) + '/' + count
        return { text, to: 'relations', link: '查看用例' }
      }
      break
    case 'critic': {
      if (job.repairs.length) {
        const order = job.repairs.map((r: Row) => '第 ' + r.round + ' 轮修改' + targets[r.target]).join('，')
        return { text: order + '。', to: 'diff', link: '查看改动' }
      }
      if (job.diagnosis?.summary) return { text: job.diagnosis.summary }
    }
  }
}
