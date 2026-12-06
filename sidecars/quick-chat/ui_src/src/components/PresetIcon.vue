<script setup lang="ts">
import { computed } from 'vue'
import {
  Languages,
  MessageCircle,
  Terminal,
  PenLine,
  BookOpen,
  Brain,
  Zap,
  Target,
  Search,
  Sparkles,
  Code2,
  Compass,
  FileText,
  Feather,
  Globe,
  Wand2,
} from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    name?: string
    size?: number
    strokeWidth?: number
  }>(),
  {
    name: 'sparkles',
    size: 14,
    strokeWidth: 1.85,
  }
)

const ICON_MAP: Record<string, unknown> = {
  languages: Languages,
  'message-circle': MessageCircle,
  terminal: Terminal,
  'pen-line': PenLine,
  'book-open': BookOpen,
  brain: Brain,
  zap: Zap,
  target: Target,
  search: Search,
  sparkles: Sparkles,
  'code-2': Code2,
  compass: Compass,
  'file-text': FileText,
  feather: Feather,
  globe: Globe,
  'wand-2': Wand2,
}

const iconComponent = computed(() => ICON_MAP[props.name || 'sparkles'] || Sparkles)
</script>

<template>
  <component :is="iconComponent" :size="size" :stroke-width="strokeWidth" />
</template>
