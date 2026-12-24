// Each preview points to one real pair of inputs in an offline run.
export interface Example {
  source: string
  name: string
  rule: string
  inputs: [string, string]
  incorrectInput?: string
  wrong: [number, number]
  correct: [number, number]
  unit?: string
  toggle: string
  issue: string
  result: string
}
const examples: Record<string, Example> = {
  shared: {
    source: '2 -1\n-2 1',
    name: '整体平移',
    rule: '两个数各加 2，和的上限加 4，配对数应当不变。',
    inputs: ['−2 + 1 ≤ −1', '0 + 3 ≤ 3'],
    incorrectInput: '|−2| + 1 > −1',
    wrong: [0, 1],
    correct: [1, 1],
    unit: ' 对',
    toggle: '保留负号',
    issue: '忽略负号会漏算一对',
    result: '平移前后都是 1 对',
  },
  pairs: {
    source: '2 -1\n-2 1',
    name: '追加配对',
    rule: '两数之和不能超过 −1。再添一个 1，就能与 −2 多配一对。',
    inputs: ['[−2, 1]', '[−2, 1, 1]'],
    wrong: [0, 0],
    correct: [1, 2],
    unit: ' 对',
    toggle: '计入等号',
    issue: '漏掉了和为 −1 的数对',
    result: '多出 1 对，符合预期',
  },
  subarray: {
    source: '1\n-2',
    name: '单项平移',
    rule: '只能选非空子数组。唯一的数加 1，最大和也要加 1。',
    inputs: ['[−2]', '[−1]'],
    wrong: [0, 0],
    correct: [-2, -1],
    toggle: '只选非空区间',
    issue: '选了空区间，两次都得到 0',
    result: '最大和从 −2 增至 −1',
  },
  unique: {
    source: 'aab',
    name: '反转顺序',
    rule: '反转字符串，最长无重复子串的长度不变。',
    inputs: ['aab', 'baa'],
    wrong: [3, 2],
    correct: [2, 2],
    toggle: '左边界不回退',
    issue: 'aab 中的两个 a 都被计入了',
    result: 'ab 和 ba 的长度都是 2',
  },
}
export function exampleFor(preset: string, pairBug: string) {
  return examples[preset === 'pairs' && pairBug === 'shared' ? 'shared' : preset]
}
