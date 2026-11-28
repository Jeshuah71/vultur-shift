// Vitest runs each test file in jsdom; this adds DOM-aware matchers
// (e.g. toBeInTheDocument) to every test without importing them manually.
import '@testing-library/jest-dom/vitest'

// jsdom does not implement ResizeObserver, which @xyflow/react's container
// size hook requires at mount time. A no-op stand-in is enough for tests
// that render the graph without asserting on real layout measurements.
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver

// jsdom never performs real layout, so every element reports a zero size.
// @xyflow/react needs a non-zero measured node size to compute edge handle
// positions and will silently skip rendering edges otherwise. A fixed
// non-zero value is enough for tests that only check structure, not pixels.
Object.defineProperty(HTMLElement.prototype, 'offsetWidth', { configurable: true, value: 150 })
Object.defineProperty(HTMLElement.prototype, 'offsetHeight', { configurable: true, value: 40 })

// jsdom reflects <dialog>'s "open" attribute but does not implement the
// imperative showModal()/close() methods our Dialog component (src/
// components/ui/Dialog.tsx) relies on for focus-trap/backdrop behavior.
// These minimal stubs just toggle the attribute so tests can open/close
// dialogs the same way a real browser would from the component's point of view.
if (!HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
}
if (!HTMLDialogElement.prototype.close) {
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
}
