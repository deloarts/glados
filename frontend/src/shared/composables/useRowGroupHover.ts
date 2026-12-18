import { computed, ref, type Ref } from 'vue'

/**
 * Hover and stripe state for a rowspan DataTable, whose groups span several
 * rows. OpenVue stripes and hovers per row, which leaves a group's merged
 * cells untinted when a later row of it is hovered, so the table turns both
 * off and styles whole groups through its row class instead: the hovered
 * group, and each group's parity in the order the groups appear.
 *
 * DataTable emits no row-enter event, so the hovered row is resolved by
 * delegation through each row's data-p-index. The returned listeners go on
 * an element around the table; they react to the mouse and to keyboard focus
 * alike. While `enabled` is false nothing is hovered.
 */
export function useRowGroupHover<T, K>(
  rows: Ref<readonly T[]>,
  groupOf: (row: T) => K,
  enabled: Ref<boolean> = ref(true),
) {
  const hoveredGroup = ref<K | null>(null) as Ref<K | null>

  const groupParity = computed(() => {
    const parity = new Map<K, number>()
    for (const row of rows.value) {
      const group = groupOf(row)
      if (!parity.has(group)) parity.set(group, parity.size % 2)
    }
    return parity
  })

  function onOver(event: Event): void {
    if (!enabled.value) return
    const row = (event.target as HTMLElement | null)?.closest?.('tr[data-p-index]')
    const index = row ? Number(row.getAttribute('data-p-index')) : Number.NaN
    const hovered = Number.isNaN(index) ? undefined : rows.value[index]
    hoveredGroup.value = hovered === undefined ? null : groupOf(hovered)
  }

  function onLeave(): void {
    hoveredGroup.value = null
  }

  const rowHoverListeners = { mouseover: onOver, focusin: onOver, mouseleave: onLeave, focusout: onLeave }

  return { hoveredGroup, groupParity, rowHoverListeners }
}
