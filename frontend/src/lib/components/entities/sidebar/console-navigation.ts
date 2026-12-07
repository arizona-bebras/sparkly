import {
  Boxes,
  CircleAlert,
  Cpu,
  LayoutDashboard,
  Package,
  Rocket,
  Settings,
} from '@lucide/svelte';

export const overview = { path: '', label: 'Обзор', icon: LayoutDashboard };
export const settings = { path: 'settings', label: 'Настройки парка', icon: Settings };

export const navigationGroups = [
  { label: 'Диагностика', items: [{ path: 'issues', label: 'Проблемы', icon: CircleAlert }] },
  {
    label: 'Парк',
    items: [
      { path: 'devices', label: 'Устройства', icon: Cpu },
      { path: 'groups', label: 'Группы', icon: Boxes },
    ],
  },
  {
    label: 'Поставка ПО',
    items: [
      { path: 'releases', label: 'Релизы', icon: Rocket },
      { path: 'builds', label: 'Сборки', icon: Package },
    ],
  },
];

const sections = [overview, ...navigationGroups.flatMap(({ items }) => items), settings];

export function consoleSection(pathname: string, parkId: string) {
  const subpath = pathname.slice(`/control-panel/${parkId}`.length + 1).split('/')[0];
  return sections.find(({ path }) => path === subpath) ?? overview;
}
