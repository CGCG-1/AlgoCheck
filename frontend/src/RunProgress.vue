<script setup lang="ts">
import { computed } from 'vue'
import { Check, Clock3, FlaskConical, Gauge, GitCompareArrows, Shrink } from 'lucide-vue-next'
import AgentAvatar from './AgentAvatar.vue'

const props = defineProps<{ job: Record<string, any>; compact: boolean }>()
const event = computed(() => props.job.events.at(-1))
const action = computed(() => {
  const { stage, plan, strategy, provider, problem, repairs } = props.job
  const role = event.value?.agent
  switch (stage) {
    case 'solve':
      if (provider === 'demo') return { title: '准备示例程序和测试用例', icon: FlaskConical }
      if (role === 'solver' && strategy === 'single' && plan)
        return { title: 'Solver 正在自查代码', role, note: '自查完成后，再与参考程序对拍。' }
      if (role === 'solver')
        return { title: 'Solver 正在编写待检程序', role, note: '根据题面和数据范围选择算法。' }
      if (role === 'reference')
        return { title: 'Reference 正在独立求解', role, note: '参考程序只依据题面编写，不读取待检代码。' }
      if (role === 'tester')
        return { title: 'Tester 正在设计测试用例', role, note: '结合输入范围和特殊条件，补充题面样例以外的输入。' }
      return { title: '准备程序和测试用例', icon: FlaskConical }
    case '验证':
      return { title: '首轮测试', icon: FlaskConical, note: '用相同的输入运行两份程序，逐组核对输出。' }
    case '回归':
      return { title: '第 ' + repairs.length + ' 轮回归测试', icon: FlaskConical, note: '用原有用例检查修改后的程序。' }
    case '独立复检':
      return { title: '独立复检', icon: FlaskConical, note: '用新生成的输入再次核对两份程序的输出。' }
    case '变形测试':
      return { title: '变形测试', icon: GitCompareArrows, note: '检查输入变换前后的答案是否符合预期规律。' }
    case '缩减反例':
      return { title: '正在缩减反例', icon: Shrink, note: '尝试用更短的输入重现同一处错误。' }
    case '诊断修复':
      if (role === 'solver') return { title: 'Solver 正在修改待检程序', role }
      if (role === 'reference') return { title: 'Reference 正在修改参考程序', role }
      return { title: 'Critic 正在核对题意、反例和代码', role: 'critic' }
    case '规模测试':
      return {
        title: '规模测试',
        icon: Gauge,
        note: '最大输入规模为 ' + problem.max_n + '，正在测量待检程序的耗时和峰值内存。',
      }
    default:
      return { title: '等待执行', icon: Clock3 }
  }
})

// Only the tester's batch events carry a measured total. A new phase can start before its first batch.
const batch = computed(() => {
  const { stage } = props.job
  if (!['验证', '回归', '独立复检'].includes(stage) || event.value?.agent !== 'tester') return
  const match = /^(首轮测试|回归|独立复检) · (\d+)\/(\d+)$/.exec(event.value.message)
  if (match && match[1] === (stage === '验证' ? '首轮测试' : stage))
    return { done: Number(match[2]), total: Number(match[3]) }
})
</script>

<template>
  <div class="run-progress" :class="{ compact }">
    <div class="task-emblem" aria-hidden="true">
      <AgentAvatar v-if="action.role" :role="action.role" />
      <component v-else :is="action.icon" />
    </div>
    <div class="task-summary" role="status" aria-atomic="true">
      <h2>
        {{ action.title }}
        <span v-if="batch">已完成 {{ batch.done }} / {{ batch.total }} 组</span>
      </h2>
      <p v-if="event?.message.includes('正在重试')">{{ event.message }}</p>
      <p v-else-if="action.note && !compact">{{ action.note }}</p>
    </div>
    <progress v-if="batch" :value="batch.done" :max="batch.total" :aria-label="action.title" />
    <div v-else-if="job.stage === 'solve' && !compact" class="task-preparations">
      <span
        v-for="(name, key) in { candidate: '待检程序', reference: '参考程序', plan: '测试计划' }"
        :key="key"
        :class="{ ready: job[key] }"
      >
        <Check v-if="job[key]" :size="14" aria-label="已就绪" /><i v-else />{{ name }}
      </span>
    </div>
  </div>
</template>

<style src="./run-progress.css"></style>
