import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { makeCard } from './meetingFixtures'

const createMeetingTodo = vi.fn<(...args: unknown[]) => Promise<unknown>>()
vi.mock('../api/meetingsApi', () => ({
  createMeetingTodo: (...args: unknown[]) => createMeetingTodo(...args),
  deleteMeetingTodo: vi.fn<() => Promise<void>>(),
  setMeetingTodoDone: vi.fn<() => Promise<void>>(),
  updateMeetingTodo: vi.fn<() => Promise<void>>(),
}))

import MeetingCardTodos from '../components/MeetingCardTodos.vue'

async function addTodo() {
  const wrapper = mountWithApp(MeetingCardTodos, {
    props: { meetingId: 21, card: makeCard(), ownerOptions: [], canWrite: true, writeBlocked: '', editable: true },
  })
  const title = wrapper.get<HTMLInputElement>('[data-testid="meeting-todo-title"]')
  await title.setValue('Order the cups')
  await wrapper.get('[data-testid="meeting-todo-form"]').trigger('submit')
  await flushPromises()
  const left = title.element.value
  wrapper.unmount()
  return left
}

describe('MeetingCardTodos adding a todo', () => {
  it('keeps the text when adding fails', async () => {
    createMeetingTodo.mockRejectedValue(new Error('offline'))
    expect(await addTodo()).toBe('Order the cups')
  })

  it('clears it when adding succeeded', async () => {
    createMeetingTodo.mockResolvedValue({})
    expect(await addTodo()).toBe('')
  })
})
