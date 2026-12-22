// Run against an isolated mock API. The exercise replaces the current session.
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from 'playwright';

const baseURL = process.env.THROWAWAY_MOCK_BASE;
assert.match(baseURL ?? '', /^http:\/\/(127\.0\.0\.1|localhost):\d+$/);
const out = process.env.OUT ?? '/tmp/jevcity-citywide';
await mkdir(out, { recursive: true });
const browser = await chromium.launch({
  args: ['--enable-unsafe-swiftshader'],
});
try {
  const page = await browser.newPage({
    baseURL,
    viewport: { width: 1366, height: 768 },
  });
  page.setDefaultTimeout(75000);
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const data = async () =>
    await (
      await page.request.get('/api/dashboard?include_execution=true')
    ).json();
  const post = async (path, body = {}) =>
    assert.ok(
      (await page.request.post('/api/simulation/' + path, { data: body })).ok(),
    );
  const capture = async (name) =>
    await page.screenshot({ path: join(out, name + '.png') });
  const waitFor = async (condition) => {
    for (let attempt = 0; attempt < 95; attempt++) {
      const snapshot = await data();
      if (condition(snapshot)) return snapshot;
      await page.waitForTimeout(650);
    }
    throw new Error('Expected stages were not present in the server snapshot');
  };
  assert.equal((await data()).state.feed_mode, 'mock');
  await post('reset');
  await page.goto('/dashboard?mode=presenter');
  const setup = page.locator('.exercise-settings');
  await setup
    .getByLabel('Guided scenario')
    .selectOption({ label: 'Multi-emergency exercise' });
  await setup.getByLabel('Fleet size').selectOption('70');
  await setup.getByRole('button', { name: 'Start Demonstration' }).click();
  await waitFor(
    (snapshot) =>
      snapshot.execution.units.filter(
        (unit) => unit.phase === 'travelling' && unit.progress > 0,
      ).length >= 3,
  );
  await post('pause');
  const frozen = await data();
  assert.equal(frozen.resources.resources.length, 70);
  assert.equal(
    new Set(frozen.incidents.incidents.map((incident) => incident.zone)).size,
    5,
  );
  const travelling = frozen.execution.units.filter(
    (unit) => unit.phase === 'travelling',
  );
  assert.ok(travelling.length >= 3);
  assert.ok(travelling.every((unit) => unit.route.length > 1));
  await page
    .locator('.guided>header')
    .getByText('Resume', { exact: true })
    .waitFor();
  await page.locator('.guide-scene canvas').waitFor();
  await page.waitForTimeout(1800);
  await capture('citywide');
  await page
    .getByRole('region', { name: 'Incident feed' })
    .getByRole('button', { name: /Fire/i })
    .click();
  await page
    .getByRole('heading', { name: 'Help is on the way', exact: true })
    .waitFor();
  await page.waitForTimeout(1500);
  await capture('tracking');
  const selected = travelling.find((unit) => unit.category === 'fire_truck');
  assert.ok(selected);
  const progress = () =>
    page.locator('.execution-status progress').evaluate((node) => node.value);
  assert.equal(await progress(), selected.progress);
  assert.deepEqual((await data()).execution.units, frozen.execution.units);
  await page.getByRole('button', { name: '2D Map', exact: true }).click();
  await page.locator('.leaflet-container').waitFor();
  assert.equal(await progress(), selected.progress);
  await capture('2d-routes');
  await post('execution', { speed: 8 });
  await post('resume');
  await waitFor((snapshot) =>
    snapshot.execution.units.some(
      (unit) =>
        unit.resource_id === selected.resource_id &&
        unit.phase === 'responding',
    ),
  );
  await post('pause');
  await page
    .getByRole('heading', { name: 'The response is underway', exact: true })
    .waitFor();
  await capture('response');
  await post('resume');
  const completed = await waitFor((snapshot) =>
    travelling.every((unit) =>
      snapshot.execution.units.some(
        (item) =>
          item.resource_id === unit.resource_id && item.phase === 'released',
      ),
    ),
  );
  for (const travelled of travelling) {
    const stages = completed.execution.events
      .filter((event) => event.resource_id === travelled.resource_id)
      .map((event) => event.phase);
    assert.deepEqual(stages, [
      'assigned',
      'dispatched',
      'travelling',
      'arrived',
      'responding',
      'resolved',
      'returning',
      'released',
    ]);
  }
  const held = completed.decisions.decisions.find(
    (item) => item.state === 'HOLD_FOR_HUMAN',
  );
  assert.ok(held);
  assert.ok(
    completed.execution.events.every(
      (event) => event.incident_id !== held.incident_id,
    ),
  );
  await page.getByLabel('Inspect incident').selectOption(held.incident_id);
  await page
    .getByRole('heading', { name: 'Human review required', exact: true })
    .waitFor();
  await capture('review');
  await page.getByTestId('mode-operations').filter({ visible: true }).click();
  await page.getByText('Live City Monitoring').waitFor();
  await capture('command-center');
  assert.deepEqual(errors, []);
  console.log(
    'Verified',
    travelling.length,
    'parallel journeys, all releases, observed policy hold, and shared Command Center state.',
  );
} finally {
  await browser.close();
}
