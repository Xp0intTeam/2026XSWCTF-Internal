'use strict';
const path = require('path');

const root = process.env.OJ_ROOT || '/var/lib/wateroj';
const port = Number(process.env.PORT) || 8080;

module.exports = {
    port,
    root,
    dbFile: process.env.DB_FILE || path.join(root, 'db.json'),
    storeDir: process.env.STORE_DIR || path.join(root, 'store'),
    cacheDir: process.env.CACHE_DIR || '/var/cache/wateroj/cache',
    workDir: process.env.WORK_DIR || '/var/cache/wateroj/work',
    siteName: process.env.SITE_NAME || 'WaterOJ',
    sessionDays: 30,
    judgeUrl: (process.env.OJ_URL || `http://127.0.0.1:${port}`).replace(/\/$/, ''),
    pollIntervalMs: Number(process.env.POLL_INTERVAL_MS) || 1000,
    sandboxUid: Number(process.env.SANDBOX_UID) || 65534,
    sandboxGid: Number(process.env.SANDBOX_GID) || 65534,
};
