import { render, screen } from '@testing-library/svelte';
import { afterEach, expect, test, vi } from 'vitest';
import App from './App.svelte';

afterEach(() => vi.unstubAllGlobals());

test('zeigt den Titel und den Serverstatus aus /api/health', async () => {
  const fetchMock = vi.fn(async () => Response.json({ ok: true, gpu: 'GPU' }));
  vi.stubGlobal('fetch', fetchMock);

  render(App);

  expect(screen.getByRole('heading', { name: 'printsheet' })).toBeTruthy();
  expect(await screen.findByText('Server bereit (GPU)')).toBeTruthy();
  expect(fetchMock).toHaveBeenCalledWith('/api/health');
});

test('meldet, wenn der Server nicht erreichbar ist', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('offline'); }));

  render(App);

  expect(await screen.findByText('Server nicht erreichbar')).toBeTruthy();
});
