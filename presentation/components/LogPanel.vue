<script setup lang="ts">
import { demoDevices, demoEvents, demoTime } from '../data/demoTelemetry'

const device = demoDevices[0].id
</script>

<template>
  <section class="sp-log" :aria-label="`Журнал ${device}`">
    <div class="sp-log-heading sp-mono sp-meta"><span>ЖУРНАЛ СОБЫТИЙ</span><span>{{ device }}</span></div>
    <ol class="sp-log-entries">
      <li v-for="entry in demoEvents" :key="entry.second">
        <lucide:send v-if="entry.level === 'INFO'" class="sp-log-icon" aria-hidden="true" />
        <lucide:battery-low v-else-if="entry.level === 'WARN'" class="sp-log-icon sp-level-warn" aria-hidden="true" />
        <lucide:rotate-ccw v-else class="sp-log-icon sp-level-error" aria-hidden="true" />
        <div>
          <div class="sp-log-stamp sp-mono">
            <time :datetime="demoTime(entry.second)">{{ demoTime(entry.second) }}</time>
            <strong :class="`sp-level-${entry.level.toLowerCase()}`">{{ entry.level }}</strong>
          </div>
          <p>{{ entry.message }}</p>
        </div>
      </li>
    </ol>
  </section>
</template>
