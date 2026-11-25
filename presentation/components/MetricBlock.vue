<script setup lang="ts">
defineProps<{ min: number; max: number; label: string; detail: string }>()
</script>

<template>
  <div class="sp-metric">
    <div>
      <h3>{{ label }}</h3>
      <p>{{ detail }}</p>
    </div>
    <span class="sr-only">{{ min }}–{{ max }}%</span>
    <div class="sp-range-track" aria-hidden="true">
      <div class="sp-range-fill" :style="{ '--range-start': min + '%', '--range-size': (max - min) + '%' }">
        <span class="sp-mono">{{ min }}%</span>
        <span class="sp-mono">{{ max }}%</span>
      </div>
    </div>
  </div>
</template>
