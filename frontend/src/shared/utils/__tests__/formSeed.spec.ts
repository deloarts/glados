import { describe, expect, it } from 'vitest'
import { reactive } from 'vue'

import { createFormSeed } from '../formSeed'

describe('createFormSeed', () => {
  it('fills every field on the first call', () => {
    const form = reactive({ name: 'default', footer: '' })
    createFormSeed(form)({ name: 'Glados', footer: 'Plant 1' })
    expect(form).toEqual({ name: 'Glados', footer: 'Plant 1' })
  })

  it('leaves a typed field alone when the source did not change it', () => {
    const form = reactive({ name: '', footer: '' })
    const seed = createFormSeed(form)
    seed({ name: 'Glados', footer: '' })
    form.name = 'Typed'
    seed({ name: 'Glados', footer: 'Plant 1' })
    expect(form).toEqual({ name: 'Typed', footer: 'Plant 1' })
  })

  it('takes a field the source changed', () => {
    const form = reactive({ name: '' })
    const seed = createFormSeed(form)
    seed({ name: 'Glados' })
    form.name = 'Typed'
    seed({ name: 'Saved elsewhere' })
    expect(form.name).toBe('Saved elsewhere')
  })
})
