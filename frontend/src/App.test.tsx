import { render, screen, cleanup } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'
import { App } from './App'

afterEach(cleanup)
test('each workspace route identifies unavailable functionality', () => {
  for (const [path, name] of [['/', 'Live Intelligence'], ['/sites', 'Sites'], ['/safety-lab', 'Safety Lab'], ['/insights', 'Insights'], ['/connectivity', 'Connectivity']]) {
    window.history.pushState({}, '', path)
    const view = render(<App />)
    expect(screen.getByRole('heading', { name })).toBeTruthy()
    expect(screen.getByText('SYSTEM UNAVAILABLE')).toBeTruthy()
    view.unmount()
  }
})
