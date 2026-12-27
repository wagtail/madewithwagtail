// @ts-check

import { existsSync, readFileSync, renameSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import react from '@astrojs/react';
import sitemap from '@astrojs/sitemap';
import { defineConfig, passthroughImageService } from 'astro/config';
import { getLastmodForUrl } from './src/lastmod.mjs';
import { llmsTxt } from './src/llms.mjs';

// Whether the built page for a URL has a robots noindex meta tag. The
// sitemap is generated once the pages are written to dist/.
const outDir = fileURLToPath(new URL('./dist/', import.meta.url));
// The old directory published 24 pages of 12 developers each.
const legacyDeveloperPages = Object.fromEntries(
  Array.from({ length: 24 }, (_, index) => [`/developers/page/${index + 1}`, '/developers/']),
);
/** @param {string} url */
function isNoindex(url) {
  const file = `${outDir}${decodeURIComponent(new URL(url).pathname)}index.html`;
  return (
    existsSync(file) && /<meta name="robots" content="noindex/.test(readFileSync(file, 'utf8'))
  );
}

// https://astro.build/config
export default defineConfig({
  site: 'https://madewithwagtail.org',
  // Pages are served from directories (GitHub Pages redirects to the slashed
  // URL), so generate links, including paginate() ones, with the slash.
  trailingSlash: 'always',
  integrations: [
    react(),
    sitemap({
      // <lastmod> for site and developer profile pages, from the
      // latest_revision_created_at dates shown on those pages.
      serialize(item) {
        if (Object.hasOwn(legacyDeveloperPages, new URL(item.url).pathname.replace(/\/$/, ''))) {
          return undefined;
        }
        // Pages marked noindex (e.g. thin facet combinations) don't belong
        // in the sitemap either.
        if (isNoindex(item.url)) {
          return undefined;
        }
        const lastmod = getLastmodForUrl(item.url);
        if (lastmod) {
          item.lastmod = lastmod;
        }
        return item;
      },
    }),
    {
      name: 'rename-sitemap-index',
      hooks: {
        'astro:build:done': ({ dir }) => {
          renameSync(new URL('sitemap-index.xml', dir), new URL('sitemap.xml', dir));
        },
      },
    },
    llmsTxt(),
  ],
  redirects: {
    ...legacyDeveloperPages,
    // Former standalone site listings now grouped under ANSSI.
    '/sites/anssi': '/developers/anssi/anssi/',
    '/sites/lab-cyber': '/developers/anssi/lab-cyber/',
    // Neat URL to share for new site submissions.
    '/new': 'https://github.com/wagtail/madewithwagtail/issues/new?template=site-submission.yml',
    // Keep links to the former standalone facet pages working.
    '/sites/tech/nuxt-js': '/sites/tech/nuxt/',
    '/sites/tech/vue': '/sites/tech/vue-js/',
    '/sites/capability/multi-site': '/sites/capability/multisite/',
    '/sites/capability/chatbot': '/sites/capability/ai/',
    '/sites/capability/3d': '/sites/',
    '/sites/sector/agriculture': '/sites/sector/food-and-agriculture/',
    '/sites/sector/arts': '/sites/sector/arts-and-culture/',
    '/sites/sector/climate': '/sites/sector/energy-and-environment/',
    '/sites/sector/consumer': '/sites/sector/retail/',
    '/sites/sector/culture': '/sites/sector/arts-and-culture/',
    '/sites/sector/energy': '/sites/sector/energy-and-environment/',
    '/sites/sector/engineering': '/sites/sector/industry/',
    '/sites/sector/entertainment': '/sites/sector/arts-and-culture/',
    '/sites/sector/environment': '/sites/sector/energy-and-environment/',
    '/sites/sector/food': '/sites/sector/food-and-agriculture/',
    '/sites/sector/forestry': '/sites/sector/food-and-agriculture/',
    '/sites/sector/games': '/sites/sector/sport-and-leisure/',
    '/sites/sector/hospitality': '/sites/sector/travel-and-hospitality/',
    '/sites/sector/research': '/sites/sector/science-and-research/',
    '/sites/sector/science': '/sites/sector/science-and-research/',
    '/sites/sector/sport': '/sites/sector/sport-and-leisure/',
    '/sites/sector/sustainability': '/sites/sector/energy-and-environment/',
    '/sites/sector/telecom': '/sites/sector/technology/',
    '/sites/sector/travel': '/sites/sector/travel-and-hospitality/',
    // Meta-refresh pages for the legacy tag URLs worth preserving; all other
    // legacy /sites/tag/ URLs are left to 404.
    '/sites/tag/education': '/sites/sector/education/',
    '/sites/tag/blog': '/sites/type/blog/',
    '/sites/tag/portfolio': '/sites/type/portfolio/',
    '/sites/tag/industry': '/sites/sector/industry/',
    '/sites/tag/news': '/sites/type/news/',
  },
  // Serve content images as-is: no resizing, re-encoding, or format conversion.
  image: { service: passthroughImageService() },
  vite: {
    build: {
      assetsInlineLimit(filePath, content) {
        // Astro can inline the Pagefind import before Vite resolves its preload
        // placeholder. Keep these scripts in the bundle for Vite to finish.
        if (filePath.endsWith('.js') && content.includes('__VITE_PRELOAD__')) return false;
      },
    },
    css: {
      lightningcss: {
        errorRecovery: true,
      },
    },
  },
});
