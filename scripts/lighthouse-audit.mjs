// Run each audit in its own process to isolate Lighthouse state and bound memory.
import { lookup } from 'node:dns/promises';
import { renameSync, writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { launch } from 'chrome-launcher';
import ipaddr from 'ipaddr.js';
import lighthouse from 'lighthouse';

const [url, output] = process.argv.slice(2);
const parsed = new URL(url);
if (
  !['http:', 'https:'].includes(parsed.protocol) ||
  parsed.username ||
  parsed.password ||
  parsed.port
)
  throw new Error('Invalid public URL');
const addresses = await lookup(parsed.hostname, { all: true });
if (
  !addresses.length ||
  addresses.some(({ address }) => ipaddr.process(address).range() !== 'unicast')
)
  throw new Error('Non-public address');

const { PATH, HOME, TMPDIR, LANG, SystemRoot, DISPLAY } = process.env;
const chrome = await launch({
  chromePath: process.env.CHROME_PATH,
  chromeFlags: ['--headless=new'],
  envVars: { PATH, HOME, TMPDIR, LANG, SystemRoot, DISPLAY },
});
try {
  const { lhr, artifacts } = await lighthouse(url, {
    port: chrome.port,
    logLevel: 'silent',
    output: 'json',
    onlyCategories: ['performance', 'accessibility', 'seo', 'best-practices'],
    formFactor: 'mobile',
    throttlingMethod: 'simulate',
  });
  const title = artifacts.MainDocumentContent?.match(/<title\b[^>]*>([^<]*)<\/title>/i)?.[1]
    ?.trim()
    .slice(0, 240);
  writeFileSync(`${output}.tmp`, gzipSync(JSON.stringify({ title, lhr })));
  renameSync(`${output}.tmp`, output);
} finally {
  chrome.kill();
}
