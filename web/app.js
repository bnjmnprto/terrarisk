import {dateAt, dayIndex, money, overlapColor, escapeText as esc, queryFor, createProjection, geometryPath} from './core.js';

const $ = id => document.getElementById(id);
const number = value => Number(value).toLocaleString('en-US');
const percent = value => `${(value * 100).toFixed(1)}%`;
const externalIcon = '<svg viewBox="0 0 24 24" width="10" height="10" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M7 17 17 7M7 7h10v10"/></svg>';
let catalog, geography, project, replay, selected, currentGeneration = 0, playTimer, zoom = 1;
const paths = new Map();
let busy = false, playing = false, sensitivityGeneration = 0;

async function getJSON(path) {
  const response = await fetch(path, {headers: {Accept: 'application/json'}});
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try { const body = await response.json(); message = typeof body.detail === 'string' ? body.detail : message; } catch { /* Preserve HTTP error when no JSON body exists. */ }
    throw new Error(message);
  }
  return response.json();
}
function showError(error) { $('error').textContent = error.message; $('error').hidden = false; }
function clearError() { $('error').hidden = true; }
function disableExport() { $('export').removeAttribute('href'); $('export').setAttribute('aria-disabled', 'true'); }
function invalidateSensitivity() {
  ++sensitivityGeneration;
  $('sensitivity-results').textContent = 'Run the simulation for the selected replay and assumptions.';
  $('sensitivity-results').removeAttribute('aria-busy');
  $('run-sensitivity').disabled = busy || !replay;
}
function query() { return queryFor($('replay-date').value, $('lookback').value, $('radius').value, $('mode').value); }
function displayDate(date) { return new Date(`${date}T12:00:00Z`).toLocaleDateString('en-GB', {day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC'}).toUpperCase(); }
function setDate(index) { $('date-range').value = index; $('replay-date').value = dateAt(index); }

function buildMap() {
  project = createProjection(geography.features);
  const svgNS = 'http://www.w3.org/2000/svg';
  const labels = new Map();
  geography.features.forEach(feature => {
    const path = document.createElementNS(svgNS, 'path');
    path.setAttribute('d', geometryPath(feature.geometry, project));
    path.setAttribute('fill-rule', 'evenodd');
    path.setAttribute('fill', '#e6eee2');
    path.setAttribute('class', 'tract');
    path.setAttribute('tabindex', '0');
    path.setAttribute('role', 'button');
    path.setAttribute('aria-label', `${feature.properties.county} County, tract ${feature.properties.geoid}`);
    path.addEventListener('click', () => inspect(feature.properties.geoid));
    path.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); inspect(feature.properties.geoid); } });
    $('map-geography').append(path); paths.set(feature.properties.geoid, path);
    const coords = feature.geometry.type === 'Polygon' ? feature.geometry.coordinates[0] : feature.geometry.coordinates[0][0];
    const points = coords.map(project);
    if (!labels.has(feature.properties.county)) labels.set(feature.properties.county, []);
    labels.get(feature.properties.county).push([points.reduce((s, p) => s + p[0], 0) / points.length, points.reduce((s, p) => s + p[1], 0) / points.length]);
  });
  labels.forEach((points, county) => {
    const label = document.createElementNS(svgNS, 'text');
    label.setAttribute('x', points.reduce((s, p) => s + p[0], 0) / points.length);
    label.setAttribute('y', points.reduce((s, p) => s + p[1], 0) / points.length);
    label.setAttribute('text-anchor', 'middle'); label.setAttribute('class', 'county-label');
    label.textContent = county.toUpperCase(); $('map-labels').append(label);
  });
  $('map-loading').hidden = true;
  document.querySelector('.key-ramp').style.background = `linear-gradient(90deg, ${[0,.01,.03,.06,.1,.2,.35,.5,.75,1].map(f => `${overlapColor(f)} ${f * 100}%`).join(',')})`;
}

function inspect(geoid) {
  selected = geoid;
  const row = replay?.tracts.find(item => item.geoid === geoid);
  if (!row) return;
  paths.forEach((path, key) => { path.classList.toggle('selected', key === geoid); path.setAttribute('aria-pressed', key === geoid ? 'true' : 'false'); });
  $('tract-title').textContent = `${row.county} County`;
  $('tract-detail').innerHTML = `<div class="tract-code">Census tract ${esc(row.geoid)} · 2010 definitions</div>
    <div class="detail-stat"><span>Thermal observations in tract</span><b>${number(row.detection_count)}</b></div>
    <div class="detail-stat"><span>2019 cohort originations</span><b>${number(row.originations)}</b></div>
    <div class="detail-stat"><span>Reported origination amount</span><b>${money(row.reported_amount)}</b></div>
    <div class="detail-stat"><span>Assumed buffer-area overlap</span><b>${percent(row.overlap_fraction)}</b><div class="mini-bar"><i style="width:${row.overlap_fraction * 100}%"></i></div></div>
    <div class="detail-stat proxy"><span>Area-allocated lending proxy</span><b>${money(row.allocated_lending_proxy)}</b></div>`;
}

function drawTimeline(data) {
  const max = Math.max(1, ...data.days.map(day => day.detections));
  const byDate = new Map(data.days.map(day => [day.date, day.detections]));
  const bars = [];
  for (let i = 0; i <= 45; i++) {
    const value = byDate.get(dateAt(i));
    const height = value === undefined ? 0 : Math.max(value ? 2 : 0, value / max * 70);
    const x = 26 + i * 21.6;
    bars.push(`<rect x="${x}" y="${94 - height}" width="15" height="${height || 1}" rx="1" fill="${value === undefined ? '#e7ede7' : i === dayIndex($('replay-date').value) ? '#dc7847' : '#78a59b'}"><title>${dateAt(i)}: ${value === undefined ? 'future observations hidden' : `${number(value)} detections`}</title></rect>`);
  }
  $('timeline').innerHTML = `${bars.join('')}<text x="26" y="16" fill="#8a9b93" font-size="9">${number(max)} / day</text>`;
}

async function updateReplay() {
  if (!catalog) return;
  const generation = ++currentGeneration;
  busy = true; clearError(); disableExport(); $('view-replay').setAttribute('aria-busy', 'true');
  invalidateSensitivity();
  $('data-status').textContent = 'Calculating replay';
  const params = query();
  try {
    const [result, observations, timeline] = await Promise.all([
      getJSON(`/api/replay?${params}`), getJSON(`/api/observations?${params}`), getJSON(`/api/timeline?${params}`)
    ]);
    if (generation !== currentGeneration) return;
    replay = result;
    $('kpi-detections').textContent = number(result.summary.detections);
    $('kpi-proxy').textContent = money(result.summary.area_allocated_lending_proxy);
    $('kpi-tracts').textContent = number(result.summary.intersecting_tracts);
    $('kpi-cohort').textContent = money(result.summary.cohort_reported_amount);
    $('cohort-note').textContent = `${number(result.summary.cohort_originations)} reported home-purchase originations`;
    $('map-date').textContent = displayDate($('replay-date').value);
    $('availability-note').textContent = result.availability_note;
    $('engine-badge').textContent = result.engine === 'postgis' ? 'POSTGIS ENGINE' : 'SHAPELY REFERENCE ENGINE';
    result.tracts.forEach(row => paths.get(row.geoid)?.setAttribute('fill', overlapColor(row.overlap_fraction)));
    $('map-observations').innerHTML = observations.points.map(point => { const [x, y] = project(point); return `<circle class="observation" cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="1.25"/>`; }).join('');
    $('map-coverage').textContent = `${number(observations.count)} detections · simplified display, full source analysis`;
    drawTimeline(timeline);
    inspect(selected || result.tracts[0].geoid);
    $('export').href = `/api/export?${params}`;
    $('export').removeAttribute('aria-disabled');
    $('data-status').textContent = 'Verified public data';
  } catch (error) {
    if (generation !== currentGeneration) return;
    showError(error); stopPlaying();
    // A rejected strict request must not leave old reconstructed values looking current.
    replay = null;
    for (const id of ['kpi-detections', 'kpi-proxy', 'kpi-tracts', 'kpi-cohort']) $(id).textContent = 'Unavailable';
    paths.forEach(path => path.setAttribute('fill', '#e6eee2'));
    $('map-observations').innerHTML = ''; $('timeline').innerHTML = '';
    $('tract-title').textContent = 'Replay unavailable';
    $('tract-detail').textContent = 'No result is available for the selected mode and date.';
    disableExport(); $('data-status').textContent = 'Replay unavailable';
    $('availability-note').textContent = 'The selected replay was not produced. Previously displayed analysis values have been cleared.';
    $('sensitivity-results').textContent = 'No scenario result is available for this replay selection.';
  } finally {
    if (generation === currentGeneration) {
      busy = false; $('view-replay').removeAttribute('aria-busy');
      $('run-sensitivity').disabled = !replay;
    }
  }
}

function stopPlaying() { playing = false; clearTimeout(playTimer); $('play').textContent = 'Play'; $('play').setAttribute('aria-pressed', 'false'); }
async function playNext() {
  if (!playing) return;
  if (!busy) {
    const current = dayIndex($('replay-date').value);
    if (current >= 45) { stopPlaying(); return; }
    setDate(current + 1); await updateReplay();
  }
  if (playing) playTimer = setTimeout(playNext, 1000);
}

async function runSensitivity() {
  if (busy || !replay) return;
  const generation = ++sensitivityGeneration;
  clearError(); $('run-sensitivity').disabled = true;
  const params = query(); params.set('concentration', $('concentration').value); params.set('stress_fraction', $('stress').value);
  $('sensitivity-results').textContent = 'Calculating conditional sensitivity…';
  $('sensitivity-results').setAttribute('aria-busy', 'true');
  try {
    const data = await getJSON(`/api/sensitivity?${params}`);
    // A newer replay or assumption change supersedes this request, even if it succeeds.
    if (generation !== sensitivityGeneration) return;
    $('sensitivity-results').innerHTML = `<article class="panel"><h3 class="table-caption">${displayDate(data.cutoff.slice(0, 10))} · ${data.lookback_days}-day observation window</h3><div class="table-wrap"><table><thead><tr><th>PROXIMITY RADIUS</th><th>AREA-ALLOCATED PROXY</th><th>ALLOCATION RANGE · P05–P95</th><th>HYPOTHETICAL STRESS · P05–P95</th></tr></thead><tbody>${data.results.map(row => `<tr><td>${number(row.buffer_m)} m</td><td>${money(row.area_allocated_lending_proxy)}</td><td>${money(row.allocated_lending_p05_p50_p95[0])} – ${money(row.allocated_lending_p05_p50_p95[2])}<small>Median ${money(row.allocated_lending_p05_p50_p95[1])}</small></td><td>${money(row.illustrative_stress_amount_p05_p50_p95[0])} – ${money(row.illustrative_stress_amount_p05_p50_p95[2])}</td></tr>`).join('')}</tbody></table></div><div class="metric-note">2,000 reproducible draws per radius · seed 42 · beta concentration ${params.get('concentration')} · assumed stress multiplier ${percent(Number(params.get('stress_fraction')))}. These ranges depend on assumptions and don’t estimate bank losses.</div></article>`;
  } catch (error) {
    if (generation !== sensitivityGeneration) return;
    $('sensitivity-results').textContent = 'No sensitivity result is available for this request.';
    showError(error);
  } finally {
    if (generation === sensitivityGeneration) {
      $('run-sensitivity').disabled = busy || !replay;
      $('sensitivity-results').removeAttribute('aria-busy');
    }
  }
}

async function loadModel() {
  try {
    const data = await getJSON('/api/model-evaluation');
    if (data.status !== 'evaluated_research_only') { $('model-results').textContent = data.reason || 'Evaluation not available.'; return; }
    const rows = [['Training prevalence', data.baseline], ...Object.entries(data.additional_baselines || {}).map(([name, value]) => [name.replaceAll('_', ' '), value]), ...Object.entries(data.models).map(([name, value]) => [`${name.replaceAll('_', ' ')} · sigmoid calibration`, value.sigmoid_calibrated])];
    const model = data.models.logistic;
    const reliability = model.reliability.map(row => `<circle cx="${35 + row.mean_probability * 320}" cy="${225 - row.observed_frequency * 190}" r="${Math.max(4, Math.sqrt(row.n) / 2)}" fill="#4c8b84" opacity=".85"><title>n=${row.n}, predicted=${row.mean_probability.toFixed(3)}, observed=${row.observed_frequency.toFixed(3)}</title></circle>`).join('');
    $('model-results').innerHTML = `<article class="panel"><h3 class="table-caption">Purged temporal evaluation + geographic holdout</h3><div class="table-wrap"><table><thead><tr><th>PARTITION</th><th>WEEKLY TRACT ROWS</th><th>POSITIVE LABELS</th><th>DATE RANGE</th><th>COUNTIES</th></tr></thead><tbody>${Object.entries(data.partitions).map(([name, value]) => `<tr><td>${esc(name)}</td><td>${number(value.rows)}</td><td>${number(value.positives)}</td><td>${value.first_cutoff.slice(0, 10)} – ${value.last_cutoff.slice(0, 10)}</td><td>${value.counties.map(code => esc(catalog.counties[code])).join(', ')}</td></tr>`).join('')}</tbody></table></div></article><article class="panel" style="margin-top:20px"><h3 class="table-caption">Held-out scores · next-week thermal detection</h3><div class="table-wrap"><table><thead><tr><th>METHOD</th><th>BRIER ↓</th><th>LOG LOSS ↓</th><th>AVERAGE PRECISION ↑</th><th>ROC AUC ↑</th></tr></thead><tbody>${rows.map(([name, value]) => `<tr><td>${esc(name)}</td>${['brier', 'log_loss', 'average_precision', 'roc_auc'].map(key => `<td>${value[key] === null ? 'Undefined' : value[key].toFixed(4)}</td>`).join('')}</tr>`).join('')}</tbody></table></div><div class="metric-note">Only ${number(data.partitions.test.positives)} positive test labels, six target weeks, and two held-out counties. Spatial and temporal dependence limits inference. These are research diagnostics, not operational validation.</div></article><div class="section-grid"><article class="panel"><h3>Probability calibration</h3><p>Logistic model. Circle size reflects examples per bin; the diagonal represents perfect calibration.</p><svg class="reliability-chart" viewBox="0 0 400 260" role="img" aria-label="Reliability diagram for calibrated logistic predictions"><path d="M35,35 V225 H355 M35,225 L355,35" fill="none" stroke="#a7bbb0" stroke-dasharray="4 4"/>${reliability}<text x="150" y="251" font-size="10" fill="#82988d">Predicted probability</text><text x="36" y="17" font-size="10" fill="#82988d">Observed frequency</text><text x="20" y="227" font-size="9">0</text><text x="15" y="38" font-size="9">1</text><text x="350" y="240" font-size="9">1</text></svg></article><article class="panel"><h3>What the model can claim</h3><p>${esc(data.interpretation)}. A zero label means no accepted detection, not proof that no fire occurred.</p><p>Features: recent detection counts, recent fire radiative power, tract area, and seasonal terms. Lending amounts and applicant attributes never enter the detection model.</p><p>Calibration uses June–July data from Lake, Solano, and Yolo. Napa and Sonoma never enter fitting or calibration.</p><p>Bootstrap Brier difference versus training prevalence: ${model.brier_difference_bootstrap.p025_p50_p975[0].toFixed(4)} to ${model.brier_difference_bootstrap.p025_p50_p975[2].toFixed(4)}. Six resampled weeks provide an exploratory interval only.</p><p>Against the stronger area/season baseline, the Brier-difference interval is ${model.brier_difference_vs_area_season.p025_p50_p975[0].toFixed(4)} to ${model.brier_difference_vs_area_season.p025_p50_p975[2].toFixed(4)}. It includes zero, so incremental value remains uncertain.</p></article></div>`;
  } catch (error) { $('model-results').textContent = error.message; }
}

function showSources() {
  const quality = Object.entries(catalog.quality.hmda);
  $('source-results').innerHTML = `<article class="panel"><h3 class="table-caption">Public source ledger</h3><div class="table-wrap"><table class="source-table"><thead><tr><th>PUBLISHER & SOURCE</th><th>OBSERVATION / ACTIVITY YEAR</th><th>EXACT VERSION RETRIEVED · UTC</th><th>ORIGINAL SHA-256</th></tr></thead><tbody>${catalog.sources.map(source => `<tr><td><a href="${esc(source.url)}" target="_blank" rel="noopener">${esc(source.publisher)} ${externalIcon}</a><small>${esc(source.filename)}</small></td><td>${source.observation_year || source.activity_year || '2019 boundaries / 2010 definitions'}</td><td>${esc(source.retrieved_at.slice(0, 19).replace('T', ' '))}</td><td class="hash">${esc(source.sha256)}</td></tr>`).join('')}</tbody></table></div></article><article class="panel" style="margin-top:20px"><h3 class="table-caption">Mortgage-cohort reconciliation</h3><div class="table-wrap"><table><thead><tr><th>COUNTY</th><th>DOWNLOADED ORIGINATIONS</th><th>ELIGIBLE COHORT</th><th>UNMATCHED TRACT</th><th>RETAINED</th><th>REPORTED AMOUNT RETAINED</th></tr></thead><tbody>${quality.map(([code, q]) => `<tr><td>${esc(catalog.counties[code])}</td><td>${number(q.source_rows)}</td><td>${number(q.cohort_rows)}</td><td>${number(q.unmatched_tract_rows)}</td><td>${number(q.retained_originations)}</td><td>${money(q.retained_reported_amount)}</td></tr>`).join('')}</tbody></table></div><div class="metric-note">Cohort: 2019 originations, home purchase, first lien, owner occupied, site built, 1–4 units; excludes reverse, open-end, and commercial-purpose credit. Unmatched and invalid records are audited rather than assigned invented locations.</div></article><div class="section-grid"><article class="panel"><h3>Satellite-observation contract</h3><p>${number(catalog.quality.detections)} accepted observations across 2019–2020 near the five counties. VIIRS S-NPP only; nominal/high confidence; source type 0. Repeated acquisitions remain observations, not separate fires.</p><p>Clouds, smoke, overpass timing, agricultural burning, and detection thresholds affect the record. The nominal 375 metre pixel size isn’t a property location or a fixed circular footprint.</p></article><article class="panel"><h3>Version and geography contract</h3><p>2010 tract definitions from the 2019 Census cartographic boundary product match the 2019 lending data. Full polygons support area calculations in California Albers; the map simplifies geometry for display.</p><p>Bundle fingerprint:</p><div class="hash">${esc(catalog.bundle_id)}</div><p>Strict historical availability is unsupported before these exact input versions were retrieved. The API rejects that replay instead of substituting later knowledge.</p></article></div>`;
}

document.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => {
  const view = button.dataset.view;
  document.querySelectorAll('.view').forEach(section => { section.hidden = section.id !== `view-${view}`; });
  document.querySelectorAll('[data-view]').forEach(item => { item.classList.toggle('active', item === button); if (item === button) item.setAttribute('aria-current', 'page'); else item.removeAttribute('aria-current'); });
  if (view !== 'replay') stopPlaying();
}));
$('replay-date').addEventListener('change', () => { $('date-range').value = dayIndex($('replay-date').value); stopPlaying(); updateReplay(); });
$('date-range').addEventListener('change', () => { setDate($('date-range').value); stopPlaying(); updateReplay(); });
$('date-range').addEventListener('input', () => { $('replay-date').value = dateAt($('date-range').value); });
for (const name of ['radius', 'lookback', 'mode']) $(name).addEventListener('change', () => { stopPlaying(); updateReplay(); });
$('show-fires').addEventListener('change', () => { $('map-observations').style.display = $('show-fires').checked ? '' : 'none'; });
$('play').addEventListener('click', () => { if (playing) { stopPlaying(); return; } playing = true; $('play').textContent = 'Pause'; $('play').setAttribute('aria-pressed', 'true'); playNext(); });
function zoomMap(value) { zoom = Math.max(1, Math.min(4, value)); $('map').setAttribute('viewBox', `${425 - 425 / zoom} ${260 - 260 / zoom} ${850 / zoom} ${520 / zoom}`); }
$('zoom-in').addEventListener('click', () => zoomMap(zoom * 1.3)); $('zoom-out').addEventListener('click', () => zoomMap(zoom / 1.3)); $('zoom-reset').addEventListener('click', () => zoomMap(1));
$('concentration').addEventListener('input', () => { $('concentration-value').textContent = $('concentration').value; invalidateSensitivity(); });
$('stress').addEventListener('change', invalidateSensitivity);
$('run-sensitivity').addEventListener('click', runSensitivity);
document.addEventListener('visibilitychange', () => { if (document.hidden) stopPlaying(); });

try {
  [catalog, geography] = await Promise.all([getJSON('/api/catalog'), getJSON('/api/tracts')]);
  buildMap(); showSources(); await Promise.all([updateReplay(), loadModel()]);
} catch (error) { showError(error); $('data-status').textContent = 'Data unavailable'; $('map-loading').textContent = 'Verified source data could not be loaded.'; }
