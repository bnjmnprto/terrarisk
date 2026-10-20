import test from 'node:test';
import assert from 'node:assert/strict';
import {dateAt, dayIndex, money, geometryPath, createProjection, escapeText, queryFor, overlapColor} from '../web/core.js';

test('the replay slider covers exactly the case window', () => {
  assert.equal(dateAt(0), '2020-08-01'); assert.equal(dateAt(45), '2020-09-15');
  for (let i = 0; i < 46; i++) assert.equal(dayIndex(dateAt(i)), i);
});
test('missing data never formats as a financial result', () => {
  assert.equal(money(NaN), 'Unavailable'); assert.equal(money(0), '$0');
  assert.equal(money(1.23e9), '$1.23B');
});
test('API cutoff is explicit UTC end of day and preserves mode', () => {
  const query = queryFor('2020-08-22', 7, 750, 'strict');
  assert.equal(query.get('cutoff'), '2020-08-22T23:59:59Z'); assert.equal(query.get('mode'), 'strict');
});
test('Polygon and MultiPolygon display projection stays finite', () => {
  const geometry = {type: 'Polygon', coordinates: [[[-122, 38], [-121, 38], [-121, 39], [-122, 38]]]};
  const project = createProjection([{geometry}]);
  assert.match(geometryPath(geometry, project), /^M/);
  assert.ok(!geometryPath(geometry, project).includes('NaN'));
  assert.equal(geometryPath({type: 'MultiPolygon', coordinates: [geometry.coordinates]}, project), geometryPath(geometry, project));
});
test('data labels are escaped and overlap color is bounded', () => {
  assert.equal(escapeText('<a>'), '&lt;a&gt;');
  assert.equal(overlapColor(-10), overlapColor(0)); assert.equal(overlapColor(3), overlapColor(1));
});
