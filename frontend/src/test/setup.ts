// Vitest runs each test file in jsdom; this adds DOM-aware matchers
// (e.g. toBeInTheDocument) to every test without importing them manually.
import '@testing-library/jest-dom/vitest'
