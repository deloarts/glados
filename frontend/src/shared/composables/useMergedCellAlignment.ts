import { nextTick, onBeforeUnmount, onMounted, watch, type Ref, type WatchSource } from 'vue'

/**
 * Centres the merged cells of a rowspan DataTable against the first row of
 * their group rather than the whole block, so a group's label sits beside
 * its first row. CSS cannot express that offset, so it is measured after
 * every render the sources trigger and whenever the container's width
 * changes, and applied as padding. The width also covers a table that mounts
 * in a hidden tab, whose rows only get a height once the tab is shown.
 * The table must anchor its merged cells to the top
 * (`td[rowspan] { vertical-align: top }`) for the padding to place them.
 */
export function useMergedCellAlignment(container: Ref<HTMLElement | null>, sources: WatchSource[]): void {
  function align(): void {
    const merged = container.value?.querySelectorAll<HTMLTableCellElement>(
      '.p-datatable-tbody > tr > td[rowspan]',
    )
    if (!merged?.length) return
    // jsdom's Range has no geometry.
    if (typeof document.createRange().getBoundingClientRect !== 'function') return
    // Clear the last pass's padding, then measure every cell before writing
    // any, so one cell's padding cannot inflate another's row.
    for (const cell of merged) cell.style.paddingTop = ''
    const offsets = new Map<HTMLTableCellElement, number>()
    for (const cell of merged) {
      const row = cell.parentElement
      if (!row) continue
      // The cell box spans the whole block, so content height comes from a
      // Range, which also covers bare text nodes.
      const range = document.createRange()
      range.selectNodeContents(cell)
      const contentHeight = range.getBoundingClientRect().height
      offsets.set(cell, (row.getBoundingClientRect().height - contentHeight) / 2)
    }
    for (const [cell, offset] of offsets) {
      const basePadding = Number.parseFloat(getComputedStyle(cell).paddingTop)
      if (offset > basePadding) cell.style.paddingTop = `${offset}px`
    }
  }

  function schedule(): void {
    void nextTick(align)
  }

  // Only a width change re-measures, since the padding itself can change the
  // container's height.
  let lastWidth = -1
  const observer =
    typeof ResizeObserver === 'function'
      ? new ResizeObserver(([entry]) => {
          const width = entry?.contentRect.width ?? 0
          if (width === lastWidth) return
          lastWidth = width
          schedule()
        })
      : null

  watch(sources, schedule)
  watch(
    container,
    (element, previous) => {
      if (previous) observer?.unobserve(previous)
      if (element) observer?.observe(element)
    },
    { immediate: true },
  )
  onMounted(schedule)
  onBeforeUnmount(() => observer?.disconnect())
}
