<script setup lang="ts">
import { ref } from 'vue'
import { useResizeObserver } from '@vueuse/core'

import GladosWordmark from '@/shared/components/GladosWordmark.vue'
import { useLoginEntrance } from '../composables/useLoginEntrance'

// The sign-in card: the frosted surface, the wordmark and its divider, with
// the sign-in steps in the default slot. On a fresh page load the card
// appears around the intro screen's wordmark and grows to its full size, see
// useLoginEntrance.
const wrapper = ref<HTMLElement | null>(null)
const card = ref<HTMLElement | null>(null)
const wordmark = ref<InstanceType<typeof GladosWordmark> | null>(null)
const divider = ref<HTMLElement | null>(null)
const body = ref<HTMLElement | null>(null)
const { entrance, surfaceEntrance } = useLoginEntrance({
  wrapper: () => wrapper.value,
  card: () => card.value,
  word: () => (wordmark.value?.$el as Element | undefined) ?? null,
  divider: () => divider.value,
  body: () => body.value,
})

// The card follows its content's height with an animation, for example when
// the password field comes in under a remembered account or the step changes,
// rather than jumping to it. The first height is set as it is, since there is
// nothing to animate from.
const content = ref<HTMLElement | null>(null)
useResizeObserver(content, () => {
  if (!body.value || !content.value) return
  const room = parseFloat(getComputedStyle(body.value).paddingTop) * 2
  body.value.style.height = `${content.value.offsetHeight + room}px`
})
</script>

<template>
  <div
    ref="wrapper"
    class="login-wrapper"
    :class="[`is-${entrance}`, `surface-${surfaceEntrance}`]"
  >
    <div class="login-surface" />
    <div ref="card" class="login-card">
      <div class="brand-name">
        <GladosWordmark ref="wordmark" />
      </div>
      <hr ref="divider" class="brand-divider" />
      <div ref="body" class="card-body">
        <div ref="content" class="card-content">
          <slot />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
// This card deliberately does not participate in app theming: it renders
// before a user session exists, so there is no user preference to read yet,
// and it always shows the same dark card over the animated backdrop.
//
// The entrance sets --inset-top, --inset-right, --inset-bottom and
// --inset-left on the wrapper: how far the surface stays inside the card's
// full box while it grows.
.login-wrapper {
  --card-radius: 18px;
  --card-insets: var(--inset-top, 0) var(--inset-right, 0) var(--inset-bottom, 0)
    var(--inset-left, 0);

  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;

  // Backwards, not both: an opacity animation that keeps holding its last
  // frame isolates the card, and the surface's blur then sees nothing of the
  // backdrop behind it.
  &.is-appear {
    animation: appear 0.7s cubic-bezier(0.22, 1, 0.36, 1) backwards;
  }
}

// The frosted, see-through surface, on its own layer behind the card so it
// can grow while the content stays where it is.
.login-surface {
  position: absolute;
  inset: var(--card-insets);
  border-radius: var(--card-radius);
  background: var(--auth-card);
  backdrop-filter: blur(28px) saturate(1.6);
  -webkit-backdrop-filter: blur(28px) saturate(1.6);
  box-shadow: var(--auth-card-shadow);
}

.login-card {
  position: relative;
  width: 22rem;
  padding: var(--space-6);
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}

// The wordmark is as tall as the "l" of Audiowide at the 4xl size, 1538 of
// its 2048 font units, which is the height the intro screen draws it at.
.brand-name {
  display: flex;
  justify-content: center;
  padding-block: var(--space-2);
  color: var(--auth-ink);
  font-size: calc(var(--font-size-4xl) * 1538 / 2048);
}

// Larger than its content on every side by the room the inputs' focus glow
// and the button's shadow need, so neither the entrance's soft edges nor the
// clip while the height animates ever cut them. The negative margins keep the
// content where it would be without the room.
.card-body {
  box-sizing: border-box;
  margin: calc(var(--space-5) * -1);
  padding: var(--space-5);
  overflow: hidden;
  transition: height 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

@media (prefers-reduced-motion: reduce) {
  .card-body {
    transition: none;
  }
}

.brand-divider {
  border: none;
  height: 1px;
  margin: 0;
  background: linear-gradient(90deg, transparent, var(--auth-line), transparent);
}

// ── Entrance ──────────────────────────────────────────────────────────────────

// While the intro draws its wordmark the card is laid out, so it can be
// measured, but nothing of it shows. Until the swap the intro's wordmark is the
// one on screen, and the divider waits until everything else is in.
.is-intro,
.is-seed,
.is-grow {
  .brand-name,
  .brand-divider {
    visibility: hidden;
  }
}

.is-intro .login-surface,
.is-intro .card-body,
.is-seed .card-body {
  opacity: 0;
}

// The small card comes in around the wordmark.
.surface-grow.is-seed .login-surface {
  animation: surface-in 0.26s ease-out both;
}

// Or the surface stays out while it grows and comes in the moment the card
// has its full height, together with the sign-in backdrop.
.surface-last {
  &.is-seed,
  &.is-grow {
    .login-surface {
      opacity: 0;
    }
  }

  &.is-landed,
  &.is-done {
    .login-surface {
      animation: surface-in 2s ease both;
    }
  }
}

// As the card grows the form is uncovered below the divider, and its parts
// fade in one after another (the slot holds a step container, which holds the
// step, which holds the parts).
.is-grow,
.is-landed {
  .card-content > :deep(* > * > *) {
    animation: part-in 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  @for $i from 1 through 10 {
    .card-content > :deep(* > * > :nth-child(#{$i})) {
      animation-delay: #{0.08 + $i * 0.04}s;
    }
  }
}

// Last of all the divider draws itself out from the middle.
.is-landed .brand-divider {
  animation: divider-in 0.5s cubic-bezier(0.22, 1, 0.36, 1) 0.2s both;
}

@media (prefers-reduced-motion: reduce) {
  .is-seed .login-surface,
  .surface-last.is-landed .login-surface,
  .surface-last.is-done .login-surface,
  .is-grow .card-content > :deep(* > * > *),
  .is-landed .card-content > :deep(* > * > *),
  .is-landed .brand-divider {
    animation: none;
  }
}

@keyframes surface-in {
  from {
    opacity: 0;
  }
}

@keyframes divider-in {
  from {
    opacity: 0;
    transform: scaleX(0.2);
  }
}

@keyframes part-in {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
}

@keyframes appear {
  from {
    opacity: 0;
    transform: translateY(20px) scale(0.98);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}
</style>
