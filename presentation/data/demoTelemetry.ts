// Synthetic data for the same ESP32 scenario on slides 8 and 9.
const startTime = '12:41:'

export const demoDevices = [
  { id: 'ESP32-017', tone: 'accent', samples: [37, 38, 37, 39, 40, 42, 44, 46, null, null, 43, 42, 41] },
  { id: 'ESP32-024', tone: 'signal', samples: [35, 35, 36, 35, 36, 36, 35, 37, 36, 37, 36, 36, 37] },
]
export const demoTicks = [0, 3, 6, 9, 12]
export const demoEnd = demoDevices[0].samples.length - 1

export const demoReboot = { second: 9, level: 'ERROR', title: 'Перезагрузка', message: 'Внеплановая перезагрузка' } as const

export const demoEvents = [
  { second: 2, level: 'INFO', title: 'Телеметрия', message: 'Пакет телеметрии отправлен' },
  { second: 8, level: 'WARN', title: 'Предупреждение', message: 'Низкое напряжение питания' },
  demoReboot,
] as const

export function demoTime(second: number) {
  return startTime + String(second).padStart(2, '0')
}
