'use strict';
const fsp = require('fs/promises');
const path = require('path');
const config = require('../config');
const api = require('./api');

// Per-problem cache layout:
//   <cacheDir>/problem/<pid>/manifest.json  { name: { etag, size } } for files known to be current
//   <cacheDir>/problem/<pid>/data/<name>    testdata, kept apart so no upload can clobber the manifest

async function readManifest(file) {
    try {
        const manifest = JSON.parse(await fsp.readFile(file, 'utf8'));
        return manifest && typeof manifest === 'object' ? manifest : null;
    } catch {
        return null;
    }
}

async function writeManifest(file, manifest) {
    const tmp = `${file}.part`;
    await fsp.writeFile(tmp, JSON.stringify(manifest));
    await fsp.rename(tmp, file);
}

async function isFresh(file, entry, cached) {
    if (!cached || cached.etag !== entry.etag || cached.size !== entry.size) return false;
    try {
        return (await fsp.stat(file)).size === entry.size;
    } catch {
        return false;
    }
}

async function downloadAtomic(url, target, expectedSize) {
    const tmp = `${target}.part`;
    try {
        await api.download(url, tmp);
        const { size } = await fsp.stat(tmp);
        if (expectedSize != null && size !== expectedSize) {
            throw new Error(`size mismatch: got ${size}, expected ${expectedSize}`);
        }
        await fsp.rename(tmp, target);
    } catch (e) {
        await fsp.rm(tmp, { force: true });
        throw e;
    }
}

async function withRetry(fn, attempts = 3) {
    for (let i = 1; ; i++) {
        try {
            return await fn();
        } catch (e) {
            if (i >= attempts) throw e;
            await new Promise((r) => setTimeout(r, 500 * 2 ** (i - 1)));
        }
    }
}

async function syncTestdata(problem) {
    const data = problem.data || [];
    if (!data.length) throw new Error('no testdata');

    const root = path.join(config.cacheDir, 'problem', String(problem.pid));
    const dir = path.join(root, 'data');
    const manifestFile = path.join(root, 'manifest.json');

    let manifest = await readManifest(manifestFile);
    if (!manifest) {
        // cold, corrupt or pre-manifest cache: nothing in it can be trusted
        await fsp.rm(root, { recursive: true, force: true });
        manifest = {};
    }
    await fsp.mkdir(dir, { recursive: true });
    // the prune cron goes by directory mtime and also descends into data/, so mark both as in use
    const now = new Date();
    await fsp.utimes(root, now, now);
    await fsp.utimes(dir, now, now);

    const stale = [];
    for (const d of data) {
        if (!await isFresh(path.join(dir, d.name), d, manifest[d.name])) stale.push(d);
    }

    const failed = [];
    if (stale.length) {
        const { links } = await api.files(problem.pid, stale.map((d) => d.name));
        if (!links) throw new Error('problem not found on server');

        for (const d of stale) {
            const url = links[d.name];
            if (!url) {
                failed.push(`${d.name}: no link`);
                continue;
            }
            const target = path.join(dir, d.name);
            await fsp.mkdir(path.dirname(target), { recursive: true });
            try {
                await withRetry(() => downloadAtomic(url, target, d.size));
                manifest[d.name] = { etag: d.etag, size: d.size };
            } catch (e) {
                failed.push(`${d.name}: ${e.message}`);
                console.error(`[sync] ${problem.pid} ${d.name}: ${e.message}`);
            }
        }
    }

    const current = new Set(data.map((d) => d.name));
    const removed = Object.keys(manifest).filter((name) => !current.has(name));
    for (const name of removed) {
        await fsp.rm(path.join(dir, name), { force: true });
        delete manifest[name];
    }

    if (stale.length || removed.length) await writeManifest(manifestFile, manifest);
    if (failed.length) {
        throw new Error(`${failed.length}/${data.length} testdata failed (${failed.join('; ')})`);
    }
    return { dir, fetched: stale.length, cached: data.length - stale.length };
}

module.exports = { syncTestdata };
