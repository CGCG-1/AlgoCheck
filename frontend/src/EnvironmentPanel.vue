<script setup lang="ts">
import { computed } from 'vue'
import { Container, Cpu, RefreshCw, Settings2 } from 'lucide-vue-next'
import AppDialog from './AppDialog.vue'
type Row = Record<string, any>
const props = defineProps<{ health: Row; checking: boolean }>()
const emit = defineEmits<{ refresh: []; close: [] }>()
const available = computed(
  () =>
    props.health.profiles?.filter((p: Row) => p.ready).length ??
    Number(Boolean(props.health.model_configured)),
)
</script>
<template>
  <AppDialog title="环境配置" close-label="关闭配置" @close="emit('close')">
    <template #icon><Settings2 :size="18" /></template>
    <p v-if="!health.ok" role="status">
      {{ checking ? '正在读取配置…' : '无法连接本地服务。启动后请重新检查。' }}
    </p>
    <div v-else>
      <section>
        <h3>
          <Cpu :size="17" />在线模型<small :class="{ ready: available }">{{
            available ? available + ' 套分工可用' : '未配置'
          }}</small>
        </h3>
        <p v-if="health.model_configured">学校模型 · {{ health.model }}</p>
        <details v-if="health.profiles?.length">
          <summary>查看模型分工</summary>
          <div v-for="p in health.profiles" :key="p.id" class="profile">
            <span>{{ p.label }}</span
            ><small :class="{ ready: p.ready }">{{ p.ready ? '已配置' : '未配置' }}</small>
          </div>
        </details>
      </section>
      <section>
        <h3>
          <Container :size="17" />Docker 沙箱<small :class="{ ready: health.docker?.ready }">{{
            health.docker?.message
          }}</small>
        </h3>
        <p v-if="health.docker?.ready">执行镜像 · {{ health.docker.image }}</p>
        <p v-else>内置演示可直接运行。在线验证需要先启动 Docker 并准备镜像。</p>
      </section>
      <details class="steps" :open="!available || !health.docker?.ready">
        <summary>配置方法</summary>
        <p>在项目根目录复制 <code>.env.example</code> 为 <code>.env</code>，填写学校模型信息后重启服务。</p>
        <pre class="config-code">
LLM_BASE_URL=模型服务地址
LLM_API_KEY=你的密钥
LLM_MODEL_ID=模型名称</pre
        >
        <p>
          使用 Qwen 或 DeepSeek 时，将 <code>.envqwds.example</code> 复制为
          <code>.envqwds</code>，填写对应密钥。
        </p>
        <p>启动 Docker 后，在终端下载执行镜像。</p>
        <pre class="config-code">docker pull {{ health.docker?.image || 'python:3.13-slim' }}</pre>
      </details>
    </div>
    <button class="secondary-button full" @click="emit('refresh')" :disabled="checking">
      <RefreshCw :size="16" :class="{ spin: checking }" />{{ checking ? '正在检查环境…' : '重新检查环境' }}
    </button>
  </AppDialog>
</template>
<style scoped>
section {
  border-bottom: 1px solid var(--border-subtle);
  margin-bottom: 18px;
  padding-bottom: 18px;
}
h3,
.profile {
  display: flex;
  align-items: center;
  gap: 9px;
}
small {
  margin-left: auto;
  white-space: nowrap;
  font-weight: 500;
  color: var(--ink-3);
}
.ready {
  color: var(--success);
}
p,
details {
  font-size: 13px;
  color: var(--ink-2);
  margin-top: 8px;
  line-height: 1.75;
  overflow-wrap: anywhere;
}
summary {
  cursor: pointer;
  color: var(--brand);
  width: fit-content;
}
.steps {
  margin-bottom: 18px;
}
.steps summary {
  color: var(--ink);
  font-weight: 550;
}
.profile {
  font-size: 12px;
  margin-top: 5px;
}
pre.config-code {
  line-height: 1.65;
  padding: 9px 14px;
}
</style>
