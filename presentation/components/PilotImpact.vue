<script setup lang="ts">
const metrics = [
  {
    label: 'Сокращение MTTR',
    detail: 'Среднее время восстановления',
    min: 30,
    max: 60,
  },
  {
    label: 'Снижение затрат',
    detail: 'На выездную диагностику',
    min: 50,
    max: 70,
  },
]
const ticks = [0, 25, 50, 75, 100]
</script>

<template>
  <div class="sp-impact">
    <div class="sp-impact-copy">
      <h1 class="sp-statement">Меньше простоя,<br><span class="sp-accent">меньше выездов</span></h1>
      <p class="sp-intro">Две гипотезы, которые проверим на пилоте.</p>
      <div class="sp-impact-method">
        <h2>Как проверяем</h2>
        <p>Сравним время восстановления и затраты на выезды до и после подключения Sparkly.</p>
      </div>
    </div>
    <figure class="sp-card sp-impact-chart">
      <figcaption>
        <h2>Целевые диапазоны снижения</h2>
        <p>Относительно исходного уровня</p>
      </figcaption>
      <div class="sp-range-plot">
        <MetricBlock v-for="metric in metrics" :key="metric.label" v-bind="metric" />
        <div class="sp-range-scale" aria-hidden="true">
          <div class="sp-range-axis sp-mono">
            <span v-for="tick in ticks" :key="tick" :style="{ left: tick + '%' }">{{ tick }}%</span>
          </div>
        </div>
      </div>
    </figure>
  </div>
</template>
