<script setup lang="ts">
import { demoDevices, demoEnd, demoEvents, demoTicks, demoTime } from '../data/demoTelemetry'

const plotStart = 260
const plotEnd = 652
const axisY = 247
const x = (second: number) => plotStart + (plotEnd - plotStart) * second / demoEnd
const y = (row: number) => 60 + row * 74
</script>

<template>
  <figure class="sp-event-chart">
    <figcaption>
      <h2>События устройства</h2>
      <span class="sp-mono">{{ demoDevices[0].id }}</span>
    </figcaption>
    <svg
      viewBox="0 0 680 284"
      fill="none"
      role="img"
      :aria-label="demoEvents.map(event => `${demoTime(event.second)} — ${event.message}`).join('; ')"
    >
      <g v-for="tick in demoTicks" :key="tick">
        <path class="sp-chart-grid" :d="`M${x(tick)} 16V${axisY}`" />
        <text class="sp-plot-text" :x="x(tick)" y="273" text-anchor="middle">{{ demoTime(tick) }}</text>
      </g>
      <path class="sp-chart-axis" :d="`M${plotStart} ${axisY}H${plotEnd}`" />
      <g v-for="(event, row) in demoEvents" :key="event.second" :transform="`translate(0 ${y(row)})`">
        <text class="sp-event-title" x="0" y="-4">{{ event.title }}</text>
        <text class="sp-event-detail" x="0" y="18">{{ event.message }}</text>
        <path class="sp-event-lane" :d="`M${plotStart} 0H${plotEnd}`" />
        <g :transform="`translate(${x(event.second)} 0)`" :class="`sp-event-mark--${event.level.toLowerCase()}`">
          <text class="sp-plot-text sp-event-time" x="0" y="-15" text-anchor="middle">{{ demoTime(event.second) }}</text>
          <circle v-if="event.level === 'INFO'" class="sp-event-mark" r="6" />
          <path v-else-if="event.level === 'WARN'" class="sp-event-mark" d="M0 -7L7 0L0 7L-7 0Z" />
          <rect v-else class="sp-event-mark" x="-6" y="-6" width="12" height="12" rx="1" />
        </g>
      </g>
    </svg>
  </figure>
</template>
