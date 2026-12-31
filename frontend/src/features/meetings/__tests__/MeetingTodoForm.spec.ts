import { describe, expect, it } from 'vitest'

import { mountWithApp } from '@/test-utils/mountWithApp'
import MeetingTodoForm from '../components/MeetingTodoForm.vue'
import { makeTodo } from './meetingFixtures'

function mountForm(props: Record<string, unknown> = {}) {
  const wrapper = mountWithApp(MeetingTodoForm, { props: { ownerOptions: [], ...props } })
  const title = () => wrapper.get<HTMLInputElement>('[data-testid="meeting-todo-title"]')
  return { wrapper, title }
}

describe('MeetingTodoForm', () => {
  it('keeps typed text when the same todo arrives as a new object', async () => {
    const { wrapper, title } = mountForm({ todo: makeTodo() })
    await title().setValue('Send the drawing today')
    await wrapper.setProps({ todo: makeTodo({ done: true }) })
    expect(title().element.value).toBe('Send the drawing today')
    wrapper.unmount()
  })

  it('fills again for another todo', async () => {
    const { wrapper, title } = mountForm({ todo: makeTodo() })
    await wrapper.setProps({ todo: makeTodo({ id: 12, title: 'Order the cups' }) })
    expect(title().element.value).toBe('Order the cups')
    wrapper.unmount()
  })

  it('keeps the text of a new todo until reset is called', async () => {
    const { wrapper, title } = mountForm()
    await title().setValue('Order the cups')
    await wrapper.trigger('submit')
    expect(wrapper.emitted('submit')).toHaveLength(1)
    expect(title().element.value).toBe('Order the cups')
    ;(wrapper.vm as unknown as { reset: () => void }).reset()
    await wrapper.vm.$nextTick()
    expect(title().element.value).toBe('')
    wrapper.unmount()
  })

  it('ignores a second submit while saving', async () => {
    const { wrapper, title } = mountForm({ saving: true })
    await title().setValue('Order the cups')
    await wrapper.trigger('submit')
    expect(wrapper.emitted('submit')).toBeUndefined()
    wrapper.unmount()
  })
})
