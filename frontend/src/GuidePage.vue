<script setup lang="ts">
import { ref } from 'vue'
import {
  ArrowRight,
  Braces,
  ChartNoAxesCombined,
  ChevronRight,
  FileCode2,
  FilePenLine,
  GitCompareArrows,
  Gauge,
  ListChecks,
  Play,
  Settings2,
  Shrink,
  SquareTerminal,
  Wrench,
} from 'lucide-vue-next'

defineProps<{ busy: boolean }>()
defineEmits<{ create: [mode: string]; settings: []; experiments: []; challenge: [] }>()

const examples = [
  {
    name: '整数数组',
    rule: '第一行是长度 n，第二行是 n 个整数。',
    task: '非空连续子数组的最大和',
    input: '5\n-2 3 -1 4 -5',
    output: '6',
  },
  {
    name: '数组和 K',
    rule: '第一行是 n 和参数 K，第二行是 n 个整数。',
    task: '统计和不超过 K 的数对（按下标计数）',
    input: '5 5\n1 2 3 4 5',
    output: '4',
  },
  {
    name: '字符串',
    rule: '一行字符串，前面不写长度。',
    task: '最长无重复子串的长度',
    input: 'abcabcbb',
    output: '3',
  },
]
const example = ref(examples[0])
const steps = [
  {
    title: '双解对拍',
    icon: GitCompareArrows,
    body: '如果没有提交代码，Solver 会编写待检程序。Reference 独立编写参考解。系统用同一批数据运行两份程序，逐一比较输出，并核对样例答案。',
  },
  {
    title: '变形测试',
    icon: Braces,
    body: '两份程序可能犯同一个错。变形测试按题意改变输入，再检查结果是否符合预期。例如，数组反转后，最大连续子数组和应当不变。',
  },
  {
    title: '缩减反例',
    icon: Shrink,
    body: '在「更多设置」中选择「对拍并缩减反例」。如果两份程序输出不同，系统会尝试删除元素或减小数值，保留仍能复现分歧的简短输入。',
  },
  {
    title: '修复与复检',
    icon: Wrench,
    body: 'Critic 根据失败用例判断该改哪份程序。自动修复最多进行两轮，每次修改后都重跑原有用例。最后用新生成的用例独立复检。',
  },
  {
    title: '规模测试',
    icon: Gauge,
    body: '在线模式下开启规模测试。复检通过后，系统单独运行待检程序，逐步将输入增大到题目上限。例如上限为 10,000 时，会依次测试 100、1,000 和 10,000。点击结果表中的行可查看三次运行的耗时和峰值内存。',
  },
  {
    title: '查看结果',
    icon: ListChecks,
    body: '点击红色小格可查看失败用例，点击协作图中的角色可查看对应日志、代码或用例。最后一轮测试和独立复检都通过，任务才算通过。若显示「执行异常」，请查看运行日志。',
  },
]
</script>
<template>
  <div class="page-heading">
    <div>
      <h1>项目说明</h1>
      <p class="page-sub">
        在「内置演示」中选一道题，点击「预览题目」。确认题面和样例后，点击「开始测试」。
      </p>
    </div>
  </div>
  <div class="guide-page">
    <div class="entries">
      <button
        class="panel entry"
        :disabled="busy"
        aria-label="自动出题"
        aria-describedby="guide-generate"
        @click="$emit('create', 'generate')"
      >
        <FilePenLine :size="21" />
        <span>
          <strong>自动出题</strong>
          <span id="guide-generate"
            >选择「在线模型」，填写知识点、难度和最大规模。点击「生成题目」后可编辑题面和样例。</span
          >
        </span>
        <ArrowRight :size="17" />
      </button>
      <button
        class="panel entry"
        :disabled="busy"
        aria-label="检查已有题目"
        aria-describedby="guide-diagnose"
        @click="$emit('create', 'diagnose')"
      >
        <FileCode2 :size="21" />
        <span>
          <strong>检查已有题目</strong>
          <span id="guide-diagnose"
            >选择「在线模型」，粘贴题面，可附上 Python 代码。点击「解析题面」后核对输入格式和样例。</span
          >
        </span>
        <ArrowRight :size="17" />
      </button>
    </div>
    <div class="manual">
      <section class="panel walkthrough">
        <div class="section-heading">
          <h2>验证过程与结果</h2>
          <button @click="$emit('experiments')">
            <ChartNoAxesCombined :size="15" />对比测试方法<ChevronRight :size="14" />
          </button>
        </div>
        <ol>
          <li v-for="step in steps" :key="step.title">
            <div class="symbol"><component :is="step.icon" :size="17" /></div>
            <div>
              <h3>{{ step.title }}</h3>
              <p>{{ step.body }}</p>
            </div>
          </li>
        </ol>
        <div class="demo">
          <h3>当两份程序都忽略负号</h3>
          <p>
            数组元素都加 2，和的上限 K 加
            4，配对数应当不变。示例中的两份程序给出的答案相同，却都违反了这条规则。
          </p>
          <button class="primary-button" :disabled="busy" @click="$emit('challenge')">
            <Play :size="14" />运行变形测试示例
          </button>
        </div>
      </section>

      <div class="reference">
        <section class="panel formats">
          <h2>输入与输出</h2>
          <p>Python 程序从标准输入读取一组数据，输出一个整数。</p>
          <div role="group" aria-label="查看输入格式" class="example-types">
            <button
              v-for="item in examples"
              :key="item.name"
              :aria-pressed="example.name === item.name"
              @click="example = item"
            >
              {{ item.name }}
            </button>
          </div>
          <div aria-live="polite">
            <p>{{ example.rule }}</p>
            <figure>
              <figcaption>{{ example.task }}</figcaption>
              <div>
                <small>输入</small>
                <pre>{{ example.input }}</pre>
              </div>
              <div>
                <small>输出</small>
                <pre>{{ example.output }}</pre>
              </div>
            </figure>
          </div>
        </section>
        <section class="panel environment">
          <div class="section-heading">
            <h2>运行方式</h2>
            <button @click="$emit('settings')">
              <Settings2 :size="15" />环境配置<ChevronRight :size="14" />
            </button>
          </div>
          <h3>内置演示</h3>
          <p>三道示例题都可以切换正确版和错误版。修复代码已预设，测试在本地运行，无需调用模型。</p>
          <h3>在线模型</h3>
          <p>
            先在「环境配置」中检查模型和 Docker 是否就绪。Author 生成或解析题面，Tester
            设计用例，程序在隔离容器中运行。
          </p>
          <p class="scale">
            <SquareTerminal :size="17" />
            <span
              >开启「规模测试」后，系统还会用最大规模的数据运行通过验证的待检程序，记录耗时和内存占用。</span
            >
          </p>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.guide-page {
  container-type: inline-size;
  font-size: 14px;
}
.entries,
.manual,
.reference {
  display: grid;
  gap: 18px;
}
.entries {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin-bottom: 18px;
}
.entry {
  display: flex;
  align-items: center;
  gap: 16px;
  color: var(--brand);
  padding: 20px 24px;
  text-align: left;
  white-space: normal;
  transition:
    border-color var(--dur),
    background var(--dur);
}
.entry:enabled:hover {
  border-color: var(--brand-border);
  background: color-mix(in srgb, var(--surface) 64%, var(--brand-soft));
}
.entry > svg:last-child {
  margin-left: auto;
  transition: transform var(--dur);
}
.entry:enabled:hover > svg:last-child {
  transform: translateX(3px);
}
.entry strong {
  display: block;
  font-size: 16px;
  color: var(--ink);
  margin-bottom: 4px;
}
.entry span span {
  display: block;
  font-size: 14px;
  line-height: 1.7;
  text-wrap: pretty;
  color: var(--ink-2);
}
.manual {
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
}
.manual section {
  padding: 24px;
}
.walkthrough {
  display: flex;
  flex-direction: column;
}
h2 {
  font-size: 17px;
  line-height: 1.5;
}
h3 {
  font-size: 15px;
}
.manual p {
  margin: 4px 0 0;
  color: var(--ink-2);
  line-height: 1.7;
  text-wrap: pretty;
}
.section-heading {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
}
.section-heading button {
  display: flex;
  align-items: center;
  min-height: 36px;
  gap: 5px;
  font-size: 13px;
  color: var(--brand);
}
.section-heading button:hover {
  color: var(--brand-hover);
  text-decoration: underline;
  text-underline-offset: 3px;
}
ol {
  padding: 0;
  margin: 18px 0 22px;
  list-style: none;
}
li {
  position: relative;
  display: flex;
  gap: 14px;
}
li:not(:last-child) {
  padding-bottom: 16px;
}
li:not(:last-child)::before {
  content: '';
  position: absolute;
  left: 16px;
  top: 37px;
  bottom: 5px;
  border-left: 1px dashed var(--border-strong);
}
.symbol {
  flex: none;
  display: grid;
  place-items: center;
  width: 33px;
  height: 33px;
  color: var(--brand);
  background: var(--brand-soft);
  border-radius: 50%;
}
.demo {
  margin-top: auto;
  padding: 16px 18px;
  border-radius: 14px;
  background: var(--surface-2);
}
.demo button {
  margin-top: 14px;
}
.example-types {
  display: flex;
  gap: 4px;
  border-radius: var(--radius-pill);
  margin: 16px 0 12px;
  padding: 4px;
  background: var(--surface-3);
}
.example-types button {
  flex: 1;
  padding-block: 6px;
  min-height: 36px;
  border-radius: inherit;
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-2);
}
.example-types button:hover {
  color: var(--brand);
}
.example-types button[aria-pressed='true'] {
  color: var(--brand);
  background: var(--surface);
  font-weight: 600;
  box-shadow: var(--shadow-sm);
}
figure {
  display: grid;
  grid-template-columns: 2fr 1fr;
  padding: 16px 18px;
  margin: 12px 0 0;
  font-size: 14px;
  color: var(--ink);
  background: var(--surface-2);
  border-radius: 14px;
}
figcaption {
  grid-column: 1/-1;
  margin-bottom: 10px;
  font-weight: 600;
}
figure div:last-child {
  border-left: 1px solid var(--border);
  padding-left: 18px;
}
figure small {
  color: var(--ink-3);
  font-size: 13px;
}
figure pre {
  margin-top: 4px;
  min-height: 3.2em;
  line-height: 1.6;
}
.environment h3 {
  margin-top: 16px;
}
.environment .scale {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}
.scale svg {
  margin-top: 3px;
  color: var(--brand);
}
@container (max-width: 830px) {
  .manual {
    grid-template-columns: minmax(0, 1fr);
  }
  .reference {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .entry,
  .manual section {
    padding: 18px;
  }
  .entry {
    gap: 12px;
  }
}
@container (max-width: 660px) {
  .entries,
  .reference {
    grid-template-columns: minmax(0, 1fr);
  }
  .entries,
  .manual,
  .reference {
    gap: 12px;
  }
  .entries {
    margin-bottom: 12px;
  }
  .entry,
  .manual section,
  .demo {
    padding: 16px;
  }
  li {
    gap: 10px;
  }
  .section-heading button {
    min-height: 40px;
  }
}
@container (max-width: 370px) {
  .entry {
    gap: 8px;
  }
  .entry > svg:first-child {
    display: none;
  }
  .section-heading {
    gap: 4px;
  }
  .section-heading button {
    gap: 2px;
  }
  .section-heading button svg:first-child {
    display: none;
  }
  figure {
    padding: 14px;
  }
}
@media (pointer: coarse) {
  .section-heading button,
  .example-types button {
    min-height: 44px;
  }
}
</style>
