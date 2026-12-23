function host(url) {
  return new URL(url).hostname.replace(/^www\./, '');
}
export function summarize(url, lhr, title) {
  if (lhr.runtimeError) throw new Error(lhr.runtimeError.code);
  if (lhr.configSettings?.formFactor !== 'mobile') throw new Error('Expected mobile report');
  if (!Number.isFinite(Date.parse(lhr.fetchTime))) throw new Error('Invalid audit date');
  if (new URL(lhr.requestedUrl).href !== new URL(url).href) throw new Error('URL changed');
  if (host(lhr.finalDisplayedUrl) !== host(url))
    throw new Error(`Redirect to ${host(lhr.finalDisplayedUrl)}`);
  const audits = lhr.audits;
  const requests = audits['network-requests']?.details?.items ?? [];
  if (
    requests.some((r) =>
      /\.wsimg\.com\/parking-lander\/|\.parking\.godaddy\.com\/|\/frontend-parking\/ParkingPage|\/\/purefindresults\.com\/sr\//i.test(
        r.url,
      ),
    )
  )
    throw new Error('Parked domain');
  const main = requests.findLast(
    (r) => r.resourceType === 'Document' && r.experimentalFromMainFrame,
  );
  if (
    audits['http-status-code']?.score !== 1 ||
    !main ||
    main.statusCode < 200 ||
    main.statusCode >= 300
  )
    throw new Error(`HTTP ${main?.statusCode ?? 'unknown'}`);
  if (
    /just a moment|attention required|access denied|checking your browser|captcha|security check|robot verification|request blocked|verify you are human|site not found|page not found|domain (is )?for sale|domain parking|\bis for sale\b|site suspended|bad gateway|under construction|default nginx|^404\b|^403\b|^error\b/i.test(
      title ?? '',
    )
  )
    throw new Error('Possible interstitial or error page');
  function score(key) {
    const value = lhr.categories[key]?.score;
    if (!Number.isFinite(value) || value < 0 || value > 1) throw new Error(`Missing ${key}`);
    return Math.round(value * 100);
  }
  function metric(key, factor = 1) {
    const value = audits[key]?.numericValue;
    return Number.isFinite(value) ? Math.round(value * factor) / factor : null;
  }
  return {
    accessibility: score('accessibility'),
    performance: score('performance'),
    seo: score('seo'),
    bestPractices: score('best-practices'),
    lcp: metric('largest-contentful-paint'),
    cls: metric('cumulative-layout-shift', 1000),
    tbt: metric('total-blocking-time'),
    transferSize: metric('total-byte-weight'),
    strategy: lhr.configSettings.formFactor,
    version: lhr.lighthouseVersion,
    chrome: lhr.environment.hostUserAgent.match(/Chrome\/(\d+)/)?.[1] ?? null,
    checkedAt: lhr.fetchTime,
    url,
  };
}

export function aggregate(scores) {
  if (!scores.length) return null;
  const result = { ...scores.at(-1) };
  for (const key of [
    'performance',
    'accessibility',
    'seo',
    'bestPractices',
    'lcp',
    'cls',
    'tbt',
    'transferSize',
  ]) {
    const values = scores
      .map((s) => s[key])
      .filter(Number.isFinite)
      .sort((a, b) => a - b);
    if (!values.length) continue;
    const mid = Math.floor(values.length / 2);
    const median = values.length % 2 ? values[mid] : (values[mid - 1] + values[mid]) / 2;
    result[key] = key === 'cls' ? Number(median.toFixed(3)) : Math.round(median);
  }
  return result;
}

// A failed attempt must not erase a previous real audit of the same URL.
// Keep the failure visible so the site can be retried and excluded from features.
export function updateSite(previous, url, origin, scores, failure) {
  const site = previous?.origin === origin ? { ...previous } : { origin, cruxRank: null };
  const score = aggregate(scores);
  // A resumed batch can contain reports older than a later retry or median.
  const last = site.lighthouseError?.checkedAt ?? site.lighthouse?.checkedAt;
  const incoming = score?.checkedAt ?? failure.checkedAt;
  if (Date.parse(incoming) < Date.parse(last)) return previous;
  // Replaying the same report cannot overturn a reviewed rejection or
  // replace a multi-run result with only its last sample.
  if (score && incoming === last) return previous;
  if (score) {
    site.lighthouse = score;
    delete site.lighthouseError;
  } else {
    // Reprocessing a report can invalidate the measurement itself.
    if (site.lighthouse?.url !== url || site.lighthouse?.checkedAt === failure.checkedAt)
      site.lighthouse = null;
    site.lighthouseError = failure;
  }
  return site;
}
