<script setup lang="ts">
import { demoDevices, demoReboot, demoTicks, demoTime } from '../data/demoTelemetry'

const ticksY = [50, 45, 40, 35, 30]
const x = (second: number) => 60 + second * 50
const y = (degrees: number) => 58 + (50 - degrees) * 12.6
const baseline = y(30)

function segments(samples: (number | null)[]) {
  const groups: { second: number; degrees: number }[][] = []
  samples.forEach((degrees, second) => {
    if (degrees === null) return
    if (second === 0 || samples[second - 1] === null) groups.push([])
    groups[groups.length - 1].push({ second, degrees })
  })
  return groups
}

function line(group: ReturnType<typeof segments>[number]) {
  return group.map(({ second, degrees }, i) => `${i === 0 ? 'M' : 'L'}${x(second)} ${y(degrees)}`).join(' ')
}

const series = demoDevices.map(device => ({ ...device, path: segments(device.samples).map(line).join(' ') }))
const beforeReboot = segments(demoDevices[0].samples.slice(0, demoReboot.second)).flat()
const peak = beforeReboot.reduce((highest, sample) => sample.degrees > highest.degrees ? sample : highest)
</script>

<template>
  <figure class="sp-chart">
    <figcaption>
      <h2>Температура устройств</h2>
      <div class="sp-chart-legend sp-mono">
        <span v-for="device in series" :key="device.id" :class="`sp-legend--${device.tone}`">{{ device.id }}</span>
      </div>
    </figcaption>
    <svg
      viewBox="0 0 688 354"
      fill="none"
      role="img"
      :aria-label="`${series[0].id}: температура достигает ${peak.degrees} °C перед перезагрузкой в ${demoTime(demoReboot.second)}. Температура ${series[1].id} остаётся стабильной.`"
    >
      <text class="sp-plot-text" x="60" y="26">°C</text>
      <g v-for="tick in ticksY" :key="tick">
        <path class="sp-chart-grid" :d="`M60 ${y(tick)}H660`" />
        <text class="sp-plot-text" x="44" :y="y(tick) + 5" text-anchor="end">{{ tick }}</text>
      </g>
      <path class="sp-chart-axis" :d="`M60 58V${baseline}H660`" />
      <path class="sp-sv-guide" :d="`M${x(demoReboot.second)} 37V${baseline}`" />
      <text class="sp-plot-text sp-chart-event" :x="x(demoReboot.second)" y="26" text-anchor="middle">{{ demoReboot.title }}</text>
      <path v-for="device in series" :key="device.id" :class="`sp-sv-${device.tone}`" :d="device.path" />
      <circle :cx="x(peak.second)" :cy="y(peak.degrees)" r="4.5" fill="var(--sp-accent)" />
      <text class="sp-plot-text sp-chart-peak" :x="x(peak.second)" :y="y(peak.degrees) - 16" text-anchor="middle">{{ peak.degrees }} °C</text>
      <text v-for="tick in demoTicks" :key="tick" class="sp-plot-text" :x="x(tick)" y="338" text-anchor="middle">{{ demoTime(tick) }}</text>
    </svg>
    <p class="sp-chart-note">Разрыв линии {{ series[0].id }} — нет данных.</p>
  </figure>
</template>
