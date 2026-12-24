<script setup lang="ts">
import { computed } from 'vue'
import { CircleAlert, FileCode2, LoaderCircle, Play } from 'lucide-vue-next'
type AnyData = Record<string, any>
const props = defineProps<{ provider: string; busy: boolean; ready: boolean }>()
const emit = defineEmits<{ back: []; start: []; settings: [] }>()
const problem = defineModel<AnyData>('problem', { required: true })
const liveRules = defineModel<boolean>('rules', { required: true })
const relationChoice = defineModel<string>('relation', { required: true })
const demo = computed(() => props.provider === 'demo')
function checkOutput(event: Event) {
  const input = event.target as HTMLTextAreaElement
  input.setCustomValidity(/^[+-]?[0-9]+$/.test(input.value.trim()) ? '' : '样例输出应为一个整数')
}
const templates: Record<string, Record<string, string>> = {
  array_k: {
    pairs: '和不超过 K 的下标对数',
    segments: '两段最大和 · 每段至多 K 项，中间至少空一项',
  },
  array: { subarray: '非空连续子数组的最大和' },
  string: { unique: '最长无重复子串长度' },
}
</script>
<template>
  <form class="panel draft-panel" tabindex="-1" aria-label="确认题目" @submit.prevent="emit('start')">
    <fieldset :disabled="busy">
      <div class="section-title">
        <span><FileCode2 :size="18" />确认题目</span
        ><small>{{ demo ? '内置演示 · 只读' : '可直接编辑' }}</small>
      </div>
      <div class="draft-content">
        <input
          class="title-input"
          required
          maxlength="150"
          v-model="problem.title"
          :readonly="demo"
          aria-label="题目标题"
        /><textarea
          v-model="problem.statement"
          required
          minlength="10"
          maxlength="18000"
          :readonly="demo"
          :rows="demo ? 4 : 7"
          aria-label="题面"
        ></textarea>
        <div class="spec-badges">
          <span
            >输入
            {{
              ({ array: '整数数组', array_k: '数组和 K', string: '字符串' } as AnyData)[problem.input_kind]
            }}</span
          ><span>n ≤ {{ problem.max_n }}</span
          ><span>目标 {{ problem.target_complexity }}</span>
        </div>
        <details v-if="!demo" class="advanced">
          <summary>修改数据范围</summary>
          <div class="two-fields">
            <div>
              <label class="field-label" for="range-min_n">最小 n</label
              ><input
                type="number"
                id="range-min_n"
                required
                :min="problem.input_kind === 'string' ? 0 : 1"
                max="20"
                v-model.number="problem.min_n"
              />
            </div>
            <div>
              <label class="field-label" for="range-max_n">最大 n</label
              ><input
                type="number"
                id="range-max_n"
                required
                :min="Math.max(1, problem.min_n)"
                max="10000"
                v-model.number="problem.max_n"
              />
            </div>
          </div>
          <div class="two-fields" v-if="problem.input_kind !== 'string'">
            <div>
              <label class="field-label" for="range-min_value">元素最小值</label
              ><input
                type="number"
                id="range-min_value"
                required
                min="-1000000"
                max="1000000"
                v-model.number="problem.min_value"
              />
            </div>
            <div>
              <label class="field-label" for="range-max_value">元素最大值</label
              ><input
                type="number"
                id="range-max_value"
                required
                :min="problem.min_value"
                max="1000000"
                v-model.number="problem.max_value"
              />
            </div>
          </div>
          <div class="two-fields" v-if="problem.input_kind === 'array_k'">
            <div>
              <label class="field-label" for="range-k_min">K 最小值</label
              ><input
                type="number"
                id="range-k_min"
                required
                min="-2000000"
                max="2000000"
                v-model.number="problem.k_min"
              />
            </div>
            <div>
              <label class="field-label" for="range-k_max">K 最大值</label
              ><input
                type="number"
                id="range-k_max"
                required
                :min="problem.k_min"
                max="2000000"
                v-model.number="problem.k_max"
              />
            </div>
          </div>
          <template v-if="problem.input_kind === 'string'"
            ><label class="field-label">字符集</label
            ><input v-model="problem.alphabet" aria-label="字符集" required maxlength="40"
          /></template>
        </details>
        <div class="example-title">样例</div>
        <div v-for="(ex, i) in problem.examples" :key="i" class="example-grid">
          <div>
            <small>输入 {{ problem.examples.length > 1 ? Number(i) + 1 : '' }}</small
            ><textarea
              :aria-label="'样例输入 ' + (Number(i) + 1)"
              v-model="ex.input"
              maxlength="10000"
              :readonly="demo"
              rows="3"
            />
          </div>
          <div>
            <small>输出 {{ problem.examples.length > 1 ? Number(i) + 1 : '' }}</small
            ><textarea
              :aria-label="'样例输出 ' + (Number(i) + 1)"
              v-model="ex.output"
              required
              maxlength="10000"
              @input="checkOutput"
              :readonly="demo"
              rows="3"
            />
          </div>
        </div>
        <div v-if="!demo" class="rule-options">
          <label class="check-label"><input type="checkbox" v-model="liveRules" />启用变形测试</label>
          <template v-if="liveRules">
            <select v-model="relationChoice" aria-label="变形规则">
              <option value="auto">由 Tester 根据题意推荐</option>
              <option v-for="(name, key) in templates[problem.input_kind]" :key="key" :value="key">
                {{ name }}
              </option>
            </select>
            <p>先用枚举法验证规则。规则不适用时，仍会运行常规测试和独立复检。</p>
          </template>
        </div>
        <div v-if="!problem.supported" class="alert error-alert">目前支持数组、数组加 K 和字符串题。</div>
        <details v-if="!demo && problem.review_notes?.length" class="advanced">
          <summary>题面备注</summary>
          <p v-for="note in problem.review_notes">{{ note }}</p>
        </details>
      </div>

      <div v-if="!demo && !ready" class="source-note warning unavailable">
        <CircleAlert :size="15" />模型和 Docker 就绪后可以开始测试。
        <button type="button" class="text-link" @click="emit('settings')">检查环境</button>
      </div>
      <div class="draft-action">
        <button type="button" class="secondary-button" @click="emit('back')">返回</button>
        <button
          type="submit"
          class="primary-button"
          :disabled="busy || (!demo && !ready) || !problem.supported"
        >
          <LoaderCircle v-if="busy" class="spin" :size="16" /><Play v-else :size="16" />{{
            busy ? '正在提交…' : '开始测试'
          }}
        </button>
      </div>
    </fieldset>
  </form>
</template>
<style scoped>
fieldset {
  padding: 0;
  margin: 0;
  border: none;
  min-width: 0;
}
.unavailable {
  margin: 0 18px 12px;
  align-items: center;
  flex-wrap: wrap;
}
.unavailable svg {
  margin: 0;
}
.unavailable button {
  margin-left: auto;
}
textarea:read-only {
  box-shadow: none;
}
.example-grid:focus-within > div:focus-within {
  border-color: var(--brand-border);
}
@media (min-width: 931px) and (max-height: 815px) {
  .section-title {
    min-height: 50px;
    padding-block: 10px;
  }
  .draft-content {
    padding-block: 14px;
  }
  .draft-action {
    padding-block: 12px;
  }
  .example-grid textarea[readonly] {
    height: 50px;
  }
}
</style>
